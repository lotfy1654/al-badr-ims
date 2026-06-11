from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _


class Product(models.Model):
    class Unit(models.TextChoices):
        KG = 'KG', _('KG')
        LITER = 'L', _('Liter')
        PIECES = 'PCS', _('Pieces')
        BAG = 'BAG', _('Bag')
        BOX = 'BOX', _('Box')
        GALLON = 'GAL', _('Gallon')

    name = models.CharField(max_length=200, unique=True)
    unit = models.CharField(max_length=50, choices=Unit.choices)
    purchase_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    sale_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    current_stock = models.DecimalField(max_digits=12, decimal_places=2, default=0, editable=False)
    minimum_stock = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f'{self.name} ({self.unit})'

    @property
    def stock_value(self):
        return self.current_stock * self.purchase_price

    def apply_stock_change(self, movement_type, quantity, user, reference='', notes=''):
        quantity = Decimal(quantity)
        if quantity == 0:
            raise ValidationError(_('Quantity cannot be zero.'))

        stock_before = self.current_stock
        stock_after = stock_before + quantity
        if stock_after < 0:
            raise ValidationError(_('Not enough stock for %(product)s. Available: %(stock)s.') % {'product': self.name, 'stock': stock_before})

        self.current_stock = stock_after
        self.save(update_fields=['current_stock'])
        return StockMovement.objects.create(
            product=self,
            movement_type=movement_type,
            quantity=quantity,
            stock_before=stock_before,
            stock_after=stock_after,
            created_by=user,
            reference=reference,
            notes=notes,
        )


class StockMovement(models.Model):
    class MovementType(models.TextChoices):
        PURCHASE = 'purchase', _('Purchase')
        SALE = 'sale', _('Sale')
        LOST = 'lost', _('Lost')
        DAMAGED = 'damaged', _('Damaged')
        ADJUSTMENT = 'adjustment', _('Adjustment')
        RETURN_IN = 'return_in', _('Return In')
        RETURN_OUT = 'return_out', _('Return Out')

    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name='stock_movements')
    movement_type = models.CharField(max_length=20, choices=MovementType.choices)
    quantity = models.DecimalField(max_digits=12, decimal_places=2)
    stock_before = models.DecimalField(max_digits=12, decimal_places=2)
    stock_after = models.DecimalField(max_digits=12, decimal_places=2)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    reference = models.CharField(max_length=120, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.product} {self.movement_type} {self.quantity}'

# Create your models here.
