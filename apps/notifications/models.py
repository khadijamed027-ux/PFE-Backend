from django.db import models
from django.contrib.auth import get_user_model

Utilisateur = get_user_model()


class TypeNotif(models.TextChoices):
    MESSAGE     = 'MESSAGE',     'Nouveau message'
    PROGRESSION = 'PROGRESSION', 'Progression élève'
    PAIEMENT    = 'PAIEMENT',    'Paiement'
    BADGE       = 'BADGE',       'Badge obtenu'
    ABSENCE     = 'ABSENCE',     'Absence'
    RAPPEL      = 'RAPPEL',      'Rappel révision'


class Notification(models.Model):
    destinataire = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE,
        related_name='notifications'
    )
    type_notif   = models.CharField(max_length=20, choices=TypeNotif.choices)
    titre        = models.CharField(max_length=200)
    message      = models.TextField()
    lue          = models.BooleanField(default=False)
    date_envoi   = models.DateTimeField(auto_now_add=True)
    data_extra   = models.JSONField(default=dict, blank=True)

    class Meta:
        verbose_name = "Notification"
        ordering = ['-date_envoi']

    def __str__(self):
        return f"{self.titre} → {self.destinataire}"