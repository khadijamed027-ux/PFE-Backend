from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework import permissions
from django.contrib.auth import get_user_model
from django.utils import timezone
from .models import Paiement, TypePaiement, MoyenPaiement, StatutPaiement
from apps.finances.models import Paiement, TypePaiement, MoyenPaiement
from apps.users.models import DemandeInscription, RoleChoices
import uuid

Utilisateur = get_user_model()


class SoumettreCapturePaiementView(APIView):
    """POST /api/finances/paiement/soumettre/"""
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        eleve_id   = request.data.get('eleve_id')
        demande_id = request.data.get('demande_id')
        montant    = request.data.get('montant')
        moyen      = request.data.get('moyen', MoyenPaiement.BANKILY)
        # ✅ default INSCRIPTION — pas FRAIS_MENSUEL
        type_paie  = request.data.get('type_paiement', TypePaiement.INSCRIPTION)
        periode    = request.data.get('periode', '')
        reference  = request.data.get('reference', '')
        capture    = request.FILES.get('capture_paiement')
        note       = request.data.get('note', '')

        if not eleve_id or not montant:
            return Response({'خطأ': 'eleve_id et montant sont obligatoires'},
                            status=400)
        if not capture:
            return Response({'خطأ': 'La capture du paiement est obligatoire'},
                            status=400)

        try:
            eleve = Utilisateur.objects.get(pk=eleve_id, role='ELEVE')
        except Utilisateur.DoesNotExist:
            return Response({'خطأ': 'Élève introuvable'}, status=404)

        demande = None
        if demande_id:
            try:
                demande = DemandeInscription.objects.get(
                    id=demande_id, parent=request.user)
            except DemandeInscription.DoesNotExist:
                pass  # ✅ ne pas bloquer si demande introuvable

        # Vérifier si déjà validé
        deja_valide = Paiement.objects.filter(
            parent=request.user,
            eleve=eleve,
            statut=StatutPaiement.VALIDE
        ).exists()
        if deja_valide:
            return Response({"error": "L'inscription est déjà validée"},
                            status=400)

        # Vérifier si déjà en attente
        existe = Paiement.objects.filter(
            parent=request.user,
            eleve=eleve,
            statut=StatutPaiement.EN_ATTENTE
        ).exists()
        if existe:
            return Response({"error": "Un paiement est déjà en attente"},
                            status=400)

        paiement = Paiement.objects.create(
            parent=request.user,
            eleve=eleve,
            demande_inscription=demande,
            type_paiement=type_paie,
            moyen=moyen,
            montant=montant,
            reference_mobile=reference or str(uuid.uuid4())[:8].upper(),
            capture_paiement=capture,
            statut=StatutPaiement.EN_ATTENTE,
            periode=periode,
            note=note,
        )

        # Notifier le gérant
        gerants = Utilisateur.objects.filter(role='GERANT')
        for gerant in gerants:
            from apps.notifications.views import creer_notification
            from apps.notifications.models import TypeNotif
            creer_notification(
                destinataire=gerant,
                type_notif=TypeNotif.PAIEMENT,
                titre='💰 Nouveau paiement à valider',
                message=(f'{request.user.nom_complet} a soumis un paiement '
                         f'de {montant} MRU pour {eleve.nom_complet}.'),
                data_extra={'paiement_id': paiement.id}
            )

        return Response({
            'paiement_id': paiement.id,
            'statut':      paiement.statut,
            'montant':     str(montant),
            'capture_url': request.build_absolute_uri(
                               paiement.capture_paiement.url)
                           if paiement.capture_paiement else '',
            'message':     'Paiement soumis — en attente de validation.',
            'رسالة':       'تم إرسال الدفع ! في انتظار موافقة المدير.',
        }, status=201)


