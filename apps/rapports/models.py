from django.db import models
from django.contrib.auth import get_user_model

Utilisateur = get_user_model()


class TypeRapport(models.TextChoices):
    MENSUEL     = 'MENSUEL',     'Rapport mensuel'
    PROGRESSION = 'PROGRESSION', 'Rapport progression'
    FINANCIER   = 'FINANCIER',   'Rapport financier'


class Rapport(models.Model):
    mahdara_id      = models.IntegerField()
    type_rapport    = models.CharField(max_length=20, choices=TypeRapport.choices)
    periode         = models.CharField(max_length=7, blank=True)
    date_generation = models.DateTimeField(auto_now_add=True)
    fichier_url     = models.URLField(blank=True)
    genere_par      = models.ForeignKey(
        Utilisateur, on_delete=models.SET_NULL, null=True
    )

    class Meta:
        verbose_name = "Rapport"
        ordering = ['-date_generation']