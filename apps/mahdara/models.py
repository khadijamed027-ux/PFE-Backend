from django.db import models
from django.contrib.auth import get_user_model

Utilisateur = get_user_model()


class Mahdara(models.Model):
    gerant = models.ForeignKey(
        Utilisateur,
        on_delete=models.CASCADE,
        related_name='mahdaras',
        limit_choices_to={'role': 'GERANT'}
    )
    nom           = models.CharField(max_length=200)
    lieu          = models.CharField(max_length=300)
    reglement     = models.TextField(blank=True)
    description   = models.TextField(blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    actif         = models.BooleanField(default=True)
    frais_mensuel = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    class Meta:
        verbose_name = "Mahdara"

    def __str__(self):
        return self.nom


class MahdaraEnseignant(models.Model):
    mahdara    = models.ForeignKey(Mahdara, on_delete=models.CASCADE,
                                   related_name='enseignants')
    enseignant = models.ForeignKey(Utilisateur, on_delete=models.CASCADE,
                                   related_name='mahdaras_enseignant',
                                   limit_choices_to={'role': 'ENSEIGNANT'})
    date_ajout = models.DateTimeField(auto_now_add=True)
    actif      = models.BooleanField(default=True)

    class Meta:
        unique_together = ['mahdara', 'enseignant']
        verbose_name = "Enseignant de Mahdara"


class MahdaraEleve(models.Model):
    mahdara          = models.ForeignKey(Mahdara, on_delete=models.CASCADE,
                                         related_name='eleves')
    eleve            = models.ForeignKey(Utilisateur, on_delete=models.CASCADE,
                                         related_name='mahdaras_eleve',
                                         limit_choices_to={'role': 'ELEVE'})
    enseignant       = models.ForeignKey(Utilisateur, on_delete=models.SET_NULL,
                                         null=True, related_name='eleves_assignes',
                                         limit_choices_to={'role': 'ENSEIGNANT'})
    date_inscription = models.DateTimeField(auto_now_add=True)
    actif            = models.BooleanField(default=True)

    class Meta:
        unique_together = ['mahdara', 'eleve']
        verbose_name = "Élève de Mahdara"