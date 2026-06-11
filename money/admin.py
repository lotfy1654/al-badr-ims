from django.contrib import admin

from .models import Expense, MoneyAccount, MoneyMovement


@admin.register(MoneyAccount)
class MoneyAccountAdmin(admin.ModelAdmin):
    list_display = ('name', 'account_type', 'current_balance', 'is_active')
    list_filter = ('account_type', 'is_active')
    search_fields = ('name',)


@admin.register(MoneyMovement)
class MoneyMovementAdmin(admin.ModelAdmin):
    list_display = ('account', 'movement_type', 'amount', 'balance_before', 'balance_after', 'created_by', 'created_at')
    list_filter = ('movement_type', 'created_at')
    search_fields = ('account__name', 'reference')
    readonly_fields = ('account', 'movement_type', 'amount', 'balance_before', 'balance_after', 'created_by', 'reference', 'notes')


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ('recipient_name', 'reason', 'amount', 'money_account', 'spent_by', 'created_at')
    list_filter = ('created_at', 'money_account')
    search_fields = ('recipient_name', 'reason', 'spent_by__username')
    readonly_fields = ('money_movement',)

# Register your models here.
