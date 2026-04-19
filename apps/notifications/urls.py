from django.urls import path
from . import views

urlpatterns = [
    path('', views.NotificationListView.as_view(), name='notifications'),
    path('<int:pk>/lue/', views.MarquerLueView.as_view(), name='marquer-lue'),
    path('toutes-lues/', views.MarquerToutesLuesView.as_view(), name='toutes-lues'),
]