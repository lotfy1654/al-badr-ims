from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from accounts.models import UserProfile
from money.models import Expense, MoneyAccount, MoneyMovement
from partners.models import Partner
from purchases.models import PurchaseInvoice

from .models import Product, StockMovement


class BusinessWorkflowTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user('admin_user', password='pass')
        self.admin.profile.role = UserProfile.Role.ADMIN
        self.admin.profile.save()
        self.employee = User.objects.create_user('employee_user', password='pass')
        self.cash = MoneyAccount.objects.create(name='Main Cash', account_type=MoneyAccount.AccountType.CASH)
        self.cash.apply_money_change('deposit', 1000, self.admin, reference='test-opening')
        self.supplier = Partner.objects.create(name='Supplier A', type=Partner.PartnerType.SUPPLIER)
        self.customer = Partner.objects.create(name='Customer A', type=Partner.PartnerType.CUSTOMER)
        self.product = Product.objects.create(name='Chlorine', unit='KG', purchase_price=70, sale_price=90, minimum_stock=5)

    def test_employee_cannot_create_product(self):
        self.client.login(username='employee_user', password='pass')
        response = self.client.post(reverse('product_create'), {
            'name': 'Acid',
            'unit': 'L',
            'purchase_price': '10',
            'sale_price': '15',
            'minimum_stock': '2',
            'is_active': 'on',
        })
        self.assertRedirects(response, reverse('dashboard'))
        self.assertFalse(Product.objects.filter(name='Acid').exists())

    def test_admin_can_edit_product_stock(self):
        self.product.apply_stock_change(StockMovement.MovementType.PURCHASE, 10, self.admin, reference='test-stock')
        self.client.login(username='admin_user', password='pass')

        response = self.client.post(reverse('product_edit', args=[self.product.pk]), {
            'name': self.product.name,
            'unit': self.product.unit,
            'purchase_price': '70',
            'sale_price': '90',
            'minimum_stock': '5',
            'stock_quantity': '14',
            'is_active': 'on',
        })

        self.assertRedirects(response, reverse('product_list'))
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 14)
        self.assertTrue(StockMovement.objects.filter(
            product=self.product,
            movement_type=StockMovement.MovementType.ADJUSTMENT,
            quantity=4,
            reference='product-edit',
        ).exists())

    def test_employee_cannot_edit_product_stock(self):
        self.client.login(username='employee_user', password='pass')

        response = self.client.post(reverse('product_edit', args=[self.product.pk]), {
            'name': self.product.name,
            'unit': self.product.unit,
            'purchase_price': '70',
            'sale_price': '90',
            'minimum_stock': '5',
            'stock_quantity': '14',
            'is_active': 'on',
        })

        self.assertRedirects(response, reverse('dashboard'))
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 0)

    def test_purchase_invoice_updates_stock_and_money(self):
        self.client.login(username='employee_user', password='pass')
        response = self.client.post(reverse('purchase_create'), {
            'supplier': self.supplier.pk,
            'delivery_fee': '10',
            'notes': '',
            'initial_paid_amount': '100',
            'money_account': self.cash.pk,
            'items-TOTAL_FORMS': '3',
            'items-INITIAL_FORMS': '0',
            'items-MIN_NUM_FORMS': '1',
            'items-MAX_NUM_FORMS': '1000',
            'items-0-product': self.product.pk,
            'items-0-quantity': '10',
            'items-0-unit_price': '70',
        })
        invoice = PurchaseInvoice.objects.get()
        self.assertRedirects(response, reverse('purchase_detail', args=[invoice.pk]))
        self.product.refresh_from_db()
        self.cash.refresh_from_db()
        self.assertEqual(self.product.current_stock, 10)
        self.assertEqual(self.cash.current_balance, 900)
        self.assertEqual(invoice.remaining_amount, 610)

    def test_sale_cannot_exceed_available_stock(self):
        self.product.apply_stock_change(StockMovement.MovementType.PURCHASE, 2, self.admin, reference='test-stock')
        self.client.login(username='employee_user', password='pass')
        response = self.client.post(reverse('sale_create'), {
            'customer': self.customer.pk,
            'delivery_fee': '0',
            'delivery_cost': '0',
            'notes': '',
            'initial_paid_amount': '0',
            'money_account': '',
            'items-TOTAL_FORMS': '1',
            'items-INITIAL_FORMS': '0',
            'items-MIN_NUM_FORMS': '1',
            'items-MAX_NUM_FORMS': '1000',
            'items-0-product': self.product.pk,
            'items-0-quantity': '5',
            'items-0-unit_price': '90',
        })
        self.assertEqual(response.status_code, 200)
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 2)

    def test_sale_uses_one_money_account_for_payment_and_delivery_cost(self):
        self.product.apply_stock_change(StockMovement.MovementType.PURCHASE, 5, self.admin, reference='test-stock')
        self.client.login(username='employee_user', password='pass')
        response = self.client.post(reverse('sale_create'), {
            'customer': self.customer.pk,
            'delivery_fee': '20',
            'delivery_cost': '20',
            'notes': '',
            'initial_paid_amount': '100',
            'money_account': self.cash.pk,
            'items-TOTAL_FORMS': '1',
            'items-INITIAL_FORMS': '0',
            'items-MIN_NUM_FORMS': '1',
            'items-MAX_NUM_FORMS': '1000',
            'items-0-product': self.product.pk,
            'items-0-quantity': '1',
            'items-0-unit_price': '90',
        })
        self.assertEqual(response.status_code, 302)
        self.cash.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(self.cash.current_balance, 1080)
        self.assertEqual(self.product.current_stock, 4)

    def test_expense_records_outgoing_money(self):
        self.client.login(username='employee_user', password='pass')
        response = self.client.post(reverse('expense_create'), {
            'money_account': self.cash.pk,
            'recipient_name': 'Ali',
            'amount': '75',
            'reason': 'Food expense',
            'notes': '',
        })
        self.assertRedirects(response, reverse('expense_list'))
        self.cash.refresh_from_db()
        expense = Expense.objects.get()
        self.assertEqual(self.cash.current_balance, 925)
        self.assertEqual(expense.spent_by, self.employee)
        self.assertEqual(expense.money_movement.movement_type, MoneyMovement.MovementType.EXPENSE)

    def test_arabic_language_switch_sets_rtl_interface(self):
        self.client.post('/i18n/setlang/', {'language': 'ar', 'next': reverse('login')})
        response = self.client.get(reverse('login'))
        html = response.content.decode('utf-8')
        self.assertContains(response, 'lang="ar" dir="rtl"')
        self.assertIn('تسجيل الدخول', html)

# Create your tests here.
