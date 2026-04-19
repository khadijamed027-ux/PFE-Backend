from django.urls import path
from . import views

urlpatterns = [
    path('paiement/initier/',   views.InitierPaiementView.as_view(),    name='initier-paiement'),
    path('paiement/confirmer/', views.ConfirmerPaiementView.as_view(),  name='confirmer-paiement'),
    path('paiements/',          views.HistoriquePaiementsView.as_view(), name='historique'),
    path('dashboard/',          views.DashboardFinancierView.as_view(), name='dashboard-financier'),
]