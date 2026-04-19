from django.urls import path
from . import views
from . import test_coran_views

urlpatterns = [
    path('sessions/', views.SessionListCreateView.as_view(), name='sessions'),
    path('eleve/<int:eleve_id>/progression/', views.ProgressionEleveView.as_view(), name='progression'),
    path('classement/', views.ClassementMahdaraView.as_view(), name='classement'),
    path('test-coran/questions/', test_coran_views.ObtenirQuestionsTestView.as_view(), name='test-questions'),
    path('test-coran/evaluer/', test_coran_views.EvaluerTestCoranView.as_view(), name='test-evaluer'),
]