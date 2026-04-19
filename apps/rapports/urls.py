from django.urls import path
from . import views

urlpatterns = [
    path('progression/<int:eleve_id>/', views.RapportProgressionView.as_view(), name='rapport-progression'),
    path('dashboard-gerant/', views.DashboardGerantView.as_view(), name='dashboard-gerant'),
]