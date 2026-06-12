from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from inventory.models import Product
from money.models import MoneyAccount
from partners.models import Partner
from payments.models import CustomerDebt
from purchases.models import PurchaseInvoice


class DashboardTotalsTests(TestCase):
    def test_dashboard_total_business_value_subtracts_supplier_debts(self):
        User = get_user_model()
        user = User.objects.create_user(username='employee', password='pass')
        customer = Partner.objects.create(name='Customer', type=Partner.PartnerType.CUSTOMER)
        supplier = Partner.objects.create(name='Supplier', type=Partner.PartnerType.SUPPLIER)
        Product.objects.create(
            name='Chlorine',
            unit=Product.Unit.KG,
            purchase_price=10,
            sale_price=15,
            current_stock=5,
        )
        MoneyAccount.objects.create(
            name='Cash',
            account_type=MoneyAccount.AccountType.CASH,
            current_balance=100,
        )
        CustomerDebt.objects.create(
            customer=customer,
            amount=40,
            remaining_amount=40,
            reason='Old balance',
            created_by=user,
        )
        PurchaseInvoice.objects.create(
            supplier=supplier,
            created_by=user,
            total_amount=30,
            remaining_amount=30,
        )
        self.client.force_login(user)

        response = self.client.get(reverse('dashboard'))

        self.assertEqual(response.context['stock_value'], 50)
        self.assertEqual(response.context['total_money'], 100)
        self.assertEqual(response.context['customer_debts'], 40)
        self.assertEqual(response.context['supplier_debts'], 30)
        self.assertEqual(response.context['total_business_value'], 160)
        self.assertContains(response, 'Total Business Value')

    def test_dashboard_debts_are_visible_to_any_role(self):
        User = get_user_model()
        owner = User.objects.create_user(username='owner', password='pass')
        employee = User.objects.create_user(username='employee', password='pass')
        customer = Partner.objects.create(name='Customer', type=Partner.PartnerType.CUSTOMER)
        supplier = Partner.objects.create(name='Supplier', type=Partner.PartnerType.SUPPLIER)
        CustomerDebt.objects.create(
            customer=customer,
            amount=75,
            remaining_amount=75,
            reason='Old balance',
            created_by=owner,
        )
        PurchaseInvoice.objects.create(
            supplier=supplier,
            created_by=owner,
            total_amount=120,
            remaining_amount=120,
        )
        self.client.force_login(employee)

        response = self.client.get(reverse('dashboard'))

        self.assertEqual(response.context['customer_debts'], 75)
        self.assertEqual(response.context['supplier_debts'], 120)
