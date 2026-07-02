from django.urls import path
from . import views

urlpatterns = [
    path('soumettre/',            views.SoumettreRecitationView.as_view(),  name='soumettre'),
    path('<int:pk>/valider/',     views.ValiderRecitationView.as_view(),    name='valider'),
    path('eleve/<int:eleve_id>/', views.ListeRecitationsView.as_view(),     name='liste-recitations'),
    # ✅ آخر التسميعات مع الأخطاء (للمعلم)
    path('eleve/<int:eleve_id>/derniere/', views.DerniereRecitationView.as_view(), name='derniere-recitation'),
]