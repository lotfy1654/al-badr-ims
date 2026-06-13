from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext_lazy as _

from al_badr.pdf import build_invoice_pdf, pdf_response

from .forms import QuotationForm, QuotationItemFormSet
from .models import Quotation, QuotationItem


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


def _save_quotation(form, formset, user):
    items_data = _formset_items_data(formset)
    quotation = form.save(commit=False)
    if not quotation.created_by_id:
        quotation.created_by = user
    quotation.save()
    quotation.items.all().delete()
    for item in items_data:
        QuotationItem.objects.create(quotation=quotation, **item)
    quotation.recalculate_totals()
    return quotation


@login_required
def quotation_list(request):
    quotations = Quotation.objects.select_related('customer', 'created_by').prefetch_related('items')
    return render(request, 'quotations/quotation_list.html', {'quotations': quotations})


@login_required
def quotation_detail(request, pk):
    quotation = get_object_or_404(
        Quotation.objects.select_related('customer', 'created_by').prefetch_related('items__product'),
        pk=pk,
    )
    return render(request, 'quotations/quotation_detail.html', {'quotation': quotation})


@login_required
def quotation_pdf(request, pk):
    quotation = get_object_or_404(
        Quotation.objects.select_related('customer', 'created_by').prefetch_related('items__product'),
        pk=pk,
    )
    content = build_invoice_pdf(quotation, 'quote')
    return pdf_response(content, f'quotation-{quotation.pk}.pdf')


@login_required
def quotation_create(request):
    form = QuotationForm(request.POST or None)
    formset = QuotationItemFormSet(request.POST or None)
    if request.method == 'POST' and form.is_valid() and formset.is_valid():
        with transaction.atomic():
            quotation = _save_quotation(form, formset, request.user)
        messages.success(request, _('Quotation created.'))
        return redirect('quotation_detail', pk=quotation.pk)
    return render(request, 'invoice_form.html', {
        'form': form,
        'formset': formset,
        'title': _('Add Quotation'),
        'submit_label': _('Save Quotation'),
    })


@login_required
def quotation_edit(request, pk):
    quotation = get_object_or_404(Quotation, pk=pk)
    form = QuotationForm(request.POST or None, instance=quotation)
    formset = QuotationItemFormSet(request.POST or None, instance=quotation)
    if request.method == 'POST' and form.is_valid() and formset.is_valid():
        with transaction.atomic():
            quotation = _save_quotation(form, formset, request.user)
        messages.success(request, _('Quotation updated.'))
        return redirect('quotation_detail', pk=quotation.pk)
    return render(request, 'invoice_form.html', {
        'form': form,
        'formset': formset,
        'title': _('Edit Quotation'),
        'submit_label': _('Save Quotation'),
    })
