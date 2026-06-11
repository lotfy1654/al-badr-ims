from django.urls import path

from . import views

urlpatterns = [
    path('movements/', views.stock_movements, name='stock_movements'),
    path('adjustment/', views.stock_adjustment, name='stock_adjustment'),
]
