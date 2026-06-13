from django import forms
from django.forms import inlineformset_factory
from django.utils.translation import gettext_lazy as _

from partners.models import Partner

from .models import Quotation, QuotationItem


class QuotationForm(forms.ModelForm):
    class Meta:
        model = Quotation
        fields = ['customer', 'delivery_fee', 'notes']
        labels = {
            'customer': _('Customer'),
            'delivery_fee': _('Delivery Fee'),
            'notes': _('Notes'),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['customer'].queryset = Partner.objects.filter(is_active=True, type__in=['customer', 'both'])


QuotationItemFormSet = inlineformset_factory(
    Quotation,
    QuotationItem,
    fields=['product', 'quantity', 'unit_price'],
    labels={'product': _('Product'), 'quantity': _('Quantity'), 'unit_price': _('Unit Price')},
    extra=1,
    can_delete=True,
    min_num=1,
    validate_min=True,
)
