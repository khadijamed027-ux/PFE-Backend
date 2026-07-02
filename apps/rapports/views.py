from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.http import HttpResponse
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.lib.units import cm
import io
from django.contrib.auth import get_user_model
from apps.memorisation.models import Session, Badge
from apps.recitation.models import Recitation
from apps.finances.models import Paiement, StatutPaiement
from apps.users.models import LienParentEleve
Utilisateur = get_user_model()


def generer_pdf_progression(eleve):
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    W, H = A4

    # Fond
    c.setFillColor(colors.HexColor('#F8FBFF'))
    c.rect(0, 0, W, H, fill=1, stroke=0)

    # Titre
    c.setFillColor(colors.HexColor('#1565C0'))
    c.rect(0, H-80, W, 80, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont('Helvetica-Bold', 18)
    c.drawCentredString(W/2, H-40, 'Système Mahdara — Mauritanie')
    c.setFont('Helvetica', 12)
    c.drawCentredString(W/2, H-62, f'Rapport de progression — {eleve.nom_complet}')

    # Infos élève
    c.setFillColor(colors.HexColor('#0D3C6E'))
    c.setFont('Helvetica-Bold', 13)
    c.drawString(2*cm, H-110, 'Informations élève')
    c.setStrokeColor(colors.HexColor('#1565C0'))
    c.setLineWidth(1)
    c.line(2*cm, H-115, W-2*cm, H-115)

    c.setFont('Helvetica', 11)
    c.setFillColor(colors.HexColor('#333333'))
    c.drawString(2*cm, H-135, f'Nom complet : {eleve.nom_complet}')
    c.drawString(2*cm, H-155, f'Téléphone   : {eleve.telephone}')
    c.drawString(2*cm, H-175, f'Rôle        : {eleve.get_role_display()}')

    # Statistiques mémorisation
    sessions    = Session.objects.filter(eleve=eleve)
    memorises   = sessions.filter(statut='MEMORISE').count()
    en_cours    = sessions.filter(statut='EN_COURS').count()
    recitations = Recitation.objects.filter(eleve=eleve)
    score_moy   = 0
    if recitations.exists():
        score_moy = sum(r.score_ia for r in recitations) / recitations.count()
    badges = Badge.objects.filter(eleve=eleve)

    c.setFillColor(colors.HexColor('#0D3C6E'))
    c.setFont('Helvetica-Bold', 13)
    c.drawString(2*cm, H-210, 'Statistiques de mémorisation')
    c.line(2*cm, H-215, W-2*cm, H-215)

    # Boîtes statistiques
    stats = [
        ('Sessions totales', sessions.count()),
        ('Sourates mémorisées', memorises),
        ('En cours', en_cours),
        ('Score IA moyen', f'{score_moy:.1f}%'),
        ('Badges obtenus', badges.count()),
    ]
    x_pos = 2*cm
    y_pos = H-260
    for label, valeur in stats:
        c.setFillColor(colors.HexColor('#E3F2FD'))
        c.setStrokeColor(colors.HexColor('#1565C0'))
        c.setLineWidth(0.5)
        c.roundRect(x_pos, y_pos-30, 8*cm, 40, 5, fill=1)
        c.setFillColor(colors.HexColor('#1565C0'))
        c.setFont('Helvetica-Bold', 10)
        c.drawCentredString(x_pos+4*cm, y_pos-10, str(valeur))
        c.setFillColor(colors.HexColor('#555555'))
        c.setFont('Helvetica', 8)
        c.drawCentredString(x_pos+4*cm, y_pos-25, label)
        if x_pos + 9*cm > W - 2*cm:
            x_pos = 2*cm
            y_pos -= 55
        else:
            x_pos += 9*cm

    # Liste des sessions
    y = H-360
    c.setFillColor(colors.HexColor('#0D3C6E'))
    c.setFont('Helvetica-Bold', 13)
    y -= 40
    c.drawString(2*cm, y-40, 'Détail des sessions')
    y -= 40
    c.line(2*cm, y-5, W-2*cm, y-5)

    # En-tête tableau
    y -= 30
    c.setFillColor(colors.HexColor('#1565C0'))
    c.rect(2*cm, y-5, W-4*cm, 20, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont('Helvetica-Bold', 9)
    c.drawString(2.5*cm, y+2, 'Sourate')
    c.drawString(8*cm,   y+2, 'Hizb')
    c.drawString(11*cm,  y+2, 'Statut')
    c.drawString(15*cm,  y+2, 'Date')

    y -= 20
    for i, s in enumerate(sessions[:15]):
        bg = colors.HexColor('#F8FBFF') if i % 2 == 0 else colors.white
        c.setFillColor(bg)
        c.rect(2*cm, y-5, W-4*cm, 18, fill=1, stroke=0)
        c.setFillColor(colors.HexColor('#333333'))
        c.setFont('Helvetica', 9)
        c.drawString(2.5*cm, y+2,  s.sourate)
        c.drawString(8*cm,   y+2,  s.hizb or '-')
        c.drawString(11*cm,  y+2,  s.get_statut_display())
        c.drawString(15*cm,  y+2,  str(s.date.date()))
        y -= 18
        if y < 3*cm:
            break

    # Pied de page
    from datetime import datetime
    c.setFillColor(colors.HexColor('#888888'))
    c.setFont('Helvetica', 8)
    c.drawCentredString(W/2, 1.5*cm,
        f'Généré le {datetime.now().strftime("%d/%m/%Y à %H:%M")} — Système Mahdara v2.0')

    c.save()
    buffer.seek(0)
    return buffer


class RapportProgressionView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, eleve_id):

        user = request.user
        role = user.role

        try:
            eleve = Utilisateur.objects.get(
                pk=eleve_id,
                role='ELEVE'
            )

        except Utilisateur.DoesNotExist:
            return Response(
                {'error': 'Élève introuvable'},
                status=404
            )

        # ─────────────────────────────
        # GERANT → accès total
        # ─────────────────────────────
        if role == 'GERANT':
            pass

        # ─────────────────────────────
        # ENSEIGNANT → فقط طلابه
        # ─────────────────────────────
        # في apps/rapports/views.py — استبدل شرط ENSEIGNANT بـ:
        elif role == 'ENSEIGNANT':
            from apps.mahdara.models import MahdaraEnseignant, MahdaraEleve
            # ✅ التحقق من المحضرة بدلاً من Session
            dans_mahdara = MahdaraEleve.objects.filter(
                eleve=eleve,
                mahdara__enseignants__enseignant=request.user,
                mahdara__enseignants__actif=True
            ).exists()
            if not dans_mahdara:
                return Response({'error': 'Cet élève ne vous appartient pas'}, status=403)
        # ─────────────────────────────
        # PARENT → فقط أبناءه
        # ─────────────────────────────
        elif role == 'PARENT':

            existe = LienParentEleve.objects.filter(
                parent=user,
                eleve=eleve,
                actif=True
            ).exists()

            if not existe:
                return Response(
                    {'error': 'Cet élève ne vous appartient pas'},
                    status=403
                )

        else:
            return Response(
                {'error': 'Accès refusé'},
                status=403
            )

        # ─────────────────────────────
        # Génération PDF
        # ─────────────────────────────
        buffer = generer_pdf_progression(eleve)

        response = HttpResponse(
            buffer,
            content_type='application/pdf'
        )

        response['Content-Disposition'] = (
            f'attachment; filename="rapport_{eleve.telephone}.pdf"'
        )

        return response

class DashboardGerantView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        eleves      = Utilisateur.objects.filter(role='ELEVE')
        enseignants = Utilisateur.objects.filter(role='ENSEIGNANT')
        parents     = Utilisateur.objects.filter(role='PARENT')
        sessions    = Session.objects.all()
        paiements   = Paiement.objects.filter(statut=StatutPaiement.VALIDE)
        total_paie  = sum(float(p.montant) for p in paiements)

        return Response({
            'statistiques': {
                'nb_eleves':      eleves.count(),
                'nb_enseignants': enseignants.count(),
                'nb_parents':     parents.count(),
                'nb_sessions':    sessions.count(),
                'total_paiements': total_paie,
            },
            'eleves_actifs': [{
                'id':    e.id,
                'nom':   e.nom_complet,
                'sessions': Session.objects.filter(eleve=e).count(),
                'memorises': Session.objects.filter(
                    eleve=e, statut='MEMORISE'
                ).count(),
            } for e in eleves],
        })