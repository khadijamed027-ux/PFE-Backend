from rest_framework import status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from django.utils import timezone
from datetime import timedelta
import random

from .models import Utilisateur, RoleChoices
from .serializers import (
    VerificationOTPSerializer,
    InscriptionSerializer,
    UtilisateurSerializer
)


class InscrireView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = InscriptionSerializer(data=request.data)

        if serializer.is_valid():
            user, otp = serializer.save()

            response_data = {
                'message': f'OTP envoyé au {user.telephone}',
                'telephone': user.telephone,
                'otp_dev': otp,
            }

            if user.role == RoleChoices.ELEVE:
                user.actif = False
                user.save()

            return Response(response_data, status=201)

        return Response(serializer.errors, status=400)


class DemanderOTPView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        telephone = request.data.get('telephone')

        try:
            user = Utilisateur.objects.get(telephone=telephone)

        except Utilisateur.DoesNotExist:
            return Response({
                'error': 'Numéro non trouvé'
            }, status=404)

        otp = str(random.randint(100000, 999999))

        user.otp_code = otp
        user.otp_expiry = timezone.now() + timedelta(minutes=30)
        user.save()

        return Response({
            'message': 'OTP envoyé',
            'otp_dev': otp
        })


class VerifierOTPView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = VerificationOTPSerializer(data=request.data)

        if serializer.is_valid():
            user = serializer.validated_data['user']

            if user.role == RoleChoices.ELEVE and not user.actif:
                return Response({
                    'error': 'Compte en attente de validation'
                }, status=403)

            user.actif = True
            user.otp_code = None
            user.save()

            tokens = serializer.get_tokens(user)

            return Response({
                'message': 'Authentification réussie',
                'tokens': tokens,
                'user': {
                    'id': user.id,
                    'nom': user.nom_complet,
                    'telephone': user.telephone,
                    'role': user.role,
                }
            })

        return Response(serializer.errors, status=400)


class MonProfilView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        serializer = UtilisateurSerializer(request.user)

        return Response(serializer.data)


class ListeUtilisateursView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        role = request.query_params.get('role')

        if role:
            utilisateurs = Utilisateur.objects.filter(role=role)
        else:
            utilisateurs = Utilisateur.objects.all()

        serializer = UtilisateurSerializer(utilisateurs, many=True)

        return Response(serializer.data)


class ValiderUtilisateurView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):

        if request.user.role != RoleChoices.GERANT:
            return Response({
                'error': 'Réservé au Gérant'
            }, status=403)

        try:
            utilisateur = Utilisateur.objects.get(pk=pk)

        except Utilisateur.DoesNotExist:
            return Response({
                'error': 'Utilisateur introuvable'
            }, status=404)

        action = request.data.get('action')

        if action == 'valider':
            utilisateur.actif = True
            utilisateur.save()

            return Response({
                'message': 'Utilisateur validé'
            })

        elif action == 'rejeter':
            utilisateur.delete()

            return Response({
                'message': 'Utilisateur supprimé'
            })

        return Response({
            'error': 'Action invalide'
        }, status=400)


class ValiderEnseignantView(ValiderUtilisateurView):
    pass

from apps.users.models import LienParentEleve


class LierEnfantView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        if request.user.role != RoleChoices.PARENT:
            return Response({'error': 'Réservé aux parents'}, status=403)

        telephone  = request.data.get('telephone', '').strip()
        niveau     = request.data.get('niveau', 'مبتدئ')
        hizb_debut = request.data.get('hizb_debut', 1)
        mahdara_id = request.data.get('mahdara_id')

        if not telephone:
            return Response({'error': 'telephone requis'}, status=400)

        try:
            eleve = Utilisateur.objects.get(
                telephone=telephone, role=RoleChoices.ELEVE)
        except Utilisateur.DoesNotExist:
            return Response({
                'error': 'Élève non trouvé',
                'رسالة': 'الطالب غير موجود — تأكد من رقم الهاتف'
            }, status=404)

        mahdara = None
        if mahdara_id:
            try:
                from apps.mahdara.models import Mahdara
                mahdara = Mahdara.objects.get(pk=mahdara_id)
            except Exception:
                pass

        lien, created = LienParentEleve.objects.get_or_create(
            parent=request.user,
            eleve=eleve,
            defaults={
                'niveau':     niveau,
                'hizb_debut': hizb_debut,
                'mahdara':    mahdara,
            }
        )

        if not created:
            return Response({
                'رسالة': f'{eleve.nom_complet} مرتبط مسبقاً'
            })

        # Ajouter l'élève à la mahdara
        if mahdara:
            from apps.mahdara.models import MahdaraEleve, MahdaraEnseignant
            enseignant_lien = MahdaraEnseignant.objects.filter(
                mahdara=mahdara, actif=True
            ).first()
            enseignant = enseignant_lien.enseignant if enseignant_lien else None
            MahdaraEleve.objects.get_or_create(
                mahdara=mahdara,
                eleve=eleve,
                defaults={'enseignant': enseignant}
            )

        return Response({
            'رسالة': f'تم ربط {eleve.nom_complet} بنجاح ✅',
            'eleve': {
                'id':        eleve.id,
                'nom':       eleve.nom_complet,
                'telephone': eleve.telephone,
                'niveau':    niveau,
                'hizb':      hizb_debut,
            }
        }, status=201)


class MesEnfantsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        if request.user.role != RoleChoices.PARENT:
            return Response({'error': 'Réservé aux parents'}, status=403)

        from apps.memorisation.models import Session, Presence, RemarqueEnseignant
        from apps.recitation.models import Recitation

        liens   = LienParentEleve.objects.filter(
            parent=request.user, actif=True
        ).select_related('eleve', 'mahdara')

        enfants = []
        for lien in liens:
            eleve     = lien.eleve
            sessions  = Session.objects.filter(eleve=eleve)
            memorises = sessions.filter(statut='MEMORISE').count()
            recitations = Recitation.objects.filter(eleve=eleve)
            score_moy   = 0
            if recitations.exists():
                score_moy = sum(r.score_ia for r in recitations) / recitations.count()

            # Hizb actuel depuis plan
            hizb_actuel = 1
            try:
                from apps.memorisation.models import PlanMemorisation
                plan = PlanMemorisation.objects.get(eleve=eleve)
                hizb_actuel = plan.hizb_actuel
            except Exception:
                pass

            # Présences
            presences    = Presence.objects.filter(eleve=eleve)
            nb_presents  = presences.filter(present=True).count()
            nb_absents   = presences.filter(present=False).count()

            # Dernière remarque
            derniere_remarque = RemarqueEnseignant.objects.filter(
                eleve=eleve
            ).order_by('-date').first()

            # Enseignant
            from apps.mahdara.models import MahdaraEleve
            me = MahdaraEleve.objects.filter(eleve=eleve).first()
            enseignant_nom = me.enseignant.nom_complet if me and me.enseignant else ''

            enfants.append({
                'id':           eleve.id,
                'nom':          eleve.nom_complet,
                'telephone':    eleve.telephone,
                'niveau':       lien.niveau,
                'hizb_debut':   lien.hizb_debut,
                'hizb_actuel':  hizb_actuel,
                'mahdara':      lien.mahdara.nom if lien.mahdara else '',
                'mahdara_id':   lien.mahdara.id if lien.mahdara else None,
                'enseignant':   enseignant_nom,
                'memorises':    memorises,
                'score_moyen':  round(score_moy, 1),
                'pourcentage':  round(memorises / 60 * 100, 1),
                'presences': {
                    'presents': nb_presents,
                    'absents':  nb_absents,
                    'total':    presences.count(),
                },
                'derniere_remarque': {
                    'contenu': derniere_remarque.contenu,
                    'type':    derniere_remarque.type_remarque,
                    'date':    str(derniere_remarque.date.date()),
                } if derniere_remarque else None,
            })

        return Response({
            'parent':     request.user.nom_complet,
            'nb_enfants': len(enfants),
            'enfants':    enfants,
        })


