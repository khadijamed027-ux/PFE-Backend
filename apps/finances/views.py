from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.contrib.auth import get_user_model
from .models import Paiement, TypePaiement, MoyenPaiement, StatutPaiement
import uuid

Utilisateur = get_user_model()


class InitierPaiementView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        data        = request.data
        eleve_id    = data.get('eleve_id')
        montant     = data.get('montant')
        type_paie   = data.get('type_paiement', TypePaiement.FRAIS_MENSUEL)
        moyen       = data.get('moyen', MoyenPaiement.ESPECES)
        periode     = data.get('periode', '')

        if not eleve_id or not montant:
            return Response({'error': 'eleve_id et montant sont obligatoires'}, status=400)

        try:
            eleve = Utilisateur.objects.get(pk=eleve_id, role='ELEVE')
        except Utilisateur.DoesNotExist:
            return Response({'error': 'Élève introuvable'}, status=404)

        reference = str(uuid.uuid4())[:8].upper()

        # Simulation paiement mobile money
        if moyen in [MoyenPaiement.BANKILY, MoyenPaiement.MASRVI]:
            statut = StatutPaiement.EN_ATTENTE
            msg    = f'Paiement {moyen} initié. Confirmez sur votre téléphone.'
        else:
            statut = StatutPaiement.CONFIRME
            msg    = 'Paiement espèces enregistré.'

        paiement = Paiement.objects.create(
            parent=request.user,
            eleve=eleve,
            type_paiement=type_paie,
            moyen=moyen,
            montant=montant,
            reference_mobile=reference,
            statut=statut,
            periode=periode,
        )

        return Response({
            'paiement_id': paiement.id,
            'reference':   reference,
            'montant':     str(montant),
            'moyen':       moyen,
            'statut':      statut,
            'message':     msg,
        }, status=201)


class HistoriquePaiementsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        if user.role == 'PARENT':
            paiements = Paiement.objects.filter(parent=user)
        elif user.role == 'GERANT':
            paiements = Paiement.objects.all()
        else:
            paiements = Paiement.objects.none()

        data = [{
            'id':        p.id,
            'eleve':     p.eleve.nom_complet,
            'montant':   str(p.montant),
            'type':      p.type_paiement,
            'moyen':     p.moyen,
            'statut':    p.statut,
            'reference': p.reference_mobile,
            'date':      str(p.date_transaction),
            'periode':   p.periode,
        } for p in paiements]

        total = sum(float(p.montant) for p in paiements
                    if p.statut == StatutPaiement.CONFIRME)

        return Response({
            'total_confirme': total,
            'nb_paiements':   len(data),
            'paiements':      data,
        })


class ConfirmerPaiementView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        reference = request.data.get('reference')
        if not reference:
            return Response({'error': 'reference obligatoire'}, status=400)
        try:
            paiement = Paiement.objects.get(reference_mobile=reference)
        except Paiement.DoesNotExist:
            return Response({'error': 'Paiement introuvable'}, status=404)
        paiement.statut = StatutPaiement.CONFIRME
        paiement.save()
        return Response({
            'message':   'Paiement confirmé !',
            'reference': reference,
            'montant':   str(paiement.montant),
            'statut':    paiement.statut,
        })


class DashboardFinancierView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        paiements = Paiement.objects.all()
        confirmes = paiements.filter(statut=StatutPaiement.CONFIRME)
        en_attente = paiements.filter(statut=StatutPaiement.EN_ATTENTE)

        total_confirme = sum(float(p.montant) for p in confirmes)
        total_sadaqa   = sum(float(p.montant) for p in confirmes
                             if p.type_paiement == TypePaiement.SADAQA)

        return Response({
            'total_confirme':  total_confirme,
            'total_sadaqa':    total_sadaqa,
            'nb_confirmes':    confirmes.count(),
            'nb_en_attente':   en_attente.count(),
            'paiements_recents': [{
                'eleve':   p.eleve.nom_complet,
                'montant': str(p.montant),
                'statut':  p.statut,
                'date':    str(p.date_transaction),
            } for p in confirmes[:5]],
        })