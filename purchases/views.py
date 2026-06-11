from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext_lazy as _

from accounts.permissions import admin_required
from al_badr.pdf import build_invoice_pdf, pdf_response
from inventory.models import StockMovement
from money.models import MoneyMovement
from payments.models import SupplierPayment

from .forms import PurchaseInvoiceForm, PurchaseItemFormSet
from .models import PurchaseInvoice, PurchaseItem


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


def _reverse_purchase_invoice(invoice, user, reason):
    for item in invoice.items.select_related('product'):
        item.product.apply_stock_change(
            StockMovement.MovementType.RETURN_OUT,
            -item.quantity,
            user,
            reference=f'purchase-{invoice.pk}',
            notes=reason,
        )
    for payment in invoice.payments.select_related('money_account'):
        payment.money_account.apply_money_change(
            MoneyMovement.MovementType.ADJUSTMENT,
            payment.amount,
            user,
            reference=f'purchase-{invoice.pk}',
            notes=reason,
        )


def _apply_purchase_invoice(invoice, items_data, paid_amount, money_account, user):
    invoice.paid_amount = paid_amount
    invoice.save()
    for item in items_data:
        PurchaseItem.objects.create(invoice=invoice, **item)
    invoice.recalculate_totals()
    for item in invoice.items.select_related('product'):
        item.product.apply_stock_change(
            StockMovement.MovementType.PURCHASE,
            item.quantity,
            user,
            reference=f'purchase-{invoice.pk}',
        )
    if paid_amount:
        money_account.apply_money_change(
            MoneyMovement.MovementType.SUPPLIER_PAYMENT,
            -paid_amount,
            user,
            reference=f'purchase-{invoice.pk}',
        )
        SupplierPayment.objects.create(
            supplier=invoice.supplier,
            purchase_invoice=invoice,
            money_account=money_account,
            amount=paid_amount,
            created_by=user,
            notes=_('Initial purchase payment'),
        )


@login_required
def purchase_list(request):
    invoices = PurchaseInvoice.objects.select_related('supplier', 'created_by').filter(is_deleted=False)
    search_query = request.GET.get('q', '').strip()
    status_filter = request.GET.get('status', '').strip()
    if search_query:
        invoices = invoices.filter(supplier__name__icontains=search_query)
    if status_filter in PurchaseInvoice.PaymentStatus.values:
        invoices = invoices.filter(payment_status=status_filter)
    return render(request, 'purchases/purchase_list.html', {
        'invoices': invoices,
        'search_query': search_query,
        'status_filter': status_filter,
        'payment_statuses': PurchaseInvoice.PaymentStatus.choices,
    })


@login_required
def purchase_detail(request, pk):
    invoice = get_object_or_404(PurchaseInvoice.objects.select_related('supplier', 'created_by'), pk=pk, is_deleted=False)
    return render(request, 'purchases/purchase_detail.html', {'invoice': invoice})


@login_required
def purchase_pdf(request, pk):
    invoice = get_object_or_404(
        PurchaseInvoice.objects.select_related('supplier', 'created_by').prefetch_related('items__product'),
        pk=pk,
        is_deleted=False,
    )
    content = build_invoice_pdf(invoice, 'purchase')
    return pdf_response(content, f'purchase-invoice-{invoice.pk}.pdf')


@login_required
def purchase_create(request):
    form = PurchaseInvoiceForm(request.POST or None)
    formset = PurchaseItemFormSet(request.POST or None)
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
                    _apply_purchase_invoice(invoice, items_data, paid_amount, form.cleaned_data['money_account'], request.user)
                messages.success(request, _('Purchase invoice created.'))
                return redirect('purchase_detail', pk=invoice.pk)
            except ValidationError as exc:
                form.add_error(None, exc)
    return render(request, 'invoice_form.html', {'form': form, 'formset': formset, 'title': _('Add Purchase Invoice'), 'submit_label': _('Create Invoice')})


@admin_required
def purchase_edit(request, pk):
    invoice = get_object_or_404(PurchaseInvoice, pk=pk, is_deleted=False)
    first_payment = invoice.payments.order_by('created_at').first()
    initial = {
        'initial_paid_amount': invoice.paid_amount,
        'money_account': first_payment.money_account_id if first_payment else None,
    }
    form = PurchaseInvoiceForm(request.POST or None, instance=invoice, initial=initial)
    formset = PurchaseItemFormSet(request.POST or None, instance=invoice)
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
                    old_invoice = PurchaseInvoice.objects.select_for_update().get(pk=pk, is_deleted=False)
                    _reverse_purchase_invoice(old_invoice, request.user, _('Reversal for edited purchase invoice.'))
                    old_invoice.items.all().delete()
                    old_invoice.payments.all().delete()
                    invoice = form.save(commit=False)
                    invoice.created_by = invoice.created_by or request.user
                    invoice.save()
                    _apply_purchase_invoice(invoice, items_data, paid_amount, form.cleaned_data['money_account'], request.user)
                messages.success(request, _('Purchase invoice updated.'))
                return redirect('purchase_detail', pk=invoice.pk)
            except ValidationError as exc:
                form.add_error(None, exc)
    return render(request, 'invoice_form.html', {'form': form, 'formset': formset, 'title': _('Edit Purchase Invoice'), 'submit_label': _('Save Invoice')})


@admin_required
def purchase_delete(request, pk):
    invoice = get_object_or_404(PurchaseInvoice, pk=pk, is_deleted=False)
    if request.method != 'POST':
        return redirect('purchase_detail', pk=invoice.pk)
    try:
        with transaction.atomic():
            _reverse_purchase_invoice(invoice, request.user, _('Reversal for deleted purchase invoice.'))
            invoice.is_deleted = True
            invoice.save(update_fields=['is_deleted'])
        messages.success(request, _('Purchase invoice deleted.'))
        return redirect('purchase_list')
    except ValidationError as exc:
        messages.error(request, exc)
        return redirect('purchase_detail', pk=invoice.pk)

# Create your views here.
