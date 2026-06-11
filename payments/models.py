from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from money.models import MoneyAccount
from partners.models import Partner
from purchases.models import PurchaseInvoice
from sales.models import SaleInvoice


class CustomerDebt(models.Model):
    class PaymentStatus(models.TextChoices):
        PAID = 'paid', _('Paid')
        PARTIAL = 'partial', _('Partial')
        UNPAID = 'unpaid', _('Unpaid')

    customer = models.ForeignKey(Partner, on_delete=models.PROTECT, related_name='manual_debts')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    paid_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    remaining_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    payment_status = models.CharField(max_length=20, choices=PaymentStatus.choices, default=PaymentStatus.UNPAID)
    reason = models.CharField(max_length=255)
    notes = models.TextField(blank=True)
    is_deleted = models.BooleanField(default=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.customer} debt {self.amount}'

    def recalculate_totals(self):
        self.remaining_amount = self.amount - self.paid_amount
        if self.remaining_amount <= 0:
            self.payment_status = self.PaymentStatus.PAID
            self.remaining_amount = 0
        elif self.paid_amount > 0:
            self.payment_status = self.PaymentStatus.PARTIAL
        else:
            self.payment_status = self.PaymentStatus.UNPAID
        self.save(update_fields=['paid_amount', 'remaining_amount', 'payment_status'])


class CustomerPayment(models.Model):
    customer = models.ForeignKey(Partner, on_delete=models.PROTECT, related_name='customer_payments')
    sale_invoice = models.ForeignKey(SaleInvoice, on_delete=models.PROTECT, related_name='payments', null=True, blank=True)
    customer_debt = models.ForeignKey(CustomerDebt, on_delete=models.PROTECT, related_name='payments', null=True, blank=True)
    money_account = models.ForeignKey(MoneyAccount, on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.customer} paid {self.amount}'


class CustomerPaymentAllocation(models.Model):
    payment = models.ForeignKey(CustomerPayment, on_delete=models.CASCADE, related_name='allocations')
    sale_invoice = models.ForeignKey(SaleInvoice, on_delete=models.PROTECT, null=True, blank=True)
    customer_debt = models.ForeignKey(CustomerDebt, on_delete=models.PROTECT, null=True, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f'{self.payment} allocation {self.amount}'


class SupplierPayment(models.Model):
    supplier = models.ForeignKey(Partner, on_delete=models.PROTECT, related_name='supplier_payments')
    purchase_invoice = models.ForeignKey(PurchaseInvoice, on_delete=models.PROTECT, related_name='payments')
    money_account = models.ForeignKey(MoneyAccount, on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.supplier} received {self.amount}'

# Create your models here.
