from django.urls import path
from . import views

urlpatterns = [
    path('', views.MahdaraListCreateView.as_view(), name='mahdara-list'),
    path('<int:pk>/', views.MahdaraDetailView.as_view(), name='mahdara-detail'),
    path('<int:pk>/eleves/', views.AjouterEleveView.as_view(), name='ajouter-eleve'),
    path('publique/', views.ListeMahdaraPubliqueView.as_view(), name='mahdara-publique'),
    
]