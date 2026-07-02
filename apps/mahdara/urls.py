from django.urls import path
from . import views

urlpatterns = [
    path('', views.MahdaraListCreateView.as_view(), name='mahdara-list'),

    path(
        'publique/',
        views.ListeMahdaraPubliqueView.as_view(),
        name='mahdara-publique'
    ),

    path(
        'mes-mahdaras/',
        views.MahdarasEnseignantView.as_view(),
        name='mes-mahdaras'
    ),

    path(
        '<int:mahdara_id>/eleves/',
        views.ElevesParMahdaraView.as_view(),
        name='eleves-mahdara'
    ),

    path(
        '<int:pk>/',
        views.MahdaraDetailView.as_view(),
        name='mahdara-detail'
    ),

    path(
        '<int:pk>/ajouter-eleve/',
        views.AjouterEleveView.as_view(),
        name='ajouter-eleve'
    ),
]