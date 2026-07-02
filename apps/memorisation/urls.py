from django.urls import path
from . import views
from . import test_coran_views
from . import tasbih_views

urlpatterns = [
    path('sessions/',          views.SessionListCreateView.as_view(),   name='sessions'),
    path('eleve/<int:eleve_id>/progression/', views.ProgressionEleveView.as_view(), name='progression'),
    path('eleve/<int:eleve_id>/khattmat/',    views.KhattmaView.as_view(),          name='khattmat'),
    path('classement/',        views.ClassementMahdaraView.as_view(),   name='classement'),
    path('parent/enfants/',    views.ProgressionParentView.as_view(),   name='parent-enfants'),
    # Test Coran
    path('test-coran/questions/', test_coran_views.ObtenirQuestionsTestView.as_view(), name='test-questions'),
    path('test-coran/evaluer/',   test_coran_views.EvaluerTestCoranView.as_view(),     name='test-evaluer'),
    # المسبحة
    path('tasbih/',            tasbih_views.TasbihView.as_view(),       name='tasbih'),
    path('tasbih/reset/',      tasbih_views.TasbihResetView.as_view(),  name='tasbih-reset'),
    # الحضور
    path('presence/',          views.PresenceView.as_view(),            name='presence'),
    path('presence/notifier/', views.NotifierPresenceView.as_view(),    name='presence-notifier'),  # ✅ جديد
    # الملاحظات
    path('remarque/',          views.RemarqueView.as_view(),            name='remarque'),
    path('revisions/', views.RevisionsAujourdhuiView.as_view(), name='revisions'),
]