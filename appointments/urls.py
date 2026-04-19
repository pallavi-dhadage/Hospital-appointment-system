from django.urls import path
from . import views

urlpatterns = [
    path('', views.home_view, name='home'),
    path('doctors/', views.doctor_list, name='doctor_list'),
    path('book/', views.book_appointment, name='book_appointment'),
    path('history/', views.patient_history, name='patient_history'),
    path('cancel/<int:appointment_id>/', views.cancel_appointment, name='cancel_appointment'),
    path('doctor/<int:doctor_id>/', views.doctor_availability_view, name='doctor_availability'),
    path('register/', views.register_view, name='register'),
    path('login/', views.CustomLoginView.as_view(), name='login'),
    path('logout/', views.logout_view, name='logout'),
]
