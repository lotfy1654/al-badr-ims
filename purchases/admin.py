from django.contrib import admin

from .models import PurchaseInvoice, PurchaseItem


class PurchaseItemInline(admin.TabularInline):
    model = PurchaseItem
    extra = 0


@admin.register(PurchaseInvoice)
class PurchaseInvoiceAdmin(admin.ModelAdmin):
    list_display = ('id', 'supplier', 'total_amount', 'paid_amount', 'remaining_amount', 'payment_status', 'created_by', 'created_at')
    list_filter = ('payment_status', 'created_at')
    search_fields = ('supplier__name',)
    inlines = [PurchaseItemInline]

# Register your models here.
