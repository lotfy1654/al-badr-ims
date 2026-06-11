from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import MoneyAccount, MoneyMovement


class MoneyAccountAdminTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(username='admin', password='pass')
        self.employee = User.objects.create_user(username='employee', password='pass')
        self.account = MoneyAccount.objects.create(
            name='Lotfy',
            account_type=MoneyAccount.AccountType.PERSON_HOLDER,
            current_balance=100,
        )
        self.cash = MoneyAccount.objects.create(
            name='Cash',
            account_type=MoneyAccount.AccountType.CASH,
            current_balance=50,
        )

    def test_admin_can_edit_money_account(self):
        self.client.force_login(self.admin)

        response = self.client.post(reverse('money_account_edit', args=[self.account.pk]), {
            'name': 'Lotfy Mohamed',
            'account_type': MoneyAccount.AccountType.PERSON_HOLDER,
            'notes': 'Updated',
            'is_active': 'on',
        })

        self.assertRedirects(response, reverse('money_account_list'))
        self.account.refresh_from_db()
        self.assertEqual(self.account.name, 'Lotfy Mohamed')
        self.assertEqual(self.account.current_balance, 100)

    def test_employee_cannot_edit_money_account(self):
        self.client.force_login(self.employee)

        response = self.client.post(reverse('money_account_edit', args=[self.account.pk]), {
            'name': 'Changed',
            'account_type': MoneyAccount.AccountType.CASH,
            'notes': '',
            'is_active': 'on',
        })

        self.assertRedirects(response, reverse('dashboard'))
        self.account.refresh_from_db()
        self.assertEqual(self.account.name, 'Lotfy')

    def test_edit_button_visible_for_admin_only(self):
        self.client.force_login(self.employee)
        employee_response = self.client.get(reverse('money_account_list'))
        self.assertNotContains(employee_response, reverse('money_account_edit', args=[self.account.pk]))

        self.client.force_login(self.admin)
        admin_response = self.client.get(reverse('money_account_list'))
        self.assertContains(admin_response, reverse('money_account_edit', args=[self.account.pk]))

    def test_admin_can_add_money_to_person_account(self):
        self.client.force_login(self.admin)

        response = self.client.post(reverse('person_money_add'), {
            'account': self.account.pk,
            'amount': '250.00',
            'notes': 'Opening cash with person',
        })

        self.assertRedirects(response, reverse('money_account_list'))
        self.account.refresh_from_db()
        self.assertEqual(self.account.current_balance, 350)
        self.assertTrue(MoneyMovement.objects.filter(
            account=self.account,
            movement_type=MoneyMovement.MovementType.DEPOSIT,
            amount=250,
            reference='person-money-add',
        ).exists())

    def test_employee_cannot_add_money_to_person_account(self):
        self.client.force_login(self.employee)

        response = self.client.post(reverse('person_money_add'), {
            'account': self.account.pk,
            'amount': '250.00',
            'notes': '',
        })

        self.assertRedirects(response, reverse('dashboard'))
        self.account.refresh_from_db()
        self.assertEqual(self.account.current_balance, 100)

    def test_person_money_form_shows_person_accounts_only(self):
        self.client.force_login(self.admin)

        response = self.client.get(reverse('person_money_add'))

        account_choices = list(response.context['form'].fields['account'].queryset)
        self.assertIn(self.account, account_choices)
        self.assertNotIn(self.cash, account_choices)
        self.assertContains(response, self.account.name)
