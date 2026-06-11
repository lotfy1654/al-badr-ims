from django import forms
from django.utils.translation import gettext_lazy as _

from .models import Expense, MoneyAccount


class MoneyAccountForm(forms.ModelForm):
    class Meta:
        model = MoneyAccount
        fields = ['name', 'account_type', 'notes', 'is_active']
        labels = {
            'name': _('Name'),
            'account_type': _('Account Type'),
            'notes': _('Notes'),
            'is_active': _('Active'),
        }


class MoneyTransferForm(forms.Form):
    from_account = forms.ModelChoiceField(queryset=MoneyAccount.objects.filter(is_active=True), label=_('From Account'))
    to_account = forms.ModelChoiceField(queryset=MoneyAccount.objects.filter(is_active=True), label=_('To Account'))
    amount = forms.DecimalField(max_digits=12, decimal_places=2, min_value=0.01, label=_('Amount'))
    notes = forms.CharField(widget=forms.Textarea, required=False, label=_('Notes'))

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('from_account') == cleaned.get('to_account'):
            raise forms.ValidationError(_('Transfer accounts must be different.'))
        return cleaned


class MoneyAdjustmentForm(forms.Form):
    account = forms.ModelChoiceField(queryset=MoneyAccount.objects.filter(is_active=True), label=_('Account'))
    amount = forms.DecimalField(max_digits=12, decimal_places=2, label=_('Amount'), help_text=_('Positive adds money; negative removes money.'))
    notes = forms.CharField(widget=forms.Textarea, required=False, label=_('Notes'))


class PersonMoneyAddForm(forms.Form):
    account = forms.ModelChoiceField(
        queryset=MoneyAccount.objects.filter(is_active=True, account_type=MoneyAccount.AccountType.PERSON_HOLDER),
        label=_('Person Holder'),
    )
    amount = forms.DecimalField(max_digits=12, decimal_places=2, min_value=0.01, label=_('Amount'))
    notes = forms.CharField(widget=forms.Textarea, required=False, label=_('Notes'))


class ExpenseForm(forms.ModelForm):
    class Meta:
        model = Expense
        fields = ['money_account', 'recipient_name', 'amount', 'reason', 'notes']
        labels = {
            'money_account': _('Money Account'),
            'recipient_name': _('Recipient'),
            'amount': _('Amount'),
            'reason': _('Reason'),
            'notes': _('Notes'),
        }

    def clean_amount(self):
        amount = self.cleaned_data['amount']
        if amount <= 0:
            raise forms.ValidationError(_('Expense amount must be greater than zero.'))
        return amount
