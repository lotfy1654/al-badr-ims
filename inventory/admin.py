from django.contrib import admin

from .models import Product, StockMovement


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'unit', 'purchase_price', 'sale_price', 'current_stock', 'minimum_stock', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name',)


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ('product', 'movement_type', 'quantity', 'stock_before', 'stock_after', 'created_by', 'created_at')
    list_filter = ('movement_type', 'created_at')
    search_fields = ('product__name', 'reference')
    readonly_fields = ('product', 'movement_type', 'quantity', 'stock_before', 'stock_after', 'created_by', 'reference', 'notes')

# Register your models here.
