from django.urls import path

from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('stock/', views.stock_report, name='stock_report'),
    path('debts/', views.debt_report, name='debt_report'),
    path('profit/', views.profit_report, name='profit_report'),
    path('lost-damaged/', views.lost_damaged_report, name='lost_damaged_report'),
]
