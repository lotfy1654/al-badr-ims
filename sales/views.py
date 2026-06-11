from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext_lazy as _

from accounts.permissions import admin_required
from al_badr.pdf import build_invoice_pdf, pdf_response
from inventory.models import StockMovement
from money.models import MoneyAccount, MoneyMovement
from payments.models import CustomerPayment

from .forms import SaleInvoiceForm, SaleItemFormSet
from .models import SaleInvoice, SaleItem


def _formset_items_data(formset):
    return [
        {
            'product': item['product'],
            'quantity': item['quantity'],
            'unit_price': item['unit_price'],
        }
        for item in formset.cleaned_data
        if item and not item.get('DELETE') and item.get('product')
    ]


def _reverse_sale_invoice(invoice, user, reason):
    for item in invoice.items.select_related('product'):
        item.product.apply_stock_change(
            StockMovement.MovementType.RETURN_IN,
            item.quantity,
            user,
            reference=f'sale-{invoice.pk}',
            notes=reason,
        )
    if invoice.delivery_cost and invoice.money_account:
        account = MoneyAccount.objects.select_for_update().get(pk=invoice.money_account_id)
        account.apply_money_change(
            MoneyMovement.MovementType.ADJUSTMENT,
            invoice.delivery_cost,
            user,
            reference=f'sale-{invoice.pk}',
            notes=reason,
        )
    elif invoice.delivery_cost:
        delivery_movements = MoneyMovement.objects.filter(
            reference=f'sale-{invoice.pk}',
            movement_type=MoneyMovement.MovementType.DELIVERY_COST,
        )
        for movement in delivery_movements:
            account = MoneyAccount.objects.select_for_update().get(pk=movement.account_id)
            account.apply_money_change(
                MoneyMovement.MovementType.ADJUSTMENT,
                -movement.amount,
                user,
                reference=f'sale-{invoice.pk}',
                notes=reason,
        )
    for payment in invoice.payments.select_related('money_account'):
        account = MoneyAccount.objects.select_for_update().get(pk=payment.money_account_id)
        account.apply_money_change(
            MoneyMovement.MovementType.ADJUSTMENT,
            -payment.amount,
            user,
            reference=f'sale-{invoice.pk}',
            notes=reason,
        )


def _apply_sale_invoice(invoice, items_data, paid_amount, money_account, user):
    invoice.paid_amount = paid_amount
    invoice.money_account = money_account
    invoice.save()
    for item in items_data:
        SaleItem.objects.create(invoice=invoice, **item)
    invoice.recalculate_totals()
    for item in invoice.items.select_related('product'):
        item.product.apply_stock_change(
            StockMovement.MovementType.SALE,
            -item.quantity,
            user,
            reference=f'sale-{invoice.pk}',
        )
    account = MoneyAccount.objects.select_for_update().get(pk=money_account.pk) if money_account else None
    if paid_amount:
        account.apply_money_change(
            MoneyMovement.MovementType.CUSTOMER_PAYMENT,
            paid_amount,
            user,
            reference=f'sale-{invoice.pk}',
        )
        CustomerPayment.objects.create(
            customer=invoice.customer,
            sale_invoice=invoice,
            money_account=account,
            amount=paid_amount,
            created_by=user,
            notes=_('Initial sale payment'),
        )
    if invoice.delivery_cost:
        account.apply_money_change(
            MoneyMovement.MovementType.DELIVERY_COST,
            -invoice.delivery_cost,
            user,
            reference=f'sale-{invoice.pk}',
        )


@login_required
def sale_list(request):
    invoices = SaleInvoice.objects.select_related('customer', 'created_by').filter(is_deleted=False)
    return render(request, 'sales/sale_list.html', {'invoices': invoices})


@login_required
def sale_detail(request, pk):
    invoice = get_object_or_404(SaleInvoice.objects.select_related('customer', 'created_by'), pk=pk, is_deleted=False)
    return render(request, 'sales/sale_detail.html', {'invoice': invoice})


