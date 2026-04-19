"""
apps/rapports/services.py
Génération PDF (ReportLab) + Tâches Celery automatiques
"""

# ══════════════════════════════════════════════════════════════════════════════
# SERVICE PDF
# ══════════════════════════════════════════════════════════════════════════════
import io
import boto3
import uuid
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from django.conf import settings


class ServicePDF:
    """Génération de certificats et rapports PDF."""

    def _uploader_s3(self, buffer: io.BytesIO, nom_fichier: str) -> str:
        if not settings.AWS_ACCESS_KEY_ID:
            return ''
        try:
            s3 = boto3.client(
                's3',
                aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
                aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
                region_name=settings.AWS_S3_REGION_NAME,
            )
            s3.put_object(
                Bucket=settings.AWS_STORAGE_BUCKET_NAME,
                Key=nom_fichier,
                Body=buffer.getvalue(),
                ContentType='application/pdf',
            )
            return f"https://{settings.AWS_STORAGE_BUCKET_NAME}.s3.amazonaws.com/{nom_fichier}"
        except Exception as e:
            print(f"[WARN] Upload S3: {e}")
            return ''

    def generer_certificat_badge(self, eleve_nom: str, type_badge: str,
                                  description: str) -> io.BytesIO:
        """Générer un certificat PDF pour un badge obtenu."""
        buffer = io.BytesIO()
        doc    = SimpleDocTemplate(buffer, pagesize=A4,
                                   rightMargin=2*cm, leftMargin=2*cm,
                                   topMargin=3*cm, bottomMargin=2*cm)
        styles = getSampleStyleSheet()
        story  = []

        # Titre
        style_titre = ParagraphStyle(
            'Titre', parent=styles['Title'],
            fontSize=22, textColor=colors.HexColor('#1565C0'),
            spaceAfter=20, alignment=TA_CENTER
        )
        style_sous = ParagraphStyle(
            'SousTitre', parent=styles['Normal'],
            fontSize=14, textColor=colors.HexColor('#0D3C6E'),
            spaceAfter=10, alignment=TA_CENTER
        )
        style_corps = ParagraphStyle(
            'Corps', parent=styles['Normal'],
            fontSize=12, spaceAfter=8, alignment=TA_CENTER
        )

        story.append(Paragraph("🕌 Système Mahdara — Mauritanie", style_sous))
        story.append(Spacer(1, 0.5*cm))
        story.append(Paragraph("CERTIFICAT DE MÉMORISATION", style_titre))
        story.append(Spacer(1, 0.5*cm))

        story.append(Paragraph(
            f"Ce certificat est décerné à :", style_corps
        ))
        story.append(Paragraph(
            f"<b>{eleve_nom}</b>",
            ParagraphStyle('Nom', parent=styles['Normal'],
                           fontSize=18, textColor=colors.HexColor('#C62828'),
                           alignment=TA_CENTER, spaceAfter=10)
        ))
        story.append(Paragraph(f"Pour avoir obtenu le badge :", style_corps))
        story.append(Paragraph(
            f"<b>{description}</b>",
            ParagraphStyle('Badge', parent=styles['Normal'],
                           fontSize=14, textColor=colors.HexColor('#2E7D32'),
                           alignment=TA_CENTER, spaceAfter=15)
        ))
        story.append(Paragraph(
            f"Date : {datetime.now().strftime('%d/%m/%Y')}", style_corps
        ))
        story.append(Spacer(1, 1*cm))
        story.append(Paragraph(
            "بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ",
            ParagraphStyle('Arabe', parent=styles['Normal'],
                           fontSize=16, alignment=TA_CENTER)
        ))

        doc.build(story)
        buffer.seek(0)
        return buffer

    def generer_recu_paiement(self, parent_nom: str, eleve_nom: str,
                               montant: float, reference: str,
                               type_paiement: str, date: str) -> io.BytesIO:
        """Générer un reçu de paiement PDF."""
        buffer = io.BytesIO()
        doc    = SimpleDocTemplate(buffer, pagesize=A4,
                                   rightMargin=2*cm, leftMargin=2*cm,
                                   topMargin=2*cm, bottomMargin=2*cm)
        styles = getSampleStyleSheet()
        story  = []

        style_h = ParagraphStyle('H', parent=styles['Title'],
                                 fontSize=16, textColor=colors.HexColor('#1565C0'),
                                 alignment=TA_CENTER)
        story.append(Paragraph("REÇU DE PAIEMENT — MAHDARA", style_h))
        story.append(Spacer(1, 0.5*cm))

        donnees = [
            ['Référence',    reference],
            ['Parent',       parent_nom],
            ['Élève',        eleve_nom],
            ['Type',         type_paiement],
            ['Montant',      f"{montant:.2f} MRU"],
            ['Date',         date],
            ['Statut',       '✓ CONFIRMÉ'],
        ]
        table = Table(donnees, colWidths=[6*cm, 11*cm])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (0,-1), colors.HexColor('#E3F2FD')),
            ('BACKGROUND', (0,6), (1,6), colors.HexColor('#E8F5E9')),
            ('TEXTCOLOR',  (0,0), (-1,-1), colors.HexColor('#0D3C6E')),
            ('FONTNAME',   (0,0), (0,-1), 'Helvetica-Bold'),
            ('FONTSIZE',   (0,0), (-1,-1), 10),
            ('GRID',       (0,0), (-1,-1), 0.5, colors.HexColor('#BBDEFB')),
            ('ROWBACKGROUNDS', (0,0), (-1,-1),
             [colors.white, colors.HexColor('#F8FBFF')]),
            ('PADDING',    (0,0), (-1,-1), 8),
        ]))
        story.append(table)
        story.append(Spacer(1, 1*cm))
        story.append(Paragraph(
            "Merci pour votre confiance — نظام المحضرة الموريتانية",
            ParagraphStyle('Pied', parent=styles['Normal'],
                           fontSize=9, textColor=colors.gray, alignment=TA_CENTER)
        ))

        doc.build(story)
        buffer.seek(0)
        return buffer

    def generer_rapport_mensuel(self, mahdara_nom: str, periode: str,
                                 stats: dict, paiements: list) -> io.BytesIO:
        """Générer le rapport mensuel complet de la Mahdara."""
        buffer = io.BytesIO()
        doc    = SimpleDocTemplate(buffer, pagesize=A4,
                                   rightMargin=2*cm, leftMargin=2*cm,
                                   topMargin=2*cm, bottomMargin=2*cm)
        styles = getSampleStyleSheet()
        story  = []

        style_h = ParagraphStyle('H', parent=styles['Title'],
                                 fontSize=16, textColor=colors.HexColor('#1565C0'),
                                 alignment=TA_CENTER)
        story.append(Paragraph(f"RAPPORT MENSUEL — {mahdara_nom}", style_h))
        story.append(Paragraph(
            f"Période : {periode}",
            ParagraphStyle('P', parent=styles['Normal'],
                           fontSize=11, alignment=TA_CENTER, spaceAfter=15)
        ))

        # Statistiques
        story.append(Paragraph("1. Statistiques pédagogiques",
                                styles['Heading2']))
        stat_data = [
            ['Indicateur', 'Valeur'],
            ['Nombre d\'élèves actifs', str(stats.get('nb_eleves', 0))],
            ['Sessions enregistrées',  str(stats.get('nb_sessions', 0))],
            ['Récitations validées',   str(stats.get('nb_recitations', 0))],
            ['Score IA moyen',         f"{stats.get('score_moyen', 0):.1f}%"],
            ['Hizb complétés',         str(stats.get('hizb_completes', 0))],
        ]
        table_stats = Table(stat_data, colWidths=[10*cm, 7*cm])
        table_stats.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1565C0')),
            ('TEXTCOLOR',  (0,0), (-1,0), colors.white),
            ('FONTNAME',   (0,0), (-1,0), 'Helvetica-Bold'),
            ('GRID',       (0,0), (-1,-1), 0.5, colors.HexColor('#BBDEFB')),
            ('PADDING',    (0,0), (-1,-1), 7),
            ('ROWBACKGROUNDS', (1,0), (-1,-1),
             [colors.white, colors.HexColor('#F8FBFF')]),
        ]))
        story.append(table_stats)
        story.append(Spacer(1, 0.5*cm))

        # Finances
        story.append(Paragraph("2. Récapitulatif financier", styles['Heading2']))
        fin_data = [['Parent', 'Élève', 'Montant', 'Statut', 'Date']]
        for p in paiements[:20]:  # max 20 lignes
            fin_data.append([
                p.get('parent', ''),
                p.get('eleve', ''),
                f"{p.get('montant', 0):.2f} MRU",
                p.get('statut', ''),
                p.get('date', ''),
            ])
        table_fin = Table(fin_data, colWidths=[4*cm, 4*cm, 3.5*cm, 3*cm, 3*cm])
        table_fin.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1565C0')),
            ('TEXTCOLOR',  (0,0), (-1,0), colors.white),
            ('FONTNAME',   (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE',   (0,0), (-1,-1), 8),
            ('GRID',       (0,0), (-1,-1), 0.5, colors.HexColor('#BBDEFB')),
            ('PADDING',    (0,0), (-1,-1), 5),
            ('ROWBACKGROUNDS', (1,0), (-1,-1),
             [colors.white, colors.HexColor('#F8FBFF')]),
        ]))
        story.append(table_fin)
        story.append(Spacer(1, 1*cm))
        story.append(Paragraph(
            f"Rapport généré automatiquement le {datetime.now().strftime('%d/%m/%Y à %H:%M')}",
            ParagraphStyle('Pied', parent=styles['Normal'],
                           fontSize=8, textColor=colors.gray, alignment=TA_RIGHT)
        ))

        doc.build(story)
        buffer.seek(0)
        return buffer


# ══════════════════════════════════════════════════════════════════════════════
# TÂCHES CELERY
# ══════════════════════════════════════════════════════════════════════════════
"""
# config/celery.py
import os
from celery import Celery
from celery.schedules import crontab

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
app = Celery('mahdara')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

# Tâches planifiées
app.conf.beat_schedule = {
    # Rapport mensuel : le 1er de chaque mois à 8h
    'rapport-mensuel': {
        'task':     'apps.rapports.tasks.generer_rapports_mensuels',
        'schedule': crontab(hour=8, minute=0, day_of_month=1),
    },
    # Rappels répétition espacée : chaque jour à 7h
    'rappels-revision': {
        'task':     'apps.memorisation.tasks.envoyer_rappels_revision',
        'schedule': crontab(hour=7, minute=0),
    },
    # Alertes paiements retard : chaque lundi à 9h
    'alertes-paiements': {
        'task':     'apps.finances.tasks.alerter_retards_paiement',
        'schedule': crontab(hour=9, minute=0, day_of_week=1),
    },
}


# apps/rapports/tasks.py
from celery import shared_task

@shared_task
def generer_rapports_mensuels():
    from datetime import datetime
    from apps.rapports.services import ServicePDF
    # TODO: itérer sur toutes les Mahdaras actives et envoyer les rapports
    print(f"[Celery] Génération rapports mensuels — {datetime.now()}")


@shared_task
def envoyer_rappels_revision():
    from django.utils import timezone
    from apps.memorisation.models import PlanMemorisation
    plans = PlanMemorisation.objects.filter(prochain_rappel__lte=timezone.now())
    for plan in plans:
        # Envoyer notification FCM à l'élève
        print(f"[Celery] Rappel révision → {plan.eleve}")


@shared_task
def alerter_retards_paiement():
    from datetime import datetime, timedelta
    # TODO: trouver les élèves avec frais en retard et notifier
    print(f"[Celery] Vérification retards paiement — {datetime.now()}")
"""
