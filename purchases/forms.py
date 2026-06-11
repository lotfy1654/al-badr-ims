from django import forms
from django.forms import inlineformset_factory
from django.utils.translation import gettext_lazy as _

from money.models import MoneyAccount
from partners.models import Partner

from .models import PurchaseInvoice, PurchaseItem


class PurchaseInvoiceForm(forms.ModelForm):
    initial_paid_amount = forms.DecimalField(max_digits=12, decimal_places=2, min_value=0, required=False, initial=0, label=_('Initial Paid Amount'))
    money_account = forms.ModelChoiceField(queryset=MoneyAccount.objects.filter(is_active=True), required=False, label=_('Money Account'))

    class Meta:
        model = PurchaseInvoice
        fields = ['supplier', 'delivery_fee', 'notes']
        labels = {
            'supplier': _('Supplier'),
            'delivery_fee': _('Delivery Fee'),
            'notes': _('Notes'),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['supplier'].queryset = Partner.objects.filter(is_active=True, type__in=['supplier', 'both'])

    def clean(self):
        cleaned = super().clean()
        paid = cleaned.get('initial_paid_amount') or 0
        account = cleaned.get('money_account')
        if paid and not account:
            raise forms.ValidationError(_('Choose a money account when an initial payment is entered.'))
        return cleaned


PurchaseItemFormSet = inlineformset_factory(
    PurchaseInvoice,
    PurchaseItem,
    fields=['product', 'quantity', 'unit_price'],
    labels={'product': _('Product'), 'quantity': _('Quantity'), 'unit_price': _('Unit Price')},
    extra=1,
    can_delete=True,
    min_num=1,
    validate_min=True,
)
