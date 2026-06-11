from django.urls import path

from . import views

urlpatterns = [
    path('customers/', views.customer_payments, name='customer_payments'),
    path('customers/add/', views.customer_payment_create, name='customer_payment_create'),
    path('customer-debts/', views.customer_debts, name='customer_debts'),
    path('customer-debts/add/', views.customer_debt_create, name='customer_debt_create'),
    path('suppliers/', views.supplier_payments, name='supplier_payments'),
    path('suppliers/add/', views.supplier_payment_create, name='supplier_payment_create'),
    path('suppliers/<int:pk>/edit/', views.supplier_payment_edit, name='supplier_payment_edit'),
    path('suppliers/<int:pk>/delete/', views.supplier_payment_delete, name='supplier_payment_delete'),
]
