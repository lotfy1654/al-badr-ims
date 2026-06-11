from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext_lazy as _

from accounts.permissions import admin_required

from .forms import ExpenseForm, MoneyAccountForm, MoneyAdjustmentForm, MoneyTransferForm, PersonMoneyAddForm
from .models import Expense, MoneyAccount, MoneyMovement


@login_required
def account_list(request):
    accounts = MoneyAccount.objects.all()
    return render(request, 'money/account_list.html', {'accounts': accounts})


@admin_required
def account_create(request):
    form = MoneyAccountForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, _('Money account saved.'))
        return redirect('money_account_list')
    return render(request, 'form.html', {'form': form, 'title': _('Add Money Account')})


@admin_required
def account_edit(request, pk):
    account = get_object_or_404(MoneyAccount, pk=pk)
    form = MoneyAccountForm(request.POST or None, instance=account)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, _('Money account saved.'))
        return redirect('money_account_list')
    return render(request, 'form.html', {'form': form, 'title': _('Edit Money Account')})


@admin_required
def person_money_add(request):
    form = PersonMoneyAddForm(request.POST or None)
    people_accounts = MoneyAccount.objects.filter(account_type=MoneyAccount.AccountType.PERSON_HOLDER).order_by('name')
    if request.method == 'POST' and form.is_valid():
        account = form.cleaned_data['account']
        amount = form.cleaned_data['amount']
        notes = form.cleaned_data['notes']
        with transaction.atomic():
            account.apply_money_change(
                MoneyMovement.MovementType.DEPOSIT,
                amount,
                request.user,
                reference='person-money-add',
                notes=notes,
            )
        messages.success(request, _('Money added to person account.'))
        return redirect('money_account_list')
    return render(request, 'money/person_money_add.html', {
        'form': form,
        'people_accounts': people_accounts,
        'title': _('Add Person Money'),
    })


@login_required
def movements(request):
    items = MoneyMovement.objects.select_related('account', 'created_by')[:200]
    return render(request, 'money/movements.html', {'movements': items})


@login_required
def expense_list(request):
    expenses = Expense.objects.select_related('money_account', 'spent_by')[:200]
    return render(request, 'money/expense_list.html', {'expenses': expenses})


@login_required
def expense_create(request):
    form = ExpenseForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                expense = form.save(commit=False)
                expense.spent_by = request.user
                expense.save()
                movement = expense.money_account.apply_money_change(
                    MoneyMovement.MovementType.EXPENSE,
                    -expense.amount,
                    request.user,
                    reference=f'expense-{expense.pk}',
                    notes=f'{expense.recipient_name}: {expense.reason}',
                )
                expense.money_movement = movement
                expense.save(update_fields=['money_movement'])
            messages.success(request, _('Expense recorded.'))
            return redirect('expense_list')
        except ValidationError as exc:
            form.add_error(None, exc)
    return render(request, 'form.html', {'form': form, 'title': _('Add Expense')})


@login_required
def transfer(request):
    form = MoneyTransferForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        from_account = form.cleaned_data['from_account']
        to_account = form.cleaned_data['to_account']
        amount = form.cleaned_data['amount']
        notes = form.cleaned_data['notes']
        try:
            with transaction.atomic():
                from_account.apply_money_change(MoneyMovement.MovementType.TRANSFER_OUT, -amount, request.user, reference=f'transfer-to-{to_account.pk}', notes=notes)
                to_account.apply_money_change(MoneyMovement.MovementType.TRANSFER_IN, amount, request.user, reference=f'transfer-from-{from_account.pk}', notes=notes)
            messages.success(request, _('Transfer recorded.'))
            return redirect('money_movements')
        except ValidationError as exc:
            form.add_error(None, exc)
    return render(request, 'form.html', {'form': form, 'title': _('Money Transfer')})


@admin_required
def adjustment(request):
    form = MoneyAdjustmentForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                form.cleaned_data['account'].apply_money_change(
                    MoneyMovement.MovementType.ADJUSTMENT,
                    form.cleaned_data['amount'],
                    request.user,
                    reference='manual-adjustment',
                    notes=form.cleaned_data['notes'],
                )
            messages.success(request, _('Money adjustment recorded.'))
            return redirect('money_movements')
        except ValidationError as exc:
            form.add_error(None, exc)
    return render(request, 'form.html', {'form': form, 'title': _('Money Adjustment')})

# Create your views here.
