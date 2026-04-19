from django.db import models
from django.contrib.auth import get_user_model

Utilisateur = get_user_model()


class StatutSession(models.TextChoices):
    EN_COURS    = 'EN_COURS',    'En cours'
    MEMORISE    = 'MEMORISE',    'Mémorisé'
    EN_REVISION = 'EN_REVISION', 'En révision'


class Session(models.Model):
    enseignant          = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE,
        related_name='sessions_enseignees',
        limit_choices_to={'role': 'ENSEIGNANT'}
    )
    eleve               = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE,
        related_name='sessions_eleve',
        limit_choices_to={'role': 'ELEVE'}
    )
    sourate             = models.CharField(max_length=100)
    hizb                = models.CharField(max_length=50, blank=True)
    numero_enseignement = models.IntegerField(default=1)
    date                = models.DateTimeField(auto_now_add=True)
    duree_minutes       = models.IntegerField(default=0)
    statut              = models.CharField(
        max_length=20, choices=StatutSession.choices,
        default=StatutSession.EN_COURS
    )
    commentaire         = models.TextField(blank=True)
    nombre_cercles      = models.IntegerField(default=0)

    class Meta:
        verbose_name = "Session"
        ordering = ['-date']

    def __str__(self):
        return f"{self.eleve} - {self.sourate} ({self.date.date()})"


class StatutRecitation(models.TextChoices):
    EN_ATTENTE = 'EN_ATTENTE', 'En attente'
    VALIDEE    = 'VALIDEE',    'Validée'
    REJETEE    = 'REJETEE',    'Rejetée'
    REVISION   = 'REVISION',   'Révision'


class Recitation(models.Model):
    session       = models.ForeignKey(Session, on_delete=models.CASCADE,
                                      related_name='recitations')
    eleve         = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE,
        related_name='recitations',
        limit_choices_to={'role': 'ELEVE'}
    )
    audio_url     = models.URLField(blank=True)
    transcription = models.TextField(blank=True)
    score_ia      = models.FloatField(default=0.0)
    mots_corrects = models.IntegerField(default=0)
    fluidite      = models.FloatField(default=0.0)
    statut        = models.CharField(
        max_length=20, choices=StatutRecitation.choices,
        default=StatutRecitation.EN_ATTENTE
    )
    commentaire_enseignant = models.TextField(blank=True)
    date_heure    = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Récitation"
        ordering = ['-date_heure']


class TypeBadge(models.TextChoices):
    HIZB_TERMINE = 'HIZB',     'Hizb terminé'
    JUZ_TERMINE  = 'JUZ',      'Juz terminé'
    HAFIZ        = 'HAFIZ',    'Hafiz'
    SCORE_95     = 'SCORE_95', 'Score 95%+'


class Badge(models.Model):
    eleve          = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE,
        related_name='badges',
        limit_choices_to={'role': 'ELEVE'}
    )
    type_badge     = models.CharField(max_length=20, choices=TypeBadge.choices)
    description    = models.CharField(max_length=300)
    date_obtention = models.DateTimeField(auto_now_add=True)
    certificat_url = models.URLField(blank=True)

    class Meta:
        verbose_name = "Badge"


class PlanMemorisation(models.Model):
    eleve           = models.OneToOneField(
        Utilisateur, on_delete=models.CASCADE,
        related_name='plan_memorisation',
        limit_choices_to={'role': 'ELEVE'}
    )
    prochain_rappel = models.DateTimeField(null=True, blank=True)
    rythme_hebdo    = models.IntegerField(default=5)
    facilite        = models.FloatField(default=2.5)
    intervalle_jours = models.IntegerField(default=1)
    repetitions     = models.IntegerField(default=0)

    class Meta:
        verbose_name = "Plan de mémorisation"

    def calculer_prochain_rappel(self, score):
        from django.utils import timezone
        from datetime import timedelta
        q = min(5, max(0, int(score / 20)))
        if q < 3:
            self.repetitions = 0
            self.intervalle_jours = 1
        else:
            if self.repetitions == 0:
                self.intervalle_jours = 1
            elif self.repetitions == 1:
                self.intervalle_jours = 6
            else:
                self.intervalle_jours = round(self.intervalle_jours * self.facilite)
            self.facilite = max(1.3, self.facilite + 0.1 - (5-q) * (0.08 + (5-q) * 0.02))
            self.repetitions += 1
        self.prochain_rappel = timezone.now() + timedelta(days=self.intervalle_jours)
        self.save()
        return self.prochain_rappel