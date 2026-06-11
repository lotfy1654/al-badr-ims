from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _


class MoneyAccount(models.Model):
    class AccountType(models.TextChoices):
        CASH = 'cash', _('Cash')
        VODAFONE_CASH = 'vodafone_cash', _('Vodafone Cash')
        INSTAPAY = 'instapay', _('InstaPay')
        PERSON_HOLDER = 'person_holder', _('Person Holder')
        OTHER = 'other', _('Other')

    name = models.CharField(max_length=200, unique=True)
    account_type = models.CharField(max_length=30, choices=AccountType.choices)
    current_balance = models.DecimalField(max_digits=12, decimal_places=2, default=0, editable=False)
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

    def apply_money_change(self, movement_type, amount, user, reference='', notes='', allow_negative=False):
        amount = Decimal(amount)
        if amount == 0:
            raise ValidationError(_('Amount cannot be zero.'))

        balance_before = self.current_balance
        balance_after = balance_before + amount
        if balance_after < 0 and not allow_negative:
            raise ValidationError(_('Not enough money in %(account)s. Available: %(balance)s.') % {'account': self.name, 'balance': balance_before})

        self.current_balance = balance_after
        self.save(update_fields=['current_balance'])
        return MoneyMovement.objects.create(
            account=self,
            movement_type=movement_type,
            amount=amount,
            balance_before=balance_before,
            balance_after=balance_after,
            created_by=user,
            reference=reference,
            notes=notes,
        )


class MoneyMovement(models.Model):
    class MovementType(models.TextChoices):
        CUSTOMER_PAYMENT = 'customer_payment', _('Customer Payment')
        SUPPLIER_PAYMENT = 'supplier_payment', _('Supplier Payment')
        DELIVERY_COST = 'delivery_cost', _('Delivery Cost')
        TRANSFER_IN = 'transfer_in', _('Transfer In')
        TRANSFER_OUT = 'transfer_out', _('Transfer Out')
        ADJUSTMENT = 'adjustment', _('Adjustment')
        DEPOSIT = 'deposit', _('Deposit')
        WITHDRAWAL = 'withdrawal', _('Withdrawal')
        EXPENSE = 'expense', _('Expense')

    account = models.ForeignKey(MoneyAccount, on_delete=models.PROTECT, related_name='movements')
    movement_type = models.CharField(max_length=30, choices=MovementType.choices)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    balance_before = models.DecimalField(max_digits=12, decimal_places=2)
    balance_after = models.DecimalField(max_digits=12, decimal_places=2)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    reference = models.CharField(max_length=120, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.account} {self.movement_type} {self.amount}'


class Expense(models.Model):
    money_account = models.ForeignKey(MoneyAccount, on_delete=models.PROTECT, related_name='expenses')
    spent_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='recorded_expenses')
    recipient_name = models.CharField(max_length=200)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    reason = models.CharField(max_length=255)
    notes = models.TextField(blank=True)
    money_movement = models.OneToOneField(MoneyMovement, on_delete=models.PROTECT, null=True, blank=True, related_name='expense')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.recipient_name} - {self.amount}'
