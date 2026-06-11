from django.contrib import admin

from .models import CustomerDebt, CustomerPayment, SupplierPayment


@admin.register(CustomerDebt)
class CustomerDebtAdmin(admin.ModelAdmin):
    list_display = ('customer', 'amount', 'paid_amount', 'remaining_amount', 'payment_status', 'created_by', 'created_at')
    list_filter = ('payment_status', 'created_at')
    search_fields = ('customer__name', 'reason')


@admin.register(CustomerPayment)
class CustomerPaymentAdmin(admin.ModelAdmin):
    list_display = ('customer', 'sale_invoice', 'customer_debt', 'money_account', 'amount', 'created_by', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('customer__name',)


@admin.register(SupplierPayment)
class SupplierPaymentAdmin(admin.ModelAdmin):
    list_display = ('supplier', 'purchase_invoice', 'money_account', 'amount', 'created_by', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('supplier__name',)

# Register your models here.
