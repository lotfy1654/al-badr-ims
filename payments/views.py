from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext_lazy as _

from accounts.permissions import admin_required
from money.models import MoneyMovement
from partners.models import Partner
from sales.models import SaleInvoice

from .forms import CustomerDebtForm, CustomerPaymentForm, SupplierPaymentForm
from .models import CustomerDebt, CustomerPayment, CustomerPaymentAllocation, SupplierPayment


def _money(value):
    return value or 0


def _customer_open_targets(customer):
    manual_debts = list(CustomerDebt.objects.select_for_update().filter(
        customer=customer,
        is_deleted=False,
        remaining_amount__gt=0,
    ).order_by('created_at'))
    sale_invoices = list(SaleInvoice.objects.select_for_update().filter(
        customer=customer,
        is_deleted=False,
        remaining_amount__gt=0,
    ).order_by('created_at'))
    return [(debt, 'customer_debt') for debt in manual_debts] + [(invoice, 'sale_invoice') for invoice in sale_invoices]


def _apply_customer_payment_to_target(payment, target, target_type, amount):
    target.paid_amount += amount
    target.recalculate_totals()
    CustomerPaymentAllocation.objects.create(
        payment=payment,
        sale_invoice=target if target_type == 'sale_invoice' else None,
        customer_debt=target if target_type == 'customer_debt' else None,
        amount=amount,
    )


def _selected_customer_targets(invoice, customer_debt):
    targets = []
    if customer_debt:
        targets.append((customer_debt, 'customer_debt'))
    if invoice:
        targets.append((invoice, 'sale_invoice'))
    return targets


@login_required
def customer_payments(request):
    payments = CustomerPayment.objects.select_related(
        'customer',
        'sale_invoice',
        'customer_debt',
        'money_account',
        'created_by',
    ).filter(
        Q(sale_invoice__is_deleted=False) | Q(customer_debt__is_deleted=False) | Q(sale_invoice__isnull=True, customer_debt__isnull=True)
    )[:100]
    return render(request, 'payments/payment_list.html', {
        'payments': payments,
        'title': _('Customer Payments'),
        'add_url': 'customer_payment_create',
    })


@login_required
def customer_debts(request):
    customers = Partner.objects.filter(is_active=True, type__in=['customer', 'both']).order_by('name')
    balances = []
    for customer in customers:
        invoice_debt = _money(SaleInvoice.objects.filter(customer=customer, is_deleted=False).aggregate(total=Sum('remaining_amount'))['total'])
        manual_debt = _money(CustomerDebt.objects.filter(customer=customer, is_deleted=False).aggregate(total=Sum('remaining_amount'))['total'])
        total_debt = invoice_debt + manual_debt
        if total_debt:
            balances.append({
                'customer': customer,
                'invoice_debt': invoice_debt,
                'manual_debt': manual_debt,
                'total_debt': total_debt,
            })
    return render(request, 'payments/customer_debt_list.html', {
        'balances': balances,
        'title': _('Customer Debts'),
    })


@login_required
def customer_debt_create(request):
    form = CustomerDebtForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        debt = form.save(commit=False)
        debt.created_by = request.user
        debt.remaining_amount = debt.amount
        debt.save()
        debt.recalculate_totals()
        messages.success(request, _('Customer debt recorded.'))
        return redirect('customer_debts')
    return render(request, 'payments/payment_form.html', {'form': form, 'title': _('Add Customer Debt')})


@login_required
def customer_payment_create(request):
    form = CustomerPaymentForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        invoice = form.cleaned_data.get('sale_invoice')
        customer_debt = form.cleaned_data.get('customer_debt')
        selected_targets = _selected_customer_targets(invoice, customer_debt)
        amount = form.cleaned_data['amount']
        customer = form.cleaned_data['customer']
        if any(customer != target.customer for target, _target_type in selected_targets):
            form.add_error('customer', _('Customer must match the selected invoice or debt.'))
        else:
            try:
                with transaction.atomic():
                    payment = form.save(commit=False)
                    payment.created_by = request.user
                    payment.save()
                    remaining_payment = amount
                    if selected_targets:
                        locked_targets = [
                            (target.__class__.objects.select_for_update().get(pk=target.pk), target_type)
                            for target, target_type in selected_targets
                        ]
                        total_remaining = sum((target.remaining_amount for target, _target_type in locked_targets), 0)
                        if amount > total_remaining:
                            raise ValidationError(_('Payment cannot exceed selected remaining amount.'))
                        for open_target, target_type in locked_targets:
                            if remaining_payment <= 0:
                                break
                            allocated = min(remaining_payment, open_target.remaining_amount)
                            _apply_customer_payment_to_target(payment, open_target, target_type, allocated)
                            remaining_payment -= allocated
                    else:
                        targets = _customer_open_targets(customer)
                        total_remaining = sum((open_target.remaining_amount for open_target, _target_type in targets), 0)
                        if amount > total_remaining:
                            raise ValidationError(_('Payment cannot exceed customer total remaining amount.'))
                        for open_target, target_type in targets:
                            if remaining_payment <= 0:
                                break
                            allocated = min(remaining_payment, open_target.remaining_amount)
                            _apply_customer_payment_to_target(payment, open_target, target_type, allocated)
                            remaining_payment -= allocated
                    payment.money_account.apply_money_change(
                        MoneyMovement.MovementType.CUSTOMER_PAYMENT,
                        amount,
                        request.user,
                        reference=f'customer-payment-{payment.pk}',
                    )
                messages.success(request, _('Customer payment recorded.'))
                return redirect('customer_payments')
            except ValidationError as exc:
                form.add_error('amount', exc)
    return render(request, 'payments/payment_form.html', {'form': form, 'title': _('Add Customer Payment')})


@login_required
def supplier_payments(request):
    payments = SupplierPayment.objects.select_related('supplier', 'purchase_invoice', 'money_account', 'created_by')[:100]
    return render(request, 'payments/payment_list.html', {
        'payments': payments,
        'title': _('Supplier Payments'),
        'add_url': 'supplier_payment_create',
        'edit_url': 'supplier_payment_edit',
        'delete_url': 'supplier_payment_delete',
    })


@login_required
def supplier_payment_create(request):
    form = SupplierPaymentForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        invoice = form.cleaned_data['purchase_invoice']
        amount = form.cleaned_data['amount']
        if form.cleaned_data['supplier'] != invoice.supplier:
            form.add_error('supplier', _('Supplier must match the selected purchase invoice.'))
        elif amount > invoice.remaining_amount:
            form.add_error('amount', _('Payment cannot exceed invoice remaining amount.'))
        else:
            try:
                with transaction.atomic():
                    payment = form.save(commit=False)
                    payment.created_by = request.user
                    payment.save()
                    invoice.paid_amount += amount
                    invoice.recalculate_totals()
                    payment.money_account.apply_money_change(
                        MoneyMovement.MovementType.SUPPLIER_PAYMENT,
                        -amount,
                        request.user,
                        reference=f'supplier-payment-{payment.pk}',
                    )
                messages.success(request, _('Supplier payment recorded.'))
                return redirect('supplier_payments')
            except ValidationError as exc:
                form.add_error(None, exc)
    return render(request, 'payments/payment_form.html', {'form': form, 'title': _('Add Supplier Payment')})


def _reverse_supplier_payment(payment, user, reason):
    invoice = payment.purchase_invoice.__class__.objects.select_for_update().get(pk=payment.purchase_invoice_id)
    money_account = payment.money_account.__class__.objects.select_for_update().get(pk=payment.money_account_id)
    invoice.paid_amount -= payment.amount
    if invoice.paid_amount < 0:
        invoice.paid_amount = 0
    invoice.recalculate_totals()
    money_account.apply_money_change(
        MoneyMovement.MovementType.ADJUSTMENT,
        payment.amount,
        user,
        reference=f'supplier-payment-{payment.pk}',
        notes=reason,
    )


def _apply_supplier_payment(payment, user):
    invoice = payment.purchase_invoice.__class__.objects.select_for_update().get(pk=payment.purchase_invoice_id)
    money_account = payment.money_account.__class__.objects.select_for_update().get(pk=payment.money_account_id)
    invoice.paid_amount += payment.amount
    invoice.recalculate_totals()
    money_account.apply_money_change(
        MoneyMovement.MovementType.SUPPLIER_PAYMENT,
        -payment.amount,
        user,
        reference=f'supplier-payment-{payment.pk}',
    )


@admin_required
def supplier_payment_edit(request, pk):
    payment = get_object_or_404(
        SupplierPayment.objects.select_related('supplier', 'purchase_invoice', 'money_account', 'created_by'),
        pk=pk,
    )
    old_invoice_id = payment.purchase_invoice_id
    old_amount = payment.amount
    form = SupplierPaymentForm(request.POST or None, instance=payment)
    if request.method == 'POST' and form.is_valid():
        invoice = form.cleaned_data['purchase_invoice']
        amount = form.cleaned_data['amount']
        available = invoice.remaining_amount
        if invoice.pk == old_invoice_id:
            available += old_amount
        if form.cleaned_data['supplier'] != invoice.supplier:
            form.add_error('supplier', _('Supplier must match the selected purchase invoice.'))
        elif amount > available:
            form.add_error('amount', _('Payment cannot exceed invoice remaining amount.'))
        else:
            try:
                with transaction.atomic():
                    old_payment = SupplierPayment.objects.select_for_update().select_related('purchase_invoice', 'money_account').get(pk=pk)
                    _reverse_supplier_payment(old_payment, request.user, _('Reversal for edited supplier payment.'))
                    payment = form.save(commit=False)
                    payment.created_by = old_payment.created_by
                    payment.save()
                    _apply_supplier_payment(payment, request.user)
                messages.success(request, _('Supplier payment updated.'))
                return redirect('supplier_payments')
            except ValidationError as exc:
                form.add_error(None, exc)
    return render(request, 'payments/payment_form.html', {'form': form, 'title': _('Edit Supplier Payment')})


@admin_required
def supplier_payment_delete(request, pk):
    payment = get_object_or_404(
        SupplierPayment.objects.select_related('purchase_invoice', 'money_account'),
        pk=pk,
    )
    if request.method != 'POST':
        return redirect('supplier_payments')
    try:
        with transaction.atomic():
            locked_payment = SupplierPayment.objects.select_for_update().select_related('purchase_invoice', 'money_account').get(pk=pk)
            _reverse_supplier_payment(locked_payment, request.user, _('Reversal for deleted supplier payment.'))
            locked_payment.delete()
        messages.success(request, _('Supplier payment deleted.'))
    except ValidationError as exc:
        messages.error(request, exc)
    return redirect('supplier_payments')

# Create your views here.
