from rest_framework import status, generics, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from django.utils import timezone
from datetime import timedelta
import random

from .models import Utilisateur, RoleChoices
from .serializers import (
    DemandeOTPSerializer, VerificationOTPSerializer,
    InscriptionSerializer, UtilisateurSerializer
)


class InscrireView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = InscriptionSerializer(data=request.data)
        if serializer.is_valid():
            user, otp = serializer.save()

            response_data = {
                'message':   f'OTP envoyé au {user.telephone}',
                'telephone': user.telephone,
                'otp_dev':   otp,
            }

            # Si c'est un élève → notifier le Gérant
            if user.role == RoleChoices.ELEVE:
                user.actif = False
                user.save()
                response_data['statut'] = 'EN_ATTENTE_VALIDATION'
                response_data['info']   = 'En attente de validation du Gérant'

                # Notifier tous les gérants
                gerants = Utilisateur.objects.filter(role=RoleChoices.GERANT)
                for gerant in gerants:
                    try:
                        from apps.notifications.views import creer_notification
                        from apps.notifications.models import TypeNotif
                        creer_notification(
                            destinataire=gerant,
                            type_notif=TypeNotif.MESSAGE,
                            titre='🎓 Nouvel élève à valider',
                            message=f'Le parent a inscrit {user.nom_complet}.'
                                    f' En attente de votre validation.',
                            data_extra={'eleve_id': user.id}
                        )
                    except Exception:
                        pass

            return Response(response_data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class DemanderOTPView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        telephone = request.data.get('telephone')
        try:
            user = Utilisateur.objects.get(telephone=telephone)
        except Utilisateur.DoesNotExist:
            return Response({'error': 'Numéro non trouvé'}, status=404)
        otp             = str(random.randint(100000, 999999))
        user.otp_code   = otp
        user.otp_expiry = timezone.now() + timedelta(minutes=30)
        user.save()
        return Response({'message': 'OTP envoyé', 'otp_dev': otp})


class VerifierOTPView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = VerificationOTPSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.validated_data['user']

            # Si élève non validé → bloquer la connexion
            if user.role == RoleChoices.ELEVE and not user.actif:
                return Response({
                    'error': 'Compte en attente de validation du Gérant.',
                    'رسالة': 'الحساب في انتظار موافقة المدير.'
                }, status=403)

            user.actif    = True
            user.otp_code = None
            user.save()
            tokens = serializer.get_tokens(user)
            return Response({
                'message': 'Authentification réussie',
                'tokens':  tokens,
                'user': {
                    'id':        user.id,
                    'nom':       user.nom_complet,
                    'telephone': user.telephone,
                    'role':      user.role,
                }
            })
        return Response(serializer.errors, status=400)


class MonProfilView(APIView):
    def get(self, request):
        return Response(UtilisateurSerializer(request.user).data)


class ListeUtilisateursView(generics.ListAPIView):
    serializer_class   = UtilisateurSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        role = self.request.query_params.get('role')
        qs   = Utilisateur.objects.all()
        if role:
            qs = qs.filter(role=role)
        return qs


class ValiderUtilisateurView(APIView):
    """
    POST /api/auth/utilisateurs/{id}/valider/
    Gérant valide ou rejette un Enseignant OU un Élève
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        # Vérifier que c'est le Gérant
        if request.user.role != RoleChoices.GERANT:
            return Response({
                'error': 'Réservé au Gérant',
                'رسالة': 'هذا الإجراء مخصص للمدير فقط'
            }, status=403)

        try:
            utilisateur = Utilisateur.objects.get(pk=pk)
        except Utilisateur.DoesNotExist:
            return Response({'error': 'Utilisateur introuvable'}, status=404)

        # Vérifier que c'est un Enseignant ou un Élève
        if utilisateur.role not in [RoleChoices.ENSEIGNANT, RoleChoices.ELEVE]:
            return Response({
                'error': 'On peut valider seulement un Enseignant ou un Élève'
            }, status=400)

        action = request.data.get('action')

        if action == 'valider':
            utilisateur.actif = True
            utilisateur.save()

            # Notifier l'utilisateur validé
            try:
                from apps.notifications.views import creer_notification
                from apps.notifications.models import TypeNotif
                creer_notification(
                    destinataire=utilisateur,
                    type_notif=TypeNotif.MESSAGE,
                    titre='✅ Compte validé',
                    message=f'مرحباً {utilisateur.nom_complet} !'
                            f' تم قبول حسابك من طرف المدير.',
                    data_extra={'role': utilisateur.role}
                )
            except Exception:
                pass

            return Response({
                'message': f'{utilisateur.nom_complet} validé avec succès !',
                'رسالة':   f'تم قبول {utilisateur.nom_complet} بنجاح !',
                'role':    utilisateur.role,
                'actif':   utilisateur.actif,
            })

        elif action == 'rejeter':
            nom = utilisateur.nom_complet
            utilisateur.delete()
            return Response({
                'message': f'{nom} rejeté et supprimé.',
                'رسالة':   f'تم رفض {nom} وحذفه.'
            })

        return Response({
            'error': 'Action invalide. Utilisez "valider" ou "rejeter"'
        }, status=400)


# Garder l'ancienne vue pour compatibilité
class ValiderEnseignantView(ValiderUtilisateurView):
    """Alias pour compatibilité — redirige vers ValiderUtilisateurView"""
    pass