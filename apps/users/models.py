from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models


class RoleChoices(models.TextChoices):
    GERANT     = 'GERANT',     'Gérant'
    ENSEIGNANT = 'ENSEIGNANT', 'Enseignant'
    PARENT     = 'PARENT',     'Parent'
    ELEVE      = 'ELEVE',      'Élève'


class UtilisateurManager(BaseUserManager):
    def create_user(self, telephone, password=None, **extra_fields):
        if not telephone:
            raise ValueError('Le numéro de téléphone est obligatoire')
        user = self.model(telephone=telephone, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, telephone, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('role', RoleChoices.GERANT)
        return self.create_user(telephone, password, **extra_fields)


class Utilisateur(AbstractBaseUser, PermissionsMixin):
    telephone        = models.CharField(max_length=20, unique=True)
    nom              = models.CharField(max_length=100)
    prenom           = models.CharField(max_length=100)
    role             = models.CharField(max_length=20, choices=RoleChoices.choices)
    actif            = models.BooleanField(default=False)
    is_staff         = models.BooleanField(default=False)
    date_inscription = models.DateTimeField(auto_now_add=True)
    fcm_token        = models.TextField(blank=True, null=True)
    otp_code         = models.CharField(max_length=6, blank=True, null=True)
    otp_expiry       = models.DateTimeField(null=True, blank=True)
    otp_verified     = models.BooleanField(default=False)

    objects = UtilisateurManager()

    USERNAME_FIELD  = 'telephone'
    REQUIRED_FIELDS = ['nom', 'prenom', 'role']

    class Meta:
        verbose_name = "Utilisateur"

    @property
    def nom_complet(self):
        return f"{self.prenom} {self.nom}"


class ProfilGerant(models.Model):
    utilisateur  = models.OneToOneField(Utilisateur, on_delete=models.CASCADE,
                                        related_name='profil_gerant')
    niveau_acces = models.CharField(max_length=50, default='COMPLET')

    class Meta:
        verbose_name = "Profil Gérant"


class ProfilEnseignant(models.Model):
    utilisateur       = models.OneToOneField(Utilisateur, on_delete=models.CASCADE,
                                             related_name='profil_enseignant')
    specialite        = models.CharField(max_length=200, blank=True)
    score_test_coran  = models.FloatField(default=0.0)
    valide_par_gerant = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Profil Enseignant"


class ProfilParent(models.Model):
    utilisateur    = models.OneToOneField(Utilisateur, on_delete=models.CASCADE,
                                          related_name='profil_parent')
    adresse        = models.TextField(blank=True)
    moyen_paiement = models.CharField(max_length=50, default='ESPECES')

    class Meta:
        verbose_name = "Profil Parent"


class ProfilEleve(models.Model):
    utilisateur      = models.OneToOneField(Utilisateur, on_delete=models.CASCADE,
                                            related_name='profil_eleve')
    date_naissance   = models.DateField(null=True, blank=True)
    niveau           = models.CharField(max_length=100, blank=True)
    pourcentage_memo = models.FloatField(default=0.0)
    total_hizb       = models.IntegerField(default=0)

    class Meta:
        verbose_name = "Profil Élève"

class LienParentEleve(models.Model):
    parent = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE,
        related_name='enfants',
        limit_choices_to={'role': RoleChoices.PARENT}
    )
    eleve = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE,
        related_name='parents',
        limit_choices_to={'role': RoleChoices.ELEVE}
    )
    # ✅ Nouveaux champs
    niveau         = models.CharField(max_length=100, blank=True, default='مبتدئ')
    nom_mahdara    = models.CharField(max_length=200, blank=True)
    nom_enseignant = models.CharField(max_length=200, blank=True)
    montant_mensuel = models.DecimalField(
        max_digits=10, decimal_places=2, default=0)
    date_liaison   = models.DateTimeField(auto_now_add=True)
    actif          = models.BooleanField(default=True)

    class Meta:
        unique_together = ['parent', 'eleve']
        verbose_name    = "Lien Parent-Élève"

    def __str__(self):
        return f"{self.parent.nom_complet} → {self.eleve.nom_complet}"

class LienParentEleve(models.Model):
    """Liaison Parent ↔ Élève."""
    parent          = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE,
        related_name='enfants',
        limit_choices_to={'role': RoleChoices.PARENT}
    )
    eleve           = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE,
        related_name='parents',
        limit_choices_to={'role': RoleChoices.ELEVE}
    )
    niveau          = models.CharField(max_length=50, default='مبتدئ')
    hizb_debut      = models.IntegerField(default=1)
    mahdara         = models.ForeignKey(
        'mahdara.Mahdara', on_delete=models.SET_NULL,
        null=True, blank=True
    )
    date_liaison    = models.DateTimeField(auto_now_add=True)
    actif           = models.BooleanField(default=True)

    class Meta:
        unique_together = ['parent', 'eleve']
        verbose_name    = "Lien Parent-Élève"

    def __str__(self):
        return f"{self.parent.nom_complet} → {self.eleve.nom_complet}"        