from django.db import models
from django.contrib.auth import get_user_model

Utilisateur = get_user_model()


class Conversation(models.Model):
    participant1     = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE,
        related_name='conversations_p1'
    )
    participant2     = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE,
        related_name='conversations_p2'
    )
    date_creation    = models.DateTimeField(auto_now_add=True)
    derniere_activite = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ['participant1', 'participant2']
        verbose_name = "Conversation"

    def __str__(self):
        return f"{self.participant1} ↔ {self.participant2}"


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE,
                                     related_name='messages')
    expediteur   = models.ForeignKey(Utilisateur, on_delete=models.CASCADE,
                                     related_name='messages_envoyes')
    contenu      = models.TextField()
    date_envoi   = models.DateTimeField(auto_now_add=True)
    lu           = models.BooleanField(default=False)
    session_ref  = models.IntegerField(null=True, blank=True)

    class Meta:
        verbose_name = "Message"
        ordering = ['date_envoi']

    def __str__(self):
        return f"{self.expediteur} → {self.contenu[:50]}"