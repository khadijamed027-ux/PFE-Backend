from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.contrib.auth import get_user_model
from rest_framework import permissions

from .models import Mahdara, MahdaraEnseignant, MahdaraEleve
from .serializers import MahdaraSerializer

Utilisateur = get_user_model()


# =========================
# Mahdara LIST + CREATE
# =========================
class MahdaraListCreateView(generics.ListCreateAPIView):
    serializer_class = MahdaraSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Mahdara.objects.filter(actif=True)

    def perform_create(self, serializer):
        serializer.save(gerant=self.request.user)


# =========================
# Mahdara DETAIL
# =========================
class MahdaraDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        try:
            mahdara = Mahdara.objects.get(pk=pk)
        except Mahdara.DoesNotExist:
            return Response({'error': 'Mahdara introuvable'}, status=404)

        return Response({
            'id': mahdara.id,
            'nom': mahdara.nom,
            'lieu': mahdara.lieu,
            'reglement': mahdara.reglement,
            'description': mahdara.description,
            'frais_mensuel': str(mahdara.frais_mensuel),
            'gerant': mahdara.gerant.nom_complet,
            'date_creation': str(mahdara.date_creation),
            'nb_eleves': mahdara.eleves.filter(actif=True).count(),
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


# =========================
# AJOUT ELEVE
# =========================
class AjouterEleveView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        try:
            mahdara = Mahdara.objects.get(pk=pk)
        except Mahdara.DoesNotExist:
            return Response({'error': 'Mahdara introuvable'}, status=404)

        eleve_id = request.data.get('eleve_id')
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
    """GET /api/mahdara/publique/ — Liste mahdara pour les parents."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        from .models import Mahdara
        mahdaras = Mahdara.objects.all()
        data = []
        for m in mahdaras:
            data.append({
                'id':            m.id,
                'nom':           m.nom,
                'adresse':       getattr(m, 'adresse', ''),
                'frais_mensuel': float(getattr(m, 'frais_mensuel', 0) or 0),
                'enseignant':    m.enseignant.nom_complet if hasattr(m, 'enseignant') and m.enseignant else 'غير محدد',
                'nb_eleves':     getattr(m, 'eleves', m.__class__.objects).filter(
                    id=m.id).count() if hasattr(m, 'eleves') else 0,
            })
        return Response(data)        


class ListeMahdaraPubliqueView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from .models import Mahdara, MahdaraEnseignant
        mahdaras = Mahdara.objects.filter(actif=True)
        data = []
        for m in mahdaras:
            liens = MahdaraEnseignant.objects.filter(
                mahdara=m, actif=True
            ).select_related('enseignant')

            enseignants_list = [
                {
                    'id':  l.enseignant.id,
                    'nom': l.enseignant.nom_complet,
                }
                for l in liens
            ]

            data.append({
                'id':            m.id,
                'nom':           m.nom,
                'lieu':          m.lieu,
                'description':   m.description,
                'frais_mensuel': float(m.frais_mensuel or 0),
                'enseignants':   enseignants_list,
                # Premier enseignant pour affichage rapide
                'enseignant':    enseignants_list[0]['nom']
                                 if enseignants_list else 'غير محدد',
            })
        return Response(data)       