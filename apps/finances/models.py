from django.db import models
from django.contrib.auth import get_user_model

Utilisateur = get_user_model()


class TypePaiement(models.TextChoices):
    FRAIS_MENSUEL = 'FRAIS',       'Frais mensuels'
    SADAQA        = 'SADAQA',      'Sadaqa'
    INSCRIPTION   = 'INSCRIPTION', 'Frais inscription'


class StatutPaiement(models.TextChoices):
    EN_ATTENTE = 'EN_ATTENTE', 'En attente'
    CONFIRME   = 'CONFIRME',   'Confirmé'
    ECHOUE     = 'ECHOUE',     'Échoué'


class MoyenPaiement(models.TextChoices):
    BANKILY = 'BANKILY', 'Bankily'
    MASRVI  = 'MASRVI',  'Masrvi'
    ESPECES = 'ESPECES', 'Espèces'


class Paiement(models.Model):
    parent           = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE,
        related_name='paiements',
        limit_choices_to={'role': 'PARENT'}
    )
    eleve            = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE,
        related_name='paiements_recus',
        limit_choices_to={'role': 'ELEVE'}
    )
    type_paiement    = models.CharField(max_length=20, choices=TypePaiement.choices)
    moyen            = models.CharField(max_length=20, choices=MoyenPaiement.choices,
                                        default=MoyenPaiement.ESPECES)
    montant          = models.DecimalField(max_digits=10, decimal_places=2)
    date_transaction = models.DateTimeField(auto_now_add=True)
    reference_mobile = models.CharField(max_length=100, blank=True)
    statut           = models.CharField(max_length=20, choices=StatutPaiement.choices,
                                        default=StatutPaiement.EN_ATTENTE)
    recu_url         = models.URLField(blank=True)
    note             = models.TextField(blank=True)
    periode          = models.CharField(max_length=7, blank=True)

    class Meta:
        verbose_name = "Paiement"
        ordering = ['-date_transaction']

    def __str__(self):
        return f"{self.montant} MRU — {self.parent} ({self.statut})"

from django.db import models
from django.contrib.auth import get_user_model

Utilisateur = get_user_model()


class TypePaiement(models.TextChoices):
    FRAIS_MENSUEL = 'FRAIS',       'Frais mensuels'
    SADAQA        = 'SADAQA',      'Sadaqa'
    INSCRIPTION   = 'INSCRIPTION', 'Frais inscription'


class StatutPaiement(models.TextChoices):
    EN_ATTENTE  = 'EN_ATTENTE',  'En attente de validation'
    VALIDE      = 'VALIDE',      'Validé par le Gérant'
    REJETE      = 'REJETE',      'Rejeté par le Gérant'


class MoyenPaiement(models.TextChoices):
    BANKILY = 'BANKILY', 'Bankily'
    MASRVI  = 'MASRVI',  'Masrvi'
    ESPECES = 'ESPECES', 'Espèces'


class Paiement(models.Model):
    parent           = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE,
        related_name='paiements',
        limit_choices_to={'role': 'PARENT'}
    )
    eleve            = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE,
        related_name='paiements_recus',
        limit_choices_to={'role': 'ELEVE'}
    )
    type_paiement    = models.CharField(max_length=20, choices=TypePaiement.choices)
    moyen            = models.CharField(max_length=20, choices=MoyenPaiement.choices,
                                        default=MoyenPaiement.ESPECES)
    montant          = models.DecimalField(max_digits=10, decimal_places=2)
    date_transaction = models.DateTimeField(auto_now_add=True)
    reference_mobile = models.CharField(max_length=100, blank=True)
    statut           = models.CharField(max_length=20, choices=StatutPaiement.choices,
                                        default=StatutPaiement.EN_ATTENTE)
    # Capture du paiement (image)
    capture_paiement = models.ImageField(
        upload_to='paiements/captures/',
        null=True, blank=True,
        verbose_name='Capture du paiement'
    )
    note             = models.TextField(blank=True)
    periode          = models.CharField(max_length=7, blank=True)
    # Validation gérant
    valide_par       = models.ForeignKey(
        Utilisateur, on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='paiements_valides'
    )
    date_validation  = models.DateTimeField(null=True, blank=True)
    motif_rejet      = models.TextField(blank=True)

    class Meta:
        verbose_name = "Paiement"
        ordering = ['-date_transaction']

    def __str__(self):
        return f"{self.montant} MRU — {self.parent} ({self.statut})"
