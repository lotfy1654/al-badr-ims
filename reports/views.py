from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.shortcuts import render

from accounts.permissions import admin_required
from accounts.permissions import is_admin_user
from inventory.models import Product, StockMovement
from money.models import Expense, MoneyAccount
from partners.models import Partner
from payments.models import CustomerDebt
from purchases.models import PurchaseInvoice
from sales.models import SaleInvoice


def _money(value):
    return value or 0


@login_required
def dashboard(request):
    admin = is_admin_user(request.user)
    purchases = PurchaseInvoice.objects.filter(is_deleted=False)
    sales = SaleInvoice.objects.filter(is_deleted=False)
    customer_manual_debts = CustomerDebt.objects.filter(is_deleted=False)
    debt_purchases = purchases
    debt_sales = sales
    debt_customer_manual_debts = customer_manual_debts
    expenses = Expense.objects.all()
    if not admin:
        purchases = purchases.filter(created_by=request.user)
        sales = sales.filter(created_by=request.user)
        customer_manual_debts = customer_manual_debts.filter(created_by=request.user)
        expenses = expenses.filter(spent_by=request.user)

    total_money = _money(MoneyAccount.objects.aggregate(total=Sum('current_balance'))['total'])
    customer_debts = _money(debt_sales.aggregate(total=Sum('remaining_amount'))['total']) + _money(debt_customer_manual_debts.aggregate(total=Sum('remaining_amount'))['total'])
    supplier_debts = _money(debt_purchases.aggregate(total=Sum('remaining_amount'))['total'])
    stock_value = sum((p.stock_value for p in Product.objects.all()), 0)

    context = {
        'is_admin': admin,
        'total_products': Product.objects.count(),
        'total_suppliers': Partner.objects.filter(type__in=['supplier', 'both']).count(),
        'total_customers': Partner.objects.filter(type__in=['customer', 'both']).count(),
        'total_purchases': _money(purchases.aggregate(total=Sum('total_amount'))['total']),
        'total_sales': _money(sales.aggregate(total=Sum('total_amount'))['total']),
        'customer_debts': customer_debts,
        'supplier_debts': supplier_debts,
        'total_expenses': _money(expenses.aggregate(total=Sum('amount'))['total']),
        'money_accounts': MoneyAccount.objects.all(),
        'total_money': total_money,
        'stock_value': stock_value,
        'total_business_value': stock_value + total_money + customer_debts - supplier_debts,
    }
    context['low_stock'] = [p for p in Product.objects.all() if p.current_stock <= p.minimum_stock]
    return render(request, 'reports/dashboard.html', context)


@login_required
def stock_report(request):
    products = Product.objects.all()
    return render(request, 'reports/stock_report.html', {'products': products})


@login_required
def debt_report(request):
    customer_debts = SaleInvoice.objects.filter(remaining_amount__gt=0, is_deleted=False).select_related('customer')
    manual_customer_debts = CustomerDebt.objects.filter(remaining_amount__gt=0, is_deleted=False).select_related('customer', 'created_by')
    supplier_debts = PurchaseInvoice.objects.filter(remaining_amount__gt=0, is_deleted=False).select_related('supplier')
    return render(request, 'reports/debt_report.html', {
        'customer_debts': customer_debts,
        'manual_customer_debts': manual_customer_debts,
        'supplier_debts': supplier_debts,
    })


@admin_required
def profit_report(request):
    sales = SaleInvoice.objects.filter(is_deleted=False).prefetch_related('items__product')
    total_sales = _money(sales.aggregate(total=Sum('total_amount'))['total'])
    delivery_costs = _money(sales.aggregate(total=Sum('delivery_cost'))['total'])
    expenses = _money(Expense.objects.aggregate(total=Sum('amount'))['total'])
    cogs = sum((item.quantity * item.product.purchase_price for invoice in sales for item in invoice.items.all()), 0)
    profit = total_sales - cogs - delivery_costs - expenses
    return render(request, 'reports/profit_report.html', {'total_sales': total_sales, 'cogs': cogs, 'delivery_costs': delivery_costs, 'expenses': expenses, 'profit': profit})


@login_required
def lost_damaged_report(request):
    movements = StockMovement.objects.filter(movement_type__in=[StockMovement.MovementType.LOST, StockMovement.MovementType.DAMAGED]).select_related('product', 'created_by')
    return render(request, 'reports/lost_damaged_report.html', {'movements': movements})

# Create your views here.
