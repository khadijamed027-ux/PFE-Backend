from django.urls import path
from . import views

urlpatterns = [
    path('conversations/',              views.ConversationListView.as_view(),           name='conversations'),
    path('messages/',                   views.EnvoyerMessageView.as_view(),             name='envoyer-message'),
    path('messages/<int:conv_id>/',     views.MessagesConversationView.as_view(),       name='messages-conversation'),
    path('messages/wali/',              views.EnvoyerMessageWaliView.as_view(),         name='message-wali'),
    path('enseignant/',                 views.ConversationAvecEnseignantView.as_view(), name='conversation-enseignant'),
]