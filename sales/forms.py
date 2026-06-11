from django import forms
from django.forms import inlineformset_factory
from django.utils.translation import gettext_lazy as _

from money.models import MoneyAccount
from partners.models import Partner

from .models import SaleInvoice, SaleItem


class SaleInvoiceForm(forms.ModelForm):
    initial_paid_amount = forms.DecimalField(max_digits=12, decimal_places=2, min_value=0, required=False, initial=0, label=_('Initial Paid Amount'))
    money_account = forms.ModelChoiceField(queryset=MoneyAccount.objects.filter(is_active=True), required=False, label=_('Money Account'))

    class Meta:
        model = SaleInvoice
        fields = ['customer', 'delivery_fee', 'delivery_cost', 'notes']
        labels = {
            'customer': _('Customer'),
            'delivery_fee': _('Delivery Fee'),
            'delivery_cost': _('Delivery Cost'),
            'notes': _('Notes'),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['customer'].queryset = Partner.objects.filter(is_active=True, type__in=['customer', 'both'])

    def clean(self):
        cleaned = super().clean()
        paid = cleaned.get('initial_paid_amount') or 0
        delivery_cost = cleaned.get('delivery_cost') or 0
        if paid and not cleaned.get('money_account'):
            raise forms.ValidationError(_('Choose a money account when an initial payment is entered.'))
        if delivery_cost and not cleaned.get('money_account'):
            raise forms.ValidationError(_('Choose a money account for delivery cost.'))
        return cleaned


SaleItemFormSet = inlineformset_factory(
    SaleInvoice,
    SaleItem,
    fields=['product', 'quantity', 'unit_price'],
    labels={'product': _('Product'), 'quantity': _('Quantity'), 'unit_price': _('Unit Price')},
    extra=1,
    can_delete=True,
    min_num=1,
    validate_min=True,
)
