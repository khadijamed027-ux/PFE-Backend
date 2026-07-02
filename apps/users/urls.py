from django.urls import path
from . import views

urlpatterns = [
    path('inscrire/',                      views.InscrireView.as_view(),          name='inscrire'),
    path('otp/demander/',                  views.DemanderOTPView.as_view(),       name='otp-demander'),
    path('otp/verifier/',                  views.VerifierOTPView.as_view(),       name='otp-verifier'),
    path('profil/',                        views.MonProfilView.as_view(),         name='profil'),
    path('utilisateurs/',                  views.ListeUtilisateursView.as_view(), name='utilisateurs'),
    path('utilisateurs/<int:pk>/valider/', views.ValiderUtilisateurView.as_view(),name='valider-utilisateur'),
    path('enseignants/<int:pk>/valider/',  views.ValiderEnseignantView.as_view(), name='valider-enseignant'),
    path('lier-enfant/',                   views.LierEnfantView.as_view(),        name='lier-enfant'),
    path('mes-enfants/',                   views.MesEnfantsView.as_view(),        name='mes-enfants'),
    path('enfant/<int:pk>/',               views.DetailEnfantView.as_view(),      name='detail-enfant'),
    path('inscrire-enseignant/',           views.InscrireEnseignantView.as_view(), name='inscrire-enseignant'),
    # ✅ المدير يضيف المعلم مباشرة
    path('ajouter-enseignant/',            views.AjouterEnseignantView.as_view(), name='ajouter-enseignant'),
    path('enseignants/<int:pk>/supprimer/', views.SupprimerEnseignantView.as_view(), name='supprimer-enseignant'),
    path('eleves/<int:pk>/supprimer/',     views.SupprimerEleveView.as_view(),    name='supprimer-eleve'),
]