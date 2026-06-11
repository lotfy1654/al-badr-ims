from django.urls import path

from . import views

urlpatterns = [
    path('', views.partner_list, name='partner_list'),
    path('add/', views.partner_create, name='partner_create'),
    path('<int:pk>/edit/', views.partner_edit, name='partner_edit'),
    path('<int:pk>/delete/', views.partner_delete, name='partner_delete'),
]
