from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from inventory.models import Product
from partners.models import Partner


class Quotation(models.Model):
    customer = models.ForeignKey(Partner, on_delete=models.PROTECT, related_name='quotations')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    delivery_fee = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Quotation #{self.pk} - {self.customer}'

    def recalculate_totals(self):
        self.subtotal = sum((item.total_price for item in self.items.all()), 0)
        self.total_amount = self.subtotal + self.delivery_fee
        self.save(update_fields=['subtotal', 'delivery_fee', 'total_amount', 'updated_at'])


class QuotationItem(models.Model):
    quotation = models.ForeignKey(Quotation, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=12, decimal_places=2)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    total_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    def save(self, *args, **kwargs):
        self.total_price = self.quantity * self.unit_price
        super().save(*args, **kwargs)

    def __str__(self):
        return _('%(product)s x %(quantity)s') % {
            'product': self.product,
            'quantity': self.quantity,
        }
