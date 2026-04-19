"""
apps/recitation/views.py
API Récitation vocale — Système Mahdara
"""
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.contrib.auth import get_user_model
from apps.memorisation.models import (
    Recitation, Session, Badge, TypeBadge, PlanMemorisation
)
from .services import ServiceRecitationIA
import base64

Utilisateur = get_user_model()
service_ia  = ServiceRecitationIA()


class SoumettreRecitationView(APIView):
    """POST /api/recitation/soumettre/ — Élève soumet une récitation."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        session_id   = request.data.get('session_id')
        audio_base64 = request.data.get('audio_base64')
        texte_ref    = request.data.get('texte_reference', '')

        if not session_id:
            return Response({'error': 'session_id requis'}, status=400)

        try:
            session = Session.objects.get(id=session_id)
        except Session.DoesNotExist:
            return Response({'error': 'Session introuvable'}, status=404)

        # Traiter audio si fourni
        if audio_base64:
            try:
                audio_bytes  = base64.b64decode(audio_base64)
                audio_url    = service_ia.uploader_audio_s3(
                    audio_bytes, request.user.id
                )
                resultat_stt = service_ia.transcrire_audio(audio_bytes)
                transcription = resultat_stt.get('transcription', '')
                scores = service_ia.calculer_score(transcription, texte_ref)
            except Exception as e:
                return Response({'error': str(e)}, status=400)
        else:
            # Mode simulation sans audio
            audio_url     = ''
            transcription = texte_ref
            scores = {
                'score': 85.0, 'mots_corrects': 10,
                'total_mots': 12, 'fluidite': 90.0
            }

        # Sauvegarder récitation
        recitation = Recitation.objects.create(
            session=session,
            eleve=request.user,
            audio_url=audio_url,
            transcription=transcription,
            score_ia=scores['score'],
            mots_corrects=scores['mots_corrects'],
            fluidite=scores['fluidite'],
        )

        # Mettre à jour plan SM-2
        plan, _ = PlanMemorisation.objects.get_or_create(
            eleve=request.user
        )
        prochain_rappel = plan.calculer_prochain_rappel(scores['score'])

        # Vérifier badge score 95%
        _verifier_badge_score(request.user)

        return Response({
            'recitation_id':   recitation.id,
            'score_ia':        recitation.score_ia,
            'transcription':   transcription,
            'mots_corrects':   scores['mots_corrects'],
            'total_mots':      scores['total_mots'],
            'fluidite':        scores['fluidite'],
            'prochain_rappel': str(prochain_rappel),
            'message': 'Récitation soumise ! En attente de validation.',
        }, status=201)


class ValiderRecitationView(APIView):
    """POST /api/recitation/{id}/valider/ — Enseignant valide."""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        try:
            recitation = Recitation.objects.get(pk=pk)
        except Recitation.DoesNotExist:
            return Response({'error': 'Récitation introuvable'}, status=404)

        action      = request.data.get('action')  # valider/rejeter/revision
        commentaire = request.data.get('commentaire', '')

        statut_map = {
            'valider':  'VALIDEE',
            'rejeter':  'REJETEE',
            'revision': 'REVISION',
        }
        if action not in statut_map:
            return Response({'error': 'Action invalide'}, status=400)

        recitation.statut                 = statut_map[action]
        recitation.commentaire_enseignant = commentaire
        recitation.valide_par             = request.user
        recitation.save()

        # Générer badge si validée
        if action == 'valider':
            _verifier_badge_score(recitation.eleve)

        return Response({
            'message':    f'Récitation {action}e !',
            'recitation': recitation.id,
            'statut':     recitation.statut,
            'score_ia':   recitation.score_ia,
        })


class ListeRecitationsView(APIView):
    """GET /api/recitation/eleve/{id}/ — Liste récitations d'un élève."""
    permission_classes = [IsAuthenticated]

    def get(self, request, eleve_id):
        recitations = Recitation.objects.filter(eleve_id=eleve_id)
        return Response([{
            'id':           r.id,
            'session':      r.session.sourate,
            'score_ia':     r.score_ia,
            'statut':       r.statut,
            'date':         str(r.date_heure),
            'commentaire':  r.commentaire_enseignant,
        } for r in recitations])


def _verifier_badge_score(eleve):
    """Vérifier si l'élève mérite un badge score 95%+."""
    dernieres = Recitation.objects.filter(
        eleve=eleve, statut='VALIDEE'
    ).order_by('-date_heure')[:3]

    if len(dernieres) == 3 and all(r.score_ia >= 95 for r in dernieres):
        if not Badge.objects.filter(
            eleve=eleve, type_badge=TypeBadge.SCORE_95
        ).exists():
            Badge.objects.create(
                eleve=eleve,
                type_badge=TypeBadge.SCORE_95,
                description="Score ≥ 95% sur 3 sessions consécutives"
            )