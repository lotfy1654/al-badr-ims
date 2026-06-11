from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from inventory.models import Product
from money.models import MoneyAccount
from partners.models import Partner
from sales.models import SaleInvoice


class SaleInvoiceAdminTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(username='admin', password='pass')
        self.employee = User.objects.create_user(username='employee', password='pass')
        self.customer = Partner.objects.create(name='Customer', type=Partner.PartnerType.CUSTOMER)
        self.product = Product.objects.create(
            name='Chlorine',
            unit=Product.Unit.KG,
            purchase_price=20,
            sale_price=30,
            current_stock=10,
        )
        self.cash = MoneyAccount.objects.create(
            name='Cash',
            account_type=MoneyAccount.AccountType.CASH,
            current_balance=0,
        )

    def _create_sale(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse('sale_create'), {
            'customer': self.customer.pk,
            'delivery_fee': '10.00',
            'delivery_cost': '5.00',
            'notes': '',
            'initial_paid_amount': '50.00',
            'money_account': self.cash.pk,
            'items-TOTAL_FORMS': '1',
            'items-INITIAL_FORMS': '0',
            'items-MIN_NUM_FORMS': '1',
            'items-MAX_NUM_FORMS': '1000',
            'items-0-product': self.product.pk,
            'items-0-quantity': '2.00',
            'items-0-unit_price': '30.00',
        })
        self.assertEqual(response.status_code, 302)
        return SaleInvoice.objects.get()

    def test_admin_can_delete_sale_invoice_and_reverse_money_and_stock(self):
        invoice = self._create_sale()
        self.product.refresh_from_db()
        self.cash.refresh_from_db()
        self.assertEqual(self.product.current_stock, 8)
        self.assertEqual(self.cash.current_balance, 45)
        self.assertEqual(invoice.delivery_fee, 10)
        self.assertEqual(invoice.delivery_cost, 5)
        self.assertEqual(invoice.total_amount, 70)

        response = self.client.post(reverse('sale_delete', args=[invoice.pk]))

        self.assertRedirects(response, reverse('sale_list'))
        invoice.refresh_from_db()
        self.product.refresh_from_db()
        self.cash.refresh_from_db()
        self.assertTrue(invoice.is_deleted)
        self.assertEqual(self.product.current_stock, 10)
        self.assertEqual(self.cash.current_balance, 0)

    def test_sale_invoice_pdf_download(self):
        invoice = self._create_sale()

        response = self.client.get(reverse('sale_pdf', args=[invoice.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertIn('sale-invoice', response['Content-Disposition'])
        self.assertTrue(response.content.startswith(b'%PDF'))

    def test_editing_sale_reuses_fresh_money_account_balance(self):
        invoice = self._create_sale()
        item = invoice.items.get()

        response = self.client.post(reverse('sale_edit', args=[invoice.pk]), {
            'customer': self.customer.pk,
            'delivery_fee': '10.00',
            'delivery_cost': '4.00',
            'notes': '',
            'initial_paid_amount': '50.00',
            'money_account': self.cash.pk,
            'items-TOTAL_FORMS': '1',
            'items-INITIAL_FORMS': '1',
            'items-MIN_NUM_FORMS': '1',
            'items-MAX_NUM_FORMS': '1000',
            'items-0-id': item.pk,
            'items-0-product': self.product.pk,
            'items-0-quantity': '2.00',
            'items-0-unit_price': '30.00',
        })
        self.assertRedirects(response, reverse('sale_detail', args=[invoice.pk]))
        self.cash.refresh_from_db()
        self.assertEqual(self.cash.current_balance, 46)

        item = invoice.items.get()
        response = self.client.post(reverse('sale_edit', args=[invoice.pk]), {
            'customer': self.customer.pk,
            'delivery_fee': '10.00',
            'delivery_cost': '3.00',
            'notes': '',
            'initial_paid_amount': '50.00',
            'money_account': self.cash.pk,
            'items-TOTAL_FORMS': '1',
            'items-INITIAL_FORMS': '1',
            'items-MIN_NUM_FORMS': '1',
            'items-MAX_NUM_FORMS': '1000',
            'items-0-id': item.pk,
            'items-0-product': self.product.pk,
            'items-0-quantity': '2.00',
            'items-0-unit_price': '30.00',
        })

        self.assertRedirects(response, reverse('sale_detail', args=[invoice.pk]))
        self.cash.refresh_from_db()
        self.assertEqual(self.cash.current_balance, 47)

    def test_employee_cannot_edit_or_delete_sale_invoice(self):
        invoice = self._create_sale()
        self.client.force_login(self.employee)

        edit_response = self.client.get(reverse('sale_edit', args=[invoice.pk]))
        delete_response = self.client.post(reverse('sale_delete', args=[invoice.pk]))

        self.assertRedirects(edit_response, reverse('dashboard'))
        self.assertRedirects(delete_response, reverse('dashboard'))