class ValiderPaiementGerantView(APIView):
    """POST /api/finances/paiement/{id}/valider/"""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if request.user.role != 'GERANT':
            return Response({'خطأ': 'Réservé au Gérant'}, status=403)

        try:
            paiement = Paiement.objects.get(pk=pk)
        except Paiement.DoesNotExist:
            return Response({'خطأ': 'Paiement introuvable'}, status=404)

        action      = request.data.get('action')
        motif_rejet = request.data.get('motif', '')

        if action == 'valider':
            paiement.statut          = StatutPaiement.VALIDE
            paiement.valide_par      = request.user
            paiement.date_validation = timezone.now()
            paiement.save()

            from apps.users.models import LienParentEleve, StatutDemande
            from apps.mahdara.models import MahdaraEleve, MahdaraEnseignant

            # ✅ Chercher le lien parent-élève
            lien = LienParentEleve.objects.filter(
                parent=paiement.parent,
                eleve=paiement.eleve
            ).first()

            if lien:
                # ✅ Toujours activer — sans condition sur le type de paiement
                lien.attente_validation = False
                lien.save()

                # ✅ Lier à la mahdara si pas encore fait
                if lien.mahdara:
                    enseignant_lien = MahdaraEnseignant.objects.filter(
                        mahdara=lien.mahdara, actif=True
                    ).first()
                    enseignant = enseignant_lien.enseignant \
                                 if enseignant_lien else None

                    MahdaraEleve.objects.get_or_create(
                        mahdara=lien.mahdara,
                        eleve=paiement.eleve,
                        defaults={'enseignant': enseignant}
                    )

            # ✅ Toujours activer le compte élève
            paiement.eleve.actif = True
            paiement.eleve.save()

            # ✅ Mettre à jour la demande si elle existe
            if paiement.demande_inscription:
                demande = paiement.demande_inscription
                demande.paiement_valide     = True
                demande.inscription_validee = True
                demande.statut              = StatutDemande.VALIDEE
                demande.save()

            # Notifier le parent
            from apps.notifications.views import creer_notification
            from apps.notifications.models import TypeNotif
            creer_notification(
                destinataire=paiement.parent,
                type_notif=TypeNotif.PAIEMENT,
                titre='✅ تم قبول الدفع',
                message=(f'تم قبول دفعكم وتفعيل '
                         f'{paiement.eleve.nom_complet} في المحظرة.'),
                data_extra={'paiement_id': paiement.id}
            )

            return Response({
                'message':  'Paiement validé avec succès !',
                'رسالة':    'تم قبول الدفع بنجاح !',
                'paiement': paiement.id,
                'statut':   paiement.statut,
                'montant':  str(paiement.montant),
            })

        elif action == 'rejeter':
            paiement.statut          = StatutPaiement.REJETE
            paiement.valide_par      = request.user
            paiement.motif_rejet     = motif_rejet
            paiement.date_validation = timezone.now()
            paiement.save()

            from apps.notifications.views import creer_notification
            from apps.notifications.models import TypeNotif
            creer_notification(
                destinataire=paiement.parent,
                type_notif=TypeNotif.PAIEMENT,
                titre='❌ Paiement rejeté',
                message=(f'Votre paiement de {paiement.montant} MRU '
                         f'a été rejeté. Motif: {motif_rejet}'),
                data_extra={'paiement_id': paiement.id}
            )

            return Response({
                'message': 'Paiement rejeté.',
                'رسالة':   'تم رفض الدفع.',
                'motif':   motif_rejet,
                'statut':  paiement.statut,
            })

        return Response(
            {'خطأ': 'Action invalide. Utilisez "valider" ou "rejeter"'},
            status=400
        )