@login_required
def sale_pdf(request, pk):
    invoice = get_object_or_404(
        SaleInvoice.objects.select_related('customer', 'created_by').prefetch_related('items__product'),
        pk=pk,
        is_deleted=False,
    )
    content = build_invoice_pdf(invoice, 'sale')
    return pdf_response(content, f'sale-invoice-{invoice.pk}.pdf')


@login_required
def sale_create(request):
    form = SaleInvoiceForm(request.POST or None)
    formset = SaleItemFormSet(request.POST or None)
    if request.method == 'POST' and form.is_valid() and formset.is_valid():
        paid_amount = form.cleaned_data.get('initial_paid_amount') or 0
        items_data = _formset_items_data(formset)
        estimated_subtotal = sum(
            item['quantity'] * item['unit_price'] for item in items_data
        )
        estimated_total = estimated_subtotal + form.cleaned_data['delivery_fee']
        if paid_amount > estimated_total:
            form.add_error('initial_paid_amount', _('Initial payment cannot exceed invoice total.'))
        else:
            try:
                with transaction.atomic():
                    invoice = form.save(commit=False)
                    invoice.created_by = request.user
                    invoice.save()
                    _apply_sale_invoice(invoice, items_data, paid_amount, form.cleaned_data['money_account'], request.user)
                messages.success(request, _('Sale invoice created.'))
                return redirect('sale_detail', pk=invoice.pk)
            except ValidationError as exc:
                form.add_error(None, exc)
    return render(request, 'invoice_form.html', {'form': form, 'formset': formset, 'title': _('Add Sale Invoice'), 'submit_label': _('Create Invoice')})


@admin_required
def sale_edit(request, pk):
    invoice = get_object_or_404(SaleInvoice, pk=pk, is_deleted=False)
    initial = {
        'initial_paid_amount': invoice.paid_amount,
        'money_account': invoice.money_account_id,
    }
    form = SaleInvoiceForm(request.POST or None, instance=invoice, initial=initial)
    formset = SaleItemFormSet(request.POST or None, instance=invoice)
    if request.method == 'POST' and form.is_valid() and formset.is_valid():
        paid_amount = form.cleaned_data.get('initial_paid_amount') or 0
        items_data = _formset_items_data(formset)
        estimated_subtotal = sum(item['quantity'] * item['unit_price'] for item in items_data)
        estimated_total = estimated_subtotal + form.cleaned_data['delivery_fee']
        if paid_amount > estimated_total:
            form.add_error('initial_paid_amount', _('Initial payment cannot exceed invoice total.'))
        else:
            try:
                with transaction.atomic():
                    old_invoice = SaleInvoice.objects.select_for_update().get(pk=pk, is_deleted=False)
                    _reverse_sale_invoice(old_invoice, request.user, _('Reversal for edited sale invoice.'))
                    old_invoice.items.all().delete()
                    old_invoice.payments.all().delete()
                    invoice = form.save(commit=False)
                    invoice.created_by = invoice.created_by or request.user
                    invoice.save()
                    _apply_sale_invoice(invoice, items_data, paid_amount, form.cleaned_data['money_account'], request.user)
                messages.success(request, _('Sale invoice updated.'))
                return redirect('sale_detail', pk=invoice.pk)
            except ValidationError as exc:
                form.add_error(None, exc)
    return render(request, 'invoice_form.html', {'form': form, 'formset': formset, 'title': _('Edit Sale Invoice'), 'submit_label': _('Save Invoice')})


@admin_required
def sale_delete(request, pk):
    invoice = get_object_or_404(SaleInvoice, pk=pk, is_deleted=False)
    if request.method != 'POST':
        return redirect('sale_detail', pk=invoice.pk)
    try:
        with transaction.atomic():
            _reverse_sale_invoice(invoice, request.user, _('Reversal for deleted sale invoice.'))
            invoice.is_deleted = True
            invoice.save(update_fields=['is_deleted'])
        messages.success(request, _('Sale invoice deleted.'))
        return redirect('sale_list')
    except ValidationError as exc:
        messages.error(request, exc)
        return redirect('sale_detail', pk=invoice.pk)

# Create your views here.
