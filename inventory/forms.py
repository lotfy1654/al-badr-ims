from django import forms
from django.utils.translation import gettext_lazy as _

from .models import Product, StockMovement


class ProductForm(forms.ModelForm):
    unit = forms.ChoiceField(choices=Product.Unit.choices, label=_('Unit'))
    initial_stock = forms.DecimalField(
        max_digits=12,
        decimal_places=2,
        required=False,
        initial=0,
        label=_('Initial Stock'),
        help_text=_('Enter initial quantity if available.'),
    )

    class Meta:
        model = Product
        fields = ['name', 'unit', 'initial_stock', 'purchase_price', 'sale_price', 'minimum_stock', 'is_active']
        labels = {
            'name': _('Name'),
            'unit': _('Unit'),
            'purchase_price': _('Purchase Price'),
            'sale_price': _('Sale Price'),
            'minimum_stock': _('Minimum Stock'),
            'is_active': _('Active'),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields.pop('initial_stock', None)
            self.fields['stock_quantity'] = forms.DecimalField(
                max_digits=12,
                decimal_places=2,
                min_value=0,
                initial=self.instance.current_stock,
                label=_('Stock'),
                help_text=_('Admin-only stock correction.'),
            )


class StockAdjustmentForm(forms.Form):
    product = forms.ModelChoiceField(queryset=Product.objects.filter(is_active=True), label=_('Product'))
    movement_type = forms.ChoiceField(
        label=_('Type'),
        choices=[
            (StockMovement.MovementType.LOST, _('Lost')),
            (StockMovement.MovementType.DAMAGED, _('Damaged')),
            (StockMovement.MovementType.ADJUSTMENT, _('Adjustment')),
            (StockMovement.MovementType.RETURN_IN, _('Return In')),
            (StockMovement.MovementType.RETURN_OUT, _('Return Out')),
        ],
    )
    quantity = forms.DecimalField(
        max_digits=12,
        decimal_places=2,
        label=_('Quantity'),
        help_text=_('Use a positive number; direction is based on movement type.'),
    )
    notes = forms.CharField(widget=forms.Textarea, required=False, label=_('Notes'))
