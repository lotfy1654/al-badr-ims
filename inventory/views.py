from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext_lazy as _

from accounts.permissions import admin_required, is_admin_user

from .forms import ProductForm, StockAdjustmentForm
from .models import Product, StockMovement


@login_required
def product_list(request):
    products = Product.objects.all()
    return render(request, 'inventory/product_list.html', {'products': products, 'is_admin': is_admin_user(request.user)})


@admin_required
def product_create(request):
    form = ProductForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        product = form.save()
        initial_stock = form.cleaned_data.get('initial_stock') or Decimal('0')
        if initial_stock > 0:
            product.apply_stock_change(
                movement_type=StockMovement.MovementType.ADJUSTMENT,
                quantity=initial_stock,
                user=request.user,
                reference=_('Initial Stock'),
                notes=_('Initial stock added during product creation.')
            )
        messages.success(request, _('Product saved successfully.'))
        return redirect('product_list')
    return render(request, 'form.html', {'form': form, 'title': _('Add Product')})


@admin_required
def product_edit(request, pk):
    product = get_object_or_404(Product, pk=pk)
    form = ProductForm(request.POST or None, instance=product)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                locked_product = Product.objects.select_for_update().get(pk=pk)
                old_stock = locked_product.current_stock
                form.instance = locked_product
                product = form.save()
                new_stock = form.cleaned_data.get('stock_quantity')
                if new_stock is not None and new_stock != old_stock:
                    product.apply_stock_change(
                        movement_type=StockMovement.MovementType.ADJUSTMENT,
                        quantity=new_stock - old_stock,
                        user=request.user,
                        reference='product-edit',
                        notes=_('Stock corrected from product edit.'),
                    )
            messages.success(request, _('Product updated successfully.'))
            return redirect('product_list')
        except ValidationError as exc:
            form.add_error(None, exc)
    return render(request, 'form.html', {'form': form, 'title': _('Edit Product')})


@admin_required
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == 'POST':
        from django.db.models import ProtectedError
        try:
            product.delete()
            messages.success(request, _('Product deleted successfully.'))
        except ProtectedError:
            product.is_active = False
            product.save(update_fields=['is_active'])
            messages.warning(request, _('Product could not be deleted because it is linked to other records. It has been deactivated instead.'))
        return redirect('product_list')
    return render(request, 'form.html', {'title': _('Delete Product?'), 'is_delete': True})


@login_required
def stock_movements(request):
    movements = StockMovement.objects.select_related('product', 'created_by')[:200]
    return render(request, 'inventory/stock_movements.html', {'movements': movements})


@admin_required
def stock_adjustment(request):
    form = StockAdjustmentForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        product = form.cleaned_data['product']
        movement_type = form.cleaned_data['movement_type']
        quantity = Decimal(form.cleaned_data['quantity'])
        if movement_type in {StockMovement.MovementType.LOST, StockMovement.MovementType.DAMAGED, StockMovement.MovementType.RETURN_OUT}:
            quantity = -abs(quantity)
        elif movement_type == StockMovement.MovementType.RETURN_IN:
            quantity = abs(quantity)
        try:
            with transaction.atomic():
                product.apply_stock_change(movement_type, quantity, request.user, reference='manual-adjustment', notes=form.cleaned_data['notes'])
            messages.success(request, _('Stock adjustment recorded.'))
            return redirect('stock_movements')
        except ValidationError as exc:
            form.add_error(None, exc)
    return render(request, 'form.html', {'form': form, 'title': _('Stock Adjustment')})

# Create your views here.
