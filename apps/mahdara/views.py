from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import Mahdara, MahdaraEnseignant, MahdaraEleve
from django.contrib.auth import get_user_model

Utilisateur = get_user_model()


class MahdaraListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Mahdara.objects.filter(actif=True)

    def post(self, request):
        data = request.data
        mahdara = Mahdara.objects.create(
            gerant=request.user,
            nom=data.get('nom'),
            lieu=data.get('lieu', ''),
            reglement=data.get('reglement', ''),
            description=data.get('description', ''),
            frais_mensuel=data.get('frais_mensuel', 0),
        )
        return Response({
            'id':           mahdara.id,
            'nom':          mahdara.nom,
            'lieu':         mahdara.lieu,
            'frais_mensuel': str(mahdara.frais_mensuel),
            'date_creation': str(mahdara.date_creation),
            'message':      'Mahdara créée avec succès !',
        }, status=201)

    def get(self, request):
        mahdaras = Mahdara.objects.filter(actif=True)
        data = [{
            'id':    m.id,
            'nom':   m.nom,
            'lieu':  m.lieu,
            'gerant': m.gerant.nom_complet,
            'frais_mensuel': str(m.frais_mensuel),
        } for m in mahdaras]
        return Response(data)


class MahdaraDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        try:
            mahdara = Mahdara.objects.get(pk=pk)
        except Mahdara.DoesNotExist:
            return Response({'error': 'Mahdara introuvable'}, status=404)
        return Response({
            'id':           mahdara.id,
            'nom':          mahdara.nom,
            'lieu':         mahdara.lieu,
            'reglement':    mahdara.reglement,
            'description':  mahdara.description,
            'frais_mensuel': str(mahdara.frais_mensuel),
            'gerant':       mahdara.gerant.nom_complet,
            'date_creation': str(mahdara.date_creation),
            'nb_eleves':    mahdara.eleves.filter(actif=True).count(),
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
        eleve_id = request.data.get('eleve_id')
        enseignant_id = request.data.get('enseignant_id')
        try:
            eleve = Utilisateur.objects.get(pk=eleve_id, role='ELEVE')
        except Utilisateur.DoesNotExist:
            return Response({'error': 'Élève introuvable'}, status=404)
        MahdaraEleve.objects.get_or_create(
            mahdara=mahdara, eleve=eleve,
            defaults={'enseignant_id': enseignant_id}
        )
        return Response({'message': f'{eleve.nom_complet} inscrit dans {mahdara.nom}'})