from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.contrib.auth import get_user_model
from .models import Session, Recitation, Badge, PlanMemorisation, StatutSession

Utilisateur = get_user_model()


class SessionListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        if user.role == 'ENSEIGNANT':
            sessions = Session.objects.filter(enseignant=user)
        elif user.role == 'ELEVE':
            sessions = Session.objects.filter(eleve=user)
        elif user.role == 'PARENT':
            eleves = Utilisateur.objects.filter(
                profil_eleve__parent__utilisateur=user
            )
            sessions = Session.objects.filter(eleve__in=eleves)
        else:
            sessions = Session.objects.all()

        data = [{
            'id':      s.id,
            'eleve':   s.eleve.nom_complet,
            'sourate': s.sourate,
            'hizb':    s.hizb,
            'statut':  s.statut,
            'date':    str(s.date),
            'score_ia': s.recitations.last().score_ia if s.recitations.exists() else 0,
        } for s in sessions]
        return Response(data)

    def post(self, request):
        data = request.data
        eleve_id = data.get('eleve_id')
        try:
            eleve = Utilisateur.objects.get(pk=eleve_id, role='ELEVE')
        except Utilisateur.DoesNotExist:
            return Response({'error': 'Élève introuvable'}, status=404)

        session = Session.objects.create(
            enseignant=request.user,
            eleve=eleve,
            sourate=data.get('sourate', ''),
            hizb=data.get('hizb', ''),
            duree_minutes=data.get('duree_minutes', 0),
            commentaire=data.get('commentaire', ''),
            statut=data.get('statut', StatutSession.EN_COURS),
        )
        return Response({
            'id':      session.id,
            'eleve':   eleve.nom_complet,
            'sourate': session.sourate,
            'statut':  session.statut,
            'message': 'Session enregistrée avec succès !',
        }, status=201)


class ProgressionEleveView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, eleve_id):
        try:
            eleve = Utilisateur.objects.get(pk=eleve_id, role='ELEVE')
        except Utilisateur.DoesNotExist:
            return Response({'error': 'Élève introuvable'}, status=404)

        sessions   = Session.objects.filter(eleve=eleve)
        memorises  = sessions.filter(statut='MEMORISE').count()
        en_cours   = sessions.filter(statut='EN_COURS').count()
        badges     = Badge.objects.filter(eleve=eleve)
        recitations = Recitation.objects.filter(eleve=eleve)
        score_moyen = 0
        if recitations.exists():
            score_moyen = sum(r.score_ia for r in recitations) / recitations.count()

        return Response({
            'eleve':         eleve.nom_complet,
            'total_sessions': sessions.count(),
            'memorises':     memorises,
            'en_cours':      en_cours,
            'score_moyen_ia': round(score_moyen, 2),
            'badges':        [{'type': b.type_badge, 'description': b.description}
                              for b in badges],
            'sessions': [{
                'sourate': s.sourate,
                'hizb':    s.hizb,
                'statut':  s.statut,
                'date':    str(s.date),
            } for s in sessions[:10]],
        })


class ClassementMahdaraView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        eleves = Utilisateur.objects.filter(role='ELEVE')
        classement = []
        for eleve in eleves:
            sessions   = Session.objects.filter(eleve=eleve, statut='MEMORISE')
            recitations = Recitation.objects.filter(eleve=eleve)
            score = 0
            if recitations.exists():
                score = sum(r.score_ia for r in recitations) / recitations.count()
            classement.append({
                'eleve':    eleve.nom_complet,
                'memorises': sessions.count(),
                'score_moyen': round(score, 2),
                'badges':   Badge.objects.filter(eleve=eleve).count(),
            })
        classement.sort(key=lambda x: x['memorises'], reverse=True)
        return Response(classement)

class ProgressionParentView(APIView):
    """
    GET /api/memorisation/parent/enfants/
    Voir la progression de tous les enfants pour un Parent
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role != 'PARENT':
            return Response({'error': 'Réservé aux parents'}, status=403)

        # Trouver les enfants du parent
        from apps.finances.models import Paiement
        eleves_ids = Paiement.objects.filter(
            parent=request.user
        ).values_list('eleve_id', flat=True).distinct()

        eleves = Utilisateur.objects.filter(id__in=eleves_ids, role='ELEVE')

        data = []
        for eleve in eleves:
            sessions   = Session.objects.filter(eleve=eleve)
            memorises  = sessions.filter(statut='MEMORISE').count()
            total_hizb = 60  # Coran complet = 60 hizb
            pourcentage = round(memorises / total_hizb * 100, 1)

            # Dernière session
            derniere = sessions.order_by('-date').first()

            # ختمات
            from .models import KhattmaEleve
            khattmat = KhattmaEleve.objects.filter(eleve=eleve)

            data.append({
                'eleve':           eleve.nom_complet,
                'telephone':       eleve.telephone,
                'hizb_memorises':  memorises,
                'pourcentage_coran': pourcentage,
                'barre_progression': '█' * int(pourcentage/10) + '░' * (10 - int(pourcentage/10)),
                'derniere_session': {
                    'sourate': derniere.sourate if derniere else '-',
                    'date':    str(derniere.date) if derniere else '-',
                    'statut':  derniere.statut if derniere else '-',
                } if derniere else None,
                'nb_khattmat':     khattmat.filter(complete=True).count(),
                'sessions_vocales': Recitation.objects.filter(eleve=eleve).count(),
            })

        return Response({
            'parent':  request.user.nom_complet,
            'enfants': data,
        })


class KhattmaView(APIView):
    """
    GET /api/memorisation/eleve/{id}/khattmat/
    Voir les ختمات d'un élève
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, eleve_id):
        from .models import KhattmaEleve
        try:
            eleve = Utilisateur.objects.get(pk=eleve_id, role='ELEVE')
        except Utilisateur.DoesNotExist:
            return Response({'error': 'Élève introuvable'}, status=404)

        khattmat = KhattmaEleve.objects.filter(eleve=eleve)
        recitations = Recitation.objects.filter(eleve=eleve)

        return Response({
            'eleve':           eleve.nom_complet,
            'nb_khattmat':     khattmat.filter(complete=True).count(),
            'sessions_vocales': recitations.count(),
            'khattmat': [{
                'numero':    k.numero_khattma,
                'complete':  k.complete,
                'date_debut': str(k.date_debut),
                'date_fin':   str(k.date_fin) if k.date_fin else '-',
                'nb_sessions_vocales': k.nb_sessions_vocales,
            } for k in khattmat],
        })