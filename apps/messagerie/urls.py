from django.urls import path
from . import views

urlpatterns = [
    path('conversations/', views.ConversationListView.as_view(), name='conversations'),
    path('messages/', views.EnvoyerMessageView.as_view(), name='envoyer-message'),
    path('messages/<int:conv_id>/', views.MessagesConversationView.as_view(), name='messages-conversation'),
]