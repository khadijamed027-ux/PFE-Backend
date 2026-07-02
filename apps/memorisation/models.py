"""
apps/memorisation/models.py
"""
from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta

Utilisateur = get_user_model()


class StatutSession(models.TextChoices):
    EN_COURS  = 'EN_COURS',  'En cours'
    MEMORISE  = 'MEMORISE',  'Mémorisé'
    REVISION  = 'REVISION',  'En révision'
    ABANDONNE = 'ABANDONNE', 'Abandonné'


class Session(models.Model):
    eleve      = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE,
        related_name='sessions'
    )
    enseignant = models.ForeignKey(
        Utilisateur, on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='sessions_enseignees'
    )
    sourate        = models.CharField(max_length=100)
    hizb           = models.CharField(max_length=50, blank=True)
    duree_minutes  = models.IntegerField(default=0)
    commentaire    = models.TextField(blank=True)
    statut         = models.CharField(
        max_length=20,
        choices=StatutSession.choices,
        default=StatutSession.EN_COURS
    )
    date       = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-date']

    def __str__(self):
        return f"Session {self.eleve} — {self.sourate}"


class PlanMemorisation(models.Model):
    eleve           = models.OneToOneField(
        Utilisateur, on_delete=models.CASCADE,
        related_name='plan_memorisation'
    )
    hizb_actuel     = models.IntegerField(default=1)
    facilite        = models.FloatField(default=2.5)
    intervalle      = models.IntegerField(default=1)
    repetitions     = models.IntegerField(default=0)
    prochain_rappel = models.DateField(default=timezone.now)

    # ✅ حفظ تقدم الختمة
    sourate_actuelle = models.CharField(
        max_length=100, default='Al-Faatiha'
    )
    ayah_actuelle = models.IntegerField(default=1)

    def calculer_prochain_rappel(self, score: float):
        q = int(score / 20)
        if q < 3:
            self.repetitions = 0
            self.intervalle  = 1
        else:
            if self.repetitions == 0:
                self.intervalle = 1
            elif self.repetitions == 1:
                self.intervalle = 6
            else:
                self.intervalle = round(self.intervalle * self.facilite)
            self.facilite = max(
                1.3,
                self.facilite + 0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)
            )
            self.repetitions += 1
        self.prochain_rappel = (
            timezone.now() + timedelta(days=self.intervalle)
        ).date()
        self.save()
        return self.prochain_rappel

    def __str__(self):
        return f"Plan {self.eleve}"


class TypeBadge(models.TextChoices):
    PREMIER_HIZB = 'PREMIER_HIZB', 'Premier Hizb'
    DIX_SESSIONS = 'DIX_SESSIONS', '10 Sessions'
    SCORE_95     = 'SCORE_95',     'Score 95%+'
    KHATMA       = 'KHATMA',       'Khatma complète'
    REGULIER     = 'REGULIER',     'Régularité 30 jours'


class Badge(models.Model):
    eleve       = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE,
        related_name='badges'
    )
    type_badge  = models.CharField(
        max_length=50, choices=TypeBadge.choices
    )
    description = models.TextField(blank=True)
    date_obtenu = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['eleve', 'type_badge']

    def __str__(self):
        return f"Badge {self.type_badge} — {self.eleve}"


class KhattmaEleve(models.Model):
    """ختمة — Récitation complète du Coran."""
    eleve              = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE,
        related_name='khattmat'
    )
    numero_khattma     = models.IntegerField(default=1)
    date_debut         = models.DateField(auto_now_add=True)
    date_fin           = models.DateField(null=True, blank=True)
    complete           = models.BooleanField(default=False)
    score_moyen        = models.FloatField(default=0.0)
    nb_sessions_vocales = models.IntegerField(default=0)

    class Meta:
        ordering = ['-date_debut']

    def __str__(self):
        return f"Khatma {self.numero_khattma} — {self.eleve}"


class Tasbih(models.Model):
    """مسبحة رقمية."""
    utilisateur = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE,
        related_name='tasbihat'
    )
    type_dhikr  = models.CharField(max_length=50)
    compte      = models.IntegerField(default=0)
    objectif    = models.IntegerField(default=33)
    updated_at  = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ['utilisateur', 'type_dhikr']

    def __str__(self):
        return f"Tasbih {self.type_dhikr} — {self.utilisateur}"


class Presence(models.Model):
    """Présence d'un élève à une session."""
    eleve      = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE,
        related_name='presences'
    )
    enseignant = models.ForeignKey(
        Utilisateur, on_delete=models.SET_NULL,
        null=True, related_name='presences_saisies'
    )
    date       = models.DateField(auto_now_add=True)
    present    = models.BooleanField(default=True)
    remarque   = models.TextField(blank=True)

    class Meta:
        unique_together = ['eleve', 'date']
        ordering        = ['-date']

    def __str__(self):
        statut = 'حاضر' if self.present else 'غائب'
        return f"{self.eleve.nom_complet} — {self.date} — {statut}"


class RemarqueEnseignant(models.Model):
    """Remarque d'un enseignant sur un élève."""
    eleve      = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE,
        related_name='remarques'
    )
    enseignant = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE,
        related_name='remarques_faites'
    )
    contenu    = models.TextField()
    date       = models.DateTimeField(auto_now_add=True)
    type_remarque = models.CharField(
        max_length=20,
        choices=[
            ('POSITIF',  'Positif'),
            ('NEGATIF',  'Négatif'),
            ('NEUTRE',   'Neutre'),
        ],
        default='NEUTRE'
    )

    class Meta:
        ordering = ['-date']

    def __str__(self):
        return f"Remarque {self.enseignant} → {self.eleve}"