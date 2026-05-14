"""
apps/recitation/models.py
"""
from django.db import models
from django.contrib.auth import get_user_model
from django.conf import settings
Utilisateur = get_user_model()


class StatutRecitation(models.TextChoices):
    EN_ATTENTE = 'EN_ATTENTE', 'En attente'
    VALIDEE    = 'VALIDEE',    'Validée'
    REJETEE    = 'REJETEE',    'Rejetée'
    REVISION   = 'REVISION',   'À réviser'


class Recitation(models.Model):
    eleve      = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE,
        related_name='recitations'
    )
    session    = models.ForeignKey(
        'memorisation.Session',
        on_delete=models.CASCADE,
        related_name='recitations',
        null=True, blank=True
    )
    valide_par = models.ForeignKey(
        Utilisateur, on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='recitations_validees'
    )
    audio_url              = models.CharField(max_length=500, blank=True)
    transcription          = models.TextField(blank=True)
    score_ia               = models.FloatField(default=0.0)
    mots_corrects          = models.IntegerField(default=0)
    fluidite               = models.FloatField(default=0.0)
    statut                 = models.CharField(
        max_length=20,
        choices=StatutRecitation.choices,
        default=StatutRecitation.EN_ATTENTE
    )
    commentaire_enseignant = models.TextField(blank=True)
    date_heure             = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date_heure']

    def __str__(self):
        return f"Récitation {self.eleve} — {self.score_ia}%"


class RecitationProgress(models.Model):

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE
    )

    sourate = models.CharField(max_length=100)

    ayah = models.IntegerField()

    score = models.FloatField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.utilisateur} - {self.sourate} {self.ayah}"       