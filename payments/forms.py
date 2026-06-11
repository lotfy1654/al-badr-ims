from django import forms
from django.utils.translation import gettext_lazy as _

from partners.models import Partner
from purchases.models import PurchaseInvoice
from sales.models import SaleInvoice

from .models import CustomerDebt, CustomerPayment, SupplierPayment


class CustomerDebtForm(forms.ModelForm):
    class Meta:
        model = CustomerDebt
        fields = ['customer', 'amount', 'reason', 'notes']
        labels = {
            'customer': _('Customer'),
            'amount': _('Amount'),
            'reason': _('Reason'),
            'notes': _('Notes'),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['customer'].queryset = Partner.objects.filter(is_active=True, type__in=['customer', 'both'])


class CustomerPaymentForm(forms.ModelForm):
    class Meta:
        model = CustomerPayment
        fields = ['customer', 'sale_invoice', 'customer_debt', 'money_account', 'amount', 'notes']
        labels = {
            'customer': _('Customer'),
            'sale_invoice': _('Sale Invoice'),
            'customer_debt': _('Customer Debt'),
            'money_account': _('Money Account'),
            'amount': _('Amount'),
            'notes': _('Notes'),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['customer'].queryset = Partner.objects.filter(is_active=True, type__in=['customer', 'both'])
        self.fields['sale_invoice'].queryset = SaleInvoice.objects.filter(is_deleted=False, remaining_amount__gt=0)
        self.fields['sale_invoice'].required = False
        self.fields['customer_debt'].queryset = CustomerDebt.objects.filter(is_deleted=False, remaining_amount__gt=0)
        self.fields['customer_debt'].required = False


class SupplierPaymentForm(forms.ModelForm):
    class Meta:
        model = SupplierPayment
        fields = ['supplier', 'purchase_invoice', 'money_account', 'amount', 'notes']
        labels = {
            'supplier': _('Supplier'),
            'purchase_invoice': _('Purchase Invoice'),
            'money_account': _('Money Account'),
            'amount': _('Amount'),
            'notes': _('Notes'),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['supplier'].queryset = Partner.objects.filter(is_active=True, type__in=['supplier', 'both'])
        self.fields['purchase_invoice'].queryset = PurchaseInvoice.objects.filter(is_deleted=False, remaining_amount__gt=0)
