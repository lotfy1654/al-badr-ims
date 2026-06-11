from django.urls import path

from . import views

urlpatterns = [
    path('accounts/', views.account_list, name='money_account_list'),
    path('accounts/add/', views.account_create, name='money_account_create'),
    path('accounts/person-money/add/', views.person_money_add, name='person_money_add'),
    path('accounts/<int:pk>/edit/', views.account_edit, name='money_account_edit'),
    path('movements/', views.movements, name='money_movements'),
    path('expenses/', views.expense_list, name='expense_list'),
    path('expenses/add/', views.expense_create, name='expense_create'),
    path('transfer/', views.transfer, name='money_transfer'),
    path('adjustment/', views.adjustment, name='money_adjustment'),
]
