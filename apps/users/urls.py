from django.urls import path
from . import views

urlpatterns = [
    path('inscrire/',                    views.InscrireView.as_view(),           name='inscrire'),
    path('otp/demander/',               views.DemanderOTPView.as_view(),         name='otp-demander'),
    path('otp/verifier/',               views.VerifierOTPView.as_view(),         name='otp-verifier'),
    path('profil/',                     views.MonProfilView.as_view(),            name='profil'),
    path('utilisateurs/',               views.ListeUtilisateursView.as_view(),    name='utilisateurs'),
    # Validation Gérant — Enseignant ou Élève
    path('utilisateurs/<int:pk>/valider/', views.ValiderUtilisateurView.as_view(), name='valider-utilisateur'),
    # Ancien endpoint pour compatibilité
    path('enseignants/<int:pk>/valider/',  views.ValiderEnseignantView.as_view(),  name='valider-enseignant'),
]