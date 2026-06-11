from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from inventory.models import Product
from money.models import MoneyAccount
from partners.models import Partner
from purchases.models import PurchaseInvoice, PurchaseItem
from sales.models import SaleInvoice, SaleItem
from payments.models import CustomerDebt, CustomerPayment, CustomerPaymentAllocation, SupplierPayment


class SupplierPaymentAdminTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(username='admin', password='pass')
        self.employee = User.objects.create_user(username='employee', password='pass')
        self.supplier = Partner.objects.create(name='Supplier', type=Partner.PartnerType.SUPPLIER)
        self.customer = Partner.objects.create(name='Customer', type=Partner.PartnerType.CUSTOMER)
        self.product = Product.objects.create(
            name='Acid',
            unit=Product.Unit.LITER,
            purchase_price=10,
            sale_price=15,
            current_stock=0,
        )
        self.invoice = PurchaseInvoice.objects.create(
            supplier=self.supplier,
            created_by=self.admin,
        )
        PurchaseItem.objects.create(
            invoice=self.invoice,
            product=self.product,
            quantity=10,
            unit_price=10,
        )
        self.invoice.recalculate_totals()
        self.cash = MoneyAccount.objects.create(
            name='Cash',
            account_type=MoneyAccount.AccountType.CASH,
            current_balance=100,
        )

    def _create_supplier_payment(self, amount='20.00'):
        self.client.force_login(self.admin)
        response = self.client.post(reverse('supplier_payment_create'), {
            'supplier': self.supplier.pk,
            'purchase_invoice': self.invoice.pk,
            'money_account': self.cash.pk,
            'amount': amount,
            'notes': '',
        })
        self.assertRedirects(response, reverse('supplier_payments'))
        return SupplierPayment.objects.get()

    def test_supplier_payments_page_has_add_button_and_admin_actions(self):
        payment = self._create_supplier_payment()

        response = self.client.get(reverse('supplier_payments'))

        self.assertContains(response, reverse('supplier_payment_create'))
        self.assertContains(response, reverse('supplier_payment_edit', args=[payment.pk]))
        self.assertContains(response, reverse('supplier_payment_delete', args=[payment.pk]))

    def test_supplier_payment_form_shows_suppliers_only(self):
        self.client.force_login(self.employee)

        response = self.client.get(reverse('supplier_payment_create'))

        supplier_choices = list(response.context['form'].fields['supplier'].queryset)
        self.assertIn(self.supplier, supplier_choices)
        self.assertNotIn(self.customer, supplier_choices)

    def test_admin_can_edit_supplier_payment_and_rebalance_invoice_and_money(self):
        payment = self._create_supplier_payment()

        response = self.client.post(reverse('supplier_payment_edit', args=[payment.pk]), {
            'supplier': self.supplier.pk,
            'purchase_invoice': self.invoice.pk,
            'money_account': self.cash.pk,
            'amount': '30.00',
            'notes': 'Updated',
        })

        self.assertRedirects(response, reverse('supplier_payments'))
        payment.refresh_from_db()
        self.invoice.refresh_from_db()
        self.cash.refresh_from_db()
        self.assertEqual(payment.amount, 30)
        self.assertEqual(self.invoice.paid_amount, 30)
        self.assertEqual(self.invoice.remaining_amount, 70)
        self.assertEqual(self.cash.current_balance, 70)

    def test_admin_can_delete_supplier_payment_and_reverse_effects(self):
        payment = self._create_supplier_payment()

        response = self.client.post(reverse('supplier_payment_delete', args=[payment.pk]))

        self.assertRedirects(response, reverse('supplier_payments'))
        self.invoice.refresh_from_db()
        self.cash.refresh_from_db()
        self.assertFalse(SupplierPayment.objects.filter(pk=payment.pk).exists())
        self.assertEqual(self.invoice.paid_amount, 0)
        self.assertEqual(self.invoice.remaining_amount, 100)
        self.assertEqual(self.cash.current_balance, 100)

    def test_employee_cannot_edit_or_delete_supplier_payment(self):
        payment = self._create_supplier_payment()
        self.client.force_login(self.employee)

        edit_response = self.client.get(reverse('supplier_payment_edit', args=[payment.pk]))
        delete_response = self.client.post(reverse('supplier_payment_delete', args=[payment.pk]))

        self.assertRedirects(edit_response, reverse('dashboard'))
        self.assertRedirects(delete_response, reverse('dashboard'))

    def test_customer_manual_debt_can_be_created_and_paid(self):
        self.client.force_login(self.employee)

        create_response = self.client.post(reverse('customer_debt_create'), {
            'customer': self.customer.pk,
            'amount': '250.00',
            'reason': 'Old balance',
            'notes': '',
        })

        self.assertRedirects(create_response, reverse('customer_debts'))
        debt = CustomerDebt.objects.get()
        self.assertEqual(debt.remaining_amount, 250)

        payment_response = self.client.post(reverse('customer_payment_create'), {
            'customer': self.customer.pk,
            'sale_invoice': '',
            'customer_debt': '',
            'money_account': self.cash.pk,
            'amount': '100.00',
            'notes': '',
        })

        self.assertRedirects(payment_response, reverse('customer_payments'))
        debt.refresh_from_db()
        self.cash.refresh_from_db()
        self.assertEqual(debt.paid_amount, 100)
        self.assertEqual(debt.remaining_amount, 150)
        self.assertEqual(self.cash.current_balance, 200)
        payment = CustomerPayment.objects.get(customer_debt__isnull=True, sale_invoice__isnull=True)
        self.assertTrue(CustomerPaymentAllocation.objects.filter(payment=payment, customer_debt=debt, amount=100).exists())

    def test_customer_payment_can_cover_manual_debt_and_invoice_together(self):
        debt = CustomerDebt.objects.create(
            customer=self.customer,
            amount=150,
            remaining_amount=150,
            reason='Old balance',
            created_by=self.admin,
        )
        sale_invoice = SaleInvoice.objects.create(
            customer=self.customer,
            created_by=self.admin,
        )
        SaleItem.objects.create(
            invoice=sale_invoice,
            product=self.product,
            quantity=30,
            unit_price=10,
        )
        sale_invoice.recalculate_totals()
        self.client.force_login(self.employee)

        response = self.client.post(reverse('customer_payment_create'), {
            'customer': self.customer.pk,
            'sale_invoice': '',
            'customer_debt': '',
            'money_account': self.cash.pk,
            'amount': '250.00',
            'notes': '',
        })

        self.assertRedirects(response, reverse('customer_payments'))
        debt.refresh_from_db()
        sale_invoice.refresh_from_db()
        self.cash.refresh_from_db()
        self.assertEqual(debt.remaining_amount, 0)
        self.assertEqual(sale_invoice.paid_amount, 100)
        self.assertEqual(sale_invoice.remaining_amount, 200)
        self.assertEqual(self.cash.current_balance, 350)
        payment = CustomerPayment.objects.get(amount=250)
        self.assertTrue(CustomerPaymentAllocation.objects.filter(payment=payment, customer_debt=debt, amount=150).exists())
        self.assertTrue(CustomerPaymentAllocation.objects.filter(payment=payment, sale_invoice=sale_invoice, amount=100).exists())

    def test_customer_payment_accepts_selected_debt_and_invoice_together(self):
        debt = CustomerDebt.objects.create(
            customer=self.customer,
            amount=150,
            remaining_amount=150,
            reason='Old balance',
            created_by=self.admin,
        )
        sale_invoice = SaleInvoice.objects.create(
            customer=self.customer,
            created_by=self.admin,
        )
        SaleItem.objects.create(
            invoice=sale_invoice,
            product=self.product,
            quantity=30,
            unit_price=10,
        )
        sale_invoice.recalculate_totals()
        self.client.force_login(self.employee)

        response = self.client.post(reverse('customer_payment_create'), {
            'customer': self.customer.pk,
            'sale_invoice': sale_invoice.pk,
            'customer_debt': debt.pk,
            'money_account': self.cash.pk,
            'amount': '250.00',
            'notes': '',
        })

        self.assertRedirects(response, reverse('customer_payments'))
        debt.refresh_from_db()
        sale_invoice.refresh_from_db()
        self.assertEqual(debt.remaining_amount, 0)
        self.assertEqual(sale_invoice.remaining_amount, 200)
        payment = CustomerPayment.objects.get(amount=250)
        self.assertEqual(payment.sale_invoice, sale_invoice)
        self.assertEqual(payment.customer_debt, debt)
        self.assertTrue(CustomerPaymentAllocation.objects.filter(payment=payment, customer_debt=debt, amount=150).exists())
        self.assertTrue(CustomerPaymentAllocation.objects.filter(payment=payment, sale_invoice=sale_invoice, amount=100).exists())

    def test_customer_debts_page_shows_invoice_and_manual_totals(self):
        CustomerDebt.objects.create(
            customer=self.customer,
            amount=150,
            remaining_amount=150,
            reason='Old balance',
            created_by=self.admin,
        )
        SaleInvoice.objects.create(
            customer=self.customer,
            created_by=self.admin,
            subtotal=300,
            total_amount=300,
            remaining_amount=300,
        )
        self.client.force_login(self.employee)

        response = self.client.get(reverse('customer_debts'))

        self.assertContains(response, '150')
        self.assertContains(response, '300')
        self.assertContains(response, '450')

    def test_customer_payments_hide_deleted_sale_invoice_payments(self):
        active_invoice = SaleInvoice.objects.create(
            customer=self.customer,
            created_by=self.admin,
            total_amount=100,
            paid_amount=100,
        )
        deleted_invoice = SaleInvoice.objects.create(
            customer=self.customer,
            created_by=self.admin,
            total_amount=100,
            paid_amount=100,
            is_deleted=True,
        )
        CustomerPayment.objects.create(
            customer=self.customer,
            sale_invoice=active_invoice,
            money_account=self.cash,
            amount=100,
            created_by=self.admin,
        )
        deleted_payment = CustomerPayment.objects.create(
            customer=self.customer,
            sale_invoice=deleted_invoice,
            money_account=self.cash,
            amount=100,
            created_by=self.admin,
        )
        self.client.force_login(self.employee)

        response = self.client.get(reverse('customer_payments'))

        payment_ids = [payment.pk for payment in response.context['payments']]
        self.assertIn(CustomerPayment.objects.get(sale_invoice=active_invoice).pk, payment_ids)
        self.assertNotIn(deleted_payment.pk, payment_ids)
