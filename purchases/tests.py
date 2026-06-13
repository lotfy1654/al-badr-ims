from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from inventory.models import Product
from money.models import MoneyAccount
from partners.models import Partner
from purchases.models import PurchaseInvoice


class PurchaseInvoiceAdminTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(username='admin', password='pass')
        self.employee = User.objects.create_user(username='employee', password='pass')
        self.supplier = Partner.objects.create(name='Supplier', type=Partner.PartnerType.SUPPLIER)
        self.product = Product.objects.create(
            name='Acid',
            unit=Product.Unit.LITER,
            purchase_price=10,
            sale_price=15,
            current_stock=0,
        )
        self.cash = MoneyAccount.objects.create(
            name='Cash',
            account_type=MoneyAccount.AccountType.CASH,
            current_balance=100,
        )

    def _create_purchase(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse('purchase_create'), {
            'supplier': self.supplier.pk,
            'delivery_fee': '5.00',
            'notes': '',
            'initial_paid_amount': '20.00',
            'money_account': self.cash.pk,
            'items-TOTAL_FORMS': '1',
            'items-INITIAL_FORMS': '0',
            'items-MIN_NUM_FORMS': '1',
            'items-MAX_NUM_FORMS': '1000',
            'items-0-product': self.product.pk,
            'items-0-quantity': '3.00',
            'items-0-unit_price': '10.00',
        })
        self.assertEqual(response.status_code, 302)
        return PurchaseInvoice.objects.get()

    def test_admin_can_delete_purchase_invoice_and_reverse_money_and_stock(self):
        invoice = self._create_purchase()
        self.product.refresh_from_db()
        self.cash.refresh_from_db()
        self.assertEqual(self.product.current_stock, 3)
        self.assertEqual(self.cash.current_balance, 80)

        response = self.client.post(reverse('purchase_delete', args=[invoice.pk]))

        self.assertRedirects(response, reverse('purchase_list'))
        invoice.refresh_from_db()
        self.product.refresh_from_db()
        self.cash.refresh_from_db()
        self.assertTrue(invoice.is_deleted)
        self.assertEqual(self.product.current_stock, 0)
        self.assertEqual(self.cash.current_balance, 100)

    def test_purchase_invoice_pdf_download(self):
        invoice = self._create_purchase()

        response = self.client.get(reverse('purchase_pdf', args=[invoice.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertIn("filename*=UTF-8''", response['Content-Disposition'])
        self.assertIn('%D9%81%D8%A7%D8%AA%D9%88%D8%B1%D8%A9', response['Content-Disposition'])
        self.assertTrue(response.content.startswith(b'%PDF'))

    def test_employee_cannot_edit_or_delete_purchase_invoice(self):
        invoice = self._create_purchase()
        self.client.force_login(self.employee)

        edit_response = self.client.get(reverse('purchase_edit', args=[invoice.pk]))
        delete_response = self.client.post(reverse('purchase_delete', args=[invoice.pk]))

        self.assertRedirects(edit_response, reverse('dashboard'))
        self.assertRedirects(delete_response, reverse('dashboard'))

    def test_purchase_list_can_search_by_supplier_and_filter_status(self):
        other_supplier = Partner.objects.create(name='Other Supplier', type=Partner.PartnerType.SUPPLIER)
        paid_invoice = PurchaseInvoice.objects.create(
            supplier=self.supplier,
            created_by=self.admin,
            total_amount=100,
            paid_amount=100,
            remaining_amount=0,
            payment_status=PurchaseInvoice.PaymentStatus.PAID,
        )
        PurchaseInvoice.objects.create(
            supplier=other_supplier,
            created_by=self.admin,
            total_amount=100,
            paid_amount=0,
            remaining_amount=100,
            payment_status=PurchaseInvoice.PaymentStatus.UNPAID,
        )
        self.client.force_login(self.employee)

        response = self.client.get(reverse('purchase_list'), {'q': 'Supplier', 'status': 'paid'})

        invoices = list(response.context['invoices'])
        self.assertEqual(invoices, [paid_invoice])
        self.assertContains(response, 'Payment Status')
        self.assertContains(response, 'Date')
        self.assertContains(response, 'bg-emerald-50/70')
