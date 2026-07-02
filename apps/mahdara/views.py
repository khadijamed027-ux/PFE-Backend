from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.contrib.auth import get_user_model
from rest_framework import permissions

from .models import Mahdara, MahdaraEnseignant, MahdaraEleve
from .serializers import MahdaraSerializer

Utilisateur = get_user_model()


class MahdaraListCreateView(generics.ListCreateAPIView):
    serializer_class = MahdaraSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Mahdara.objects.filter(actif=True)

    def perform_create(self, serializer):
        serializer.save(gerant=self.request.user)


class MahdaraDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        try:
            mahdara = Mahdara.objects.get(pk=pk)
        except Mahdara.DoesNotExist:
            return Response({'error': 'Mahdara introuvable'}, status=404)

        return Response({
            'id':             mahdara.id,
            'nom':            mahdara.nom,
            'lieu':           mahdara.lieu,
            'reglement':      mahdara.reglement,
            'description':    mahdara.description,
            'frais_mensuel':  str(mahdara.frais_mensuel),
            'gerant':         mahdara.gerant.nom_complet,
            'date_creation':  str(mahdara.date_creation),
            'nb_eleves':      mahdara.eleves.filter(actif=True).count(),
            'nb_enseignants': mahdara.enseignants.filter(actif=True).count(),
        })

    def put(self, request, pk):
        try:
            mahdara = Mahdara.objects.get(pk=pk, gerant=request.user)
        except Mahdara.DoesNotExist:
            return Response({'error': 'Non autorisé'}, status=403)

        for field in ['nom', 'lieu', 'reglement', 'description', 'frais_mensuel']:
            if field in request.data:
                setattr(mahdara, field, request.data[field])

        mahdara.save()
        return Response({'message': 'Mahdara mise à jour', 'nom': mahdara.nom})


class AjouterEleveView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        try:
            mahdara = Mahdara.objects.get(pk=pk)
        except Mahdara.DoesNotExist:
            return Response({'error': 'Mahdara introuvable'}, status=404)

        eleve_id      = request.data.get('eleve_id')
        enseignant_id = request.data.get('enseignant_id')

        try:
            eleve = Utilisateur.objects.get(pk=eleve_id, role='ELEVE')
        except Utilisateur.DoesNotExist:
            return Response({'error': 'Élève introuvable'}, status=404)

        MahdaraEleve.objects.get_or_create(
            mahdara=mahdara,
            eleve=eleve,
            defaults={'enseignant_id': enseignant_id}
        )

        return Response({
            'message': f'{eleve.nom_complet} inscrit dans {mahdara.nom}'
        })


class ListeMahdaraPubliqueView(APIView):
    """GET /api/mahdara/publique/ — قائمة المحاضر للوالدين."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        mahdaras = Mahdara.objects.filter(actif=True)
        data = []
        for m in mahdaras:
            liens = MahdaraEnseignant.objects.filter(
                mahdara=m, actif=True
            ).select_related('enseignant')

            enseignants_list = [
                {'id': l.enseignant.id, 'nom': l.enseignant.nom_complet}
                for l in liens
            ]

            data.append({
                'id':            m.id,
                'nom':           m.nom,
                'lieu':          m.lieu,
                'description':   m.description,
                'frais_mensuel': float(m.frais_mensuel or 0),
                'enseignants':   enseignants_list,
                'enseignant':    enseignants_list[0]['nom']
                                 if enseignants_list else 'غير محدد',
            })
        return Response(data)


class MahdarasEnseignantView(APIView):
    """
    GET /api/mahdara/mes-mahdaras/ — محاضر المعلم
    ✅ يُرجع الحقول التي يقرأها Flutter: id, nom, nb_eleves
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role != 'ENSEIGNANT':
            return Response({'error': 'Réservé aux enseignants'}, status=403)

        mahdaras_liens = MahdaraEnseignant.objects.filter(
            enseignant=request.user, actif=True
        ).select_related('mahdara')

        data = []
        for ml in mahdaras_liens:
            mahdara = ml.mahdara
            nb = MahdaraEleve.objects.filter(mahdara=mahdara).count()
            data.append({
                'id':        mahdara.id,    # ✅ Flutter يقرأ 'id'
                'nom':       mahdara.nom,   # ✅ Flutter يقرأ 'nom'
                'lieu':      mahdara.lieu,
                'nb_eleves': nb,            # ✅ Flutter يقرأ 'nb_eleves'
            })

        return Response(data)


class ElevesParMahdaraView(APIView):
    """GET /api/mahdara/<id>/eleves/ — طلاب محضرة المعلم"""
    permission_classes = [IsAuthenticated]

    def get(self, request, mahdara_id):
        from apps.memorisation.models import Session

        lien = MahdaraEnseignant.objects.filter(
            enseignant=request.user,
            mahdara_id=mahdara_id,
            actif=True
        ).first()

        if not lien and request.user.role != 'GERANT':
            return Response({'error': 'Accès refusé'}, status=403)

        eleves_mahdara = MahdaraEleve.objects.filter(
            mahdara_id=mahdara_id
        ).select_related('eleve')

        data = []
        for me in eleves_mahdara:
            eleve    = me.eleve
            sessions = Session.objects.filter(eleve=eleve)
            last     = sessions.order_by('-date').first()
            data.append({
                'eleve_id':  eleve.id,
                'eleve':     eleve.nom_complet,
                'telephone': eleve.telephone,
                'sourate':   last.sourate if last else '',
                'statut':    last.statut  if last else '',
                'sessions':  sessions.count(),
                'memorises': sessions.filter(statut='MEMORISE').count(),
            })
        return Response(data)