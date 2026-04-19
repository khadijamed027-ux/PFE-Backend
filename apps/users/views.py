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
            return Response({
                'message': f'OTP envoyé au {user.telephone}',
                'telephone': user.telephone,
                'otp_dev': otp,
            }, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class DemanderOTPView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        telephone = request.data.get('telephone')
        try:
            user = Utilisateur.objects.get(telephone=telephone)
        except Utilisateur.DoesNotExist:
            return Response({'error': 'Numéro non trouvé'}, status=404)
        otp = str(random.randint(100000, 999999))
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
    def get(self, request):
        return Response(UtilisateurSerializer(request.user).data)


class ListeUtilisateursView(generics.ListAPIView):
    serializer_class = UtilisateurSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        role = self.request.query_params.get('role')
        qs = Utilisateur.objects.all()
        if role:
            qs = qs.filter(role=role)
        return qs


class ValiderEnseignantView(APIView):
    def post(self, request, pk):
        try:
            enseignant = Utilisateur.objects.get(pk=pk, role=RoleChoices.ENSEIGNANT)
        except Utilisateur.DoesNotExist:
            return Response({'error': 'Enseignant introuvable'}, status=404)
        action = request.data.get('action')
        if action == 'valider':
            enseignant.actif = True
            enseignant.save()
            return Response({'message': 'Enseignant validé'})
        elif action == 'rejeter':
            enseignant.actif = False
            enseignant.save()
            return Response({'message': 'Enseignant rejeté'})
        return Response({'error': 'Action invalide'}, status=400)