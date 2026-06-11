from django.db import models
from django.utils.translation import gettext_lazy as _


class Partner(models.Model):
    class PartnerType(models.TextChoices):
        SUPPLIER = 'supplier', _('Supplier')
        CUSTOMER = 'customer', _('Customer')
        BOTH = 'both', _('Both')

    name = models.CharField(max_length=200)
    phone = models.CharField(max_length=50, blank=True)
    address = models.TextField(blank=True)
    type = models.CharField(max_length=20, choices=PartnerType.choices)
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

    @property
    def is_supplier(self):
        return self.type in {self.PartnerType.SUPPLIER, self.PartnerType.BOTH}

    @property
    def is_customer(self):
        return self.type in {self.PartnerType.CUSTOMER, self.PartnerType.BOTH}

# Create your models here.
