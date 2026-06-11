from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from inventory.models import Product
from money.models import MoneyAccount
from partners.models import Partner


class SaleInvoice(models.Model):
    class PaymentStatus(models.TextChoices):
        PAID = 'paid', _('Paid')
        PARTIAL = 'partial', _('Partial')
        UNPAID = 'unpaid', _('Unpaid')

    customer = models.ForeignKey(Partner, on_delete=models.PROTECT, related_name='sale_invoices')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    delivery_fee = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    delivery_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    money_account = models.ForeignKey(MoneyAccount, on_delete=models.PROTECT, null=True, blank=True)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    paid_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    remaining_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    payment_status = models.CharField(max_length=20, choices=PaymentStatus.choices, default=PaymentStatus.UNPAID)
    notes = models.TextField(blank=True)
    is_deleted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Sale #{self.pk} - {self.customer}'

    @property
    def delivery_amount(self):
        return self.delivery_fee

    def recalculate_totals(self):
        subtotal = sum((item.total_price for item in self.items.all()), 0)
        self.subtotal = subtotal
        self.total_amount = self.subtotal + self.delivery_fee
        self.remaining_amount = self.total_amount - self.paid_amount
        if self.remaining_amount <= 0:
            self.payment_status = self.PaymentStatus.PAID
            self.remaining_amount = 0
        elif self.paid_amount > 0:
            self.payment_status = self.PaymentStatus.PARTIAL
        else:
            self.payment_status = self.PaymentStatus.UNPAID
        self.save(update_fields=['subtotal', 'delivery_fee', 'delivery_cost', 'total_amount', 'paid_amount', 'remaining_amount', 'payment_status'])


class SaleItem(models.Model):
    invoice = models.ForeignKey(SaleInvoice, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=12, decimal_places=2)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    total_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    def save(self, *args, **kwargs):
        self.total_price = self.quantity * self.unit_price
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.product} x {self.quantity}'

# Create your models here.
