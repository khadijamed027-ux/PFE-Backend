from django.urls import path
from . import views

urlpatterns = [
    path('paiement/soumettre/',
         views.SoumettreCapturePaiementView.as_view(),
         name='soumettre'),

    path('paiement/<int:pk>/valider/',
         views.ValiderPaiementGerantView.as_view(),
         name='valider'),

    path('paiements/en-attente/',
         views.ListePaiementsEnAttenteView.as_view(),
         name='en-attente'),

    path('paiements/',
         views.HistoriquePaiementsView.as_view(),
         name='historique'),

    path('dashboard/',
         views.DashboardFinancierView.as_view(),
         name='dashboard'),

    path('paiement-inscription/',
         views.CreerPaiementInscriptionView.as_view(),
         name='paiement-inscription'),
]