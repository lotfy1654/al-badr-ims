from django.urls import path

from . import views

urlpatterns = [
    path('', views.sale_list, name='sale_list'),
    path('add/', views.sale_create, name='sale_create'),
    path('<int:pk>/edit/', views.sale_edit, name='sale_edit'),
    path('<int:pk>/delete/', views.sale_delete, name='sale_delete'),
    path('<int:pk>/pdf/', views.sale_pdf, name='sale_pdf'),
    path('<int:pk>/', views.sale_detail, name='sale_detail'),
]