class ListePaiementsEnAttenteView(APIView):
    """GET /api/finances/paiements/en-attente/"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role == 'GERANT':
            paiements = Paiement.objects.filter(
                statut=StatutPaiement.EN_ATTENTE)
        elif request.user.role == 'PARENT':
            paiements = Paiement.objects.filter(
                parent=request.user,
                statut=StatutPaiement.EN_ATTENTE)
        else:
            paiements = Paiement.objects.none()

        return Response([{
            'id':          p.id,
            'parent':      p.parent.nom_complet,
            'eleve':       p.eleve.nom_complet,
            'montant':     str(p.montant),
            'statut':      p.statut,
            'moyen':       p.moyen,
            'type':        p.type_paiement,
            'type_paiement': p.type_paiement,
            'date':        str(p.date_transaction),
            'date_transaction': str(p.date_transaction),
            'capture_url': request.build_absolute_uri(
                               p.capture_paiement.url)
                           if p.capture_paiement else '',
            'note':        p.note,
            'reference':   p.reference_mobile,
        } for p in paiements])


class HistoriquePaiementsView(APIView):
    """GET /api/finances/paiements/"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        if user.role == 'PARENT':
            paiements = Paiement.objects.filter(parent=user)
        elif user.role == 'GERANT':
            paiements = Paiement.objects.all()
        else:
            paiements = Paiement.objects.none()

        total_valide = sum(
            float(p.montant) for p in paiements
            if p.statut == StatutPaiement.VALIDE
        )

        return Response({
            'total_valide': total_valide,
            'nb_paiements': paiements.count(),
            'paiements': [{
                'id':             p.id,
                'parent':         p.parent.nom_complet,
                'eleve':          p.eleve.nom_complet,
                'montant':        str(p.montant),
                'type':           p.type_paiement,
                'type_paiement':  p.type_paiement,
                'moyen':          p.moyen,
                'statut':         p.statut,
                'reference':      p.reference_mobile,
                'date':           str(p.date_transaction),
                'date_transaction': str(p.date_transaction),
                'capture_url':    request.build_absolute_uri(
                                      p.capture_paiement.url)
                                  if p.capture_paiement else '',
                'valide_par':     p.valide_par.nom_complet
                                  if p.valide_par else '',
            } for p in paiements],
        })


class DashboardFinancierView(APIView):
    """GET /api/finances/dashboard/"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        paiements  = Paiement.objects.all()
        valides    = paiements.filter(statut=StatutPaiement.VALIDE)
        en_attente = paiements.filter(statut=StatutPaiement.EN_ATTENTE)
        rejetes    = paiements.filter(statut=StatutPaiement.REJETE)
        total      = sum(float(p.montant) for p in valides)
        sadaqa     = sum(float(p.montant) for p in valides
                         if p.type_paiement == TypePaiement.SADAQA)

        return Response({
            'total_valide':  total,
            'total_sadaqa':  sadaqa,
            'nb_valides':    valides.count(),
            'nb_en_attente': en_attente.count(),
            'nb_rejetes':    rejetes.count(),
            'recents': [{
                'parent':  p.parent.nom_complet,
                'eleve':   p.eleve.nom_complet,
                'montant': str(p.montant),
                'statut':  p.statut,
                'date':    str(p.date_transaction),
            } for p in valides[:5]],
        })


class CreerPaiementInscriptionView(APIView):
    """POST /api/finances/paiement-inscription/"""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        demande_id = request.data.get('demande_id')

        try:
            demande = DemandeInscription.objects.get(
                id=demande_id, parent=request.user)
        except DemandeInscription.DoesNotExist:
            return Response({'error': 'Demande introuvable'}, status=404)

        paiement = Paiement.objects.create(
            parent=request.user,
            eleve=demande.eleve,
            demande_inscription=demande,
            type_paiement=TypePaiement.INSCRIPTION,
            moyen=request.data.get('moyen', MoyenPaiement.BANKILY),
            montant=request.data.get('montant', 0),
            reference_mobile=request.data.get('reference_mobile', ''),
            statut=StatutPaiement.EN_ATTENTE,
        )

        from apps.users.models import StatutDemande
        demande.statut = StatutDemande.PAIEMENT_EN_ATTENTE
        demande.save()

        return Response({
            'message':     'Paiement créé',
            'paiement_id': paiement.id
        })