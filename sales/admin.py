from django.contrib import admin

from .models import SaleInvoice, SaleItem


class SaleItemInline(admin.TabularInline):
    model = SaleItem
    extra = 0


@admin.register(SaleInvoice)
class SaleInvoiceAdmin(admin.ModelAdmin):
    list_display = ('id', 'customer', 'total_amount', 'paid_amount', 'remaining_amount', 'payment_status', 'created_by', 'created_at')
    list_filter = ('payment_status', 'created_at')
    search_fields = ('customer__name',)
    inlines = [SaleItemInline]

# Register your models here.
