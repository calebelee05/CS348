from django.urls import path
from . import views

urlpatterns = [
    path('', views.booking_list, name='booking_list'),
    path('add/', views.booking_form, name='booking_form'),
    path('edit/<int:booking_id>/', views.booking_form, name='booking_edit'),
    path('delete/<int:booking_id>/', views.booking_delete, name='booking_delete'),
    path('report/', views.report, name='report'),
]