class DetailEnfantView(APIView):
    """GET /api/auth/enfant/{id}/ — Détails complets d'un enfant."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        try:
            eleve = Utilisateur.objects.get(pk=pk, role=RoleChoices.ELEVE)
        except Utilisateur.DoesNotExist:
            return Response({'error': 'Introuvable'}, status=404)

        from apps.memorisation.models import Session, Presence, RemarqueEnseignant
        from apps.recitation.models import Recitation

        sessions    = Session.objects.filter(eleve=eleve)
        recitations = Recitation.objects.filter(eleve=eleve)
        presences   = Presence.objects.filter(eleve=eleve)
        remarques   = RemarqueEnseignant.objects.filter(
            eleve=eleve).order_by('-date')

        score_moy = 0
        if recitations.exists():
            score_moy = sum(r.score_ia for r in recitations) / recitations.count()

        return Response({
            'eleve': {
                'id':        eleve.id,
                'nom':       eleve.nom_complet,
                'telephone': eleve.telephone,
            },
            'memorisation': {
                'memorises':   sessions.filter(statut='MEMORISE').count(),
                'en_cours':    sessions.filter(statut='EN_COURS').count(),
                'score_moyen': round(score_moy, 1),
                'sessions': [{
                    'sourate': s.sourate,
                    'hizb':    s.hizb,
                    'statut':  s.statut,
                    'date':    str(s.date.date()),
                } for s in sessions[:10]],
            },
            'presences': {
                'presents':  presences.filter(present=True).count(),
                'absents':   presences.filter(present=False).count(),
                'detail': [{
                    'date':    str(p.date),
                    'present': p.present,
                    'remarque': p.remarque,
                } for p in presences[:20]],
            },
            'remarques': [{
                'contenu':    r.contenu,
                'type':       r.type_remarque,
                'enseignant': r.enseignant.nom_complet,
                'date':       str(r.date.date()),
            } for r in remarques[:10]],
        })


class MonProfilView(APIView):
    """GET /api/auth/profil/ — Profil de l'utilisateur connecté."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        data = {
            'id':              user.id,
            'nom':             user.nom,
            'prenom':          user.prenom,
            'nom_complet':     user.nom_complet,
            'telephone':       user.telephone,
            'role':            user.role,
            'actif':           user.actif,
            'date_inscription': str(user.date_inscription.date()),
        }

        if user.role == RoleChoices.ELEVE:
            from apps.memorisation.models import Session, PlanMemorisation
            sessions = Session.objects.filter(eleve=user)
            data['stats'] = {
                'memorises': sessions.filter(statut='MEMORISE').count(),
                'sessions':  sessions.count(),
            }
            try:
                plan = PlanMemorisation.objects.get(eleve=user)
                data['hizb_actuel'] = plan.hizb_actuel
            except Exception:
                data['hizb_actuel'] = 1

        elif user.role == RoleChoices.PARENT:
            liens = LienParentEleve.objects.filter(
                parent=user, actif=True)
            data['nb_enfants'] = liens.count()

        return Response(data)

    def put(self, request):
        user = request.user
        user.nom    = request.data.get('nom', user.nom)
        user.prenom = request.data.get('prenom', user.prenom)
        user.save()
        return Response({
            'message':     'Profil mis à jour',
            'nom_complet': user.nom_complet,
        })

class InscrireEnseignantView(APIView):
    """
    POST /api/auth/inscrire-enseignant/
    L'enseignant s'inscrit + fait un test Coran
    Il attend la validation du gérant
    """
    permission_classes = []

    def post(self, request):
        telephone     = request.data.get('telephone', '').strip()
        nom           = request.data.get('nom', '').strip()
        prenom        = request.data.get('prenom', '').strip()
        score_test    = request.data.get('score_test', 0)
        sourate_test  = request.data.get('sourate_test', '')

        if not all([telephone, nom, prenom]):
            return Response({
                'error': 'telephone, nom, prenom requis'
            }, status=400)

        if Utilisateur.objects.filter(telephone=telephone).exists():
            return Response({
                'error':   'Numéro déjà utilisé',
                'رسالة':   'هذا الرقم مسجل مسبقاً'
            }, status=400)

        # Créer le compte — inactif jusqu'à validation gérant
        user = Utilisateur.objects.create(
            telephone = telephone,
            nom       = nom,
            prenom    = prenom,
            role      = RoleChoices.ENSEIGNANT,
            actif     = False,  # ← En attente validation
        )
        user.set_password(telephone)
        user.save()

        # Sauvegarder score test Coran
        from apps.users.models import ProfilEnseignant
        ProfilEnseignant.objects.create(
            utilisateur      = user,
            score_test_coran = score_test,
            specialite       = sourate_test,
            valide_par_gerant= False,
        )

        return Response({
            'message': 'Inscription réussie — en attente de validation',
            'رسالة':   'تم التسجيل بنجاح — في انتظار موافقة المدير',
            'user_id': user.id,
        }, status=201)


        
