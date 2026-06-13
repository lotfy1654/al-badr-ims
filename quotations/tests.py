from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from inventory.models import Product
from partners.models import Partner

from .models import Quotation


class QuotationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='employee', password='pass')
        self.other_user = User.objects.create_user(username='other', password='pass')
        self.customer = Partner.objects.create(name='Customer', type=Partner.PartnerType.CUSTOMER)
        self.product = Product.objects.create(
            name='Chlorine',
            unit=Product.Unit.KG,
            purchase_price=20,
            sale_price=30,
            current_stock=10,
        )

    def _post_data(self, quantity='2.00', price='30.00', delivery='10.00'):
        return {
            'customer': self.customer.pk,
            'delivery_fee': delivery,
            'notes': '',
            'items-TOTAL_FORMS': '1',
            'items-INITIAL_FORMS': '0',
            'items-MIN_NUM_FORMS': '1',
            'items-MAX_NUM_FORMS': '1000',
            'items-0-product': self.product.pk,
            'items-0-quantity': quantity,
            'items-0-unit_price': price,
        }

    def test_any_user_can_create_edit_and_download_quotation_without_stock_change(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse('quotation_create'), self._post_data())
        quotation = Quotation.objects.get()

        self.assertRedirects(response, reverse('quotation_detail', args=[quotation.pk]))
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 10)
        self.assertEqual(quotation.subtotal, 60)
        self.assertEqual(quotation.total_amount, 70)

        self.client.force_login(self.other_user)
        item = quotation.items.get()
        edit_data = self._post_data(quantity='3.00', price='40.00', delivery='15.00')
        edit_data.update({
            'items-INITIAL_FORMS': '1',
            'items-0-id': item.pk,
        })
        response = self.client.post(reverse('quotation_edit', args=[quotation.pk]), edit_data)

        self.assertRedirects(response, reverse('quotation_detail', args=[quotation.pk]))
        quotation.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 10)
        self.assertEqual(quotation.subtotal, 120)
        self.assertEqual(quotation.total_amount, 135)

        response = self.client.get(reverse('quotation_pdf', args=[quotation.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertIn("filename*=UTF-8''", response['Content-Disposition'])
        self.assertIn('%D8%B9%D8%B1%D8%B6', response['Content-Disposition'])
        self.assertTrue(response.content.startswith(b'%PDF'))
