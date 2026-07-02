"""
apps/users/serializers.py
Sérialiseurs — Authentification & Utilisateurs
"""
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken
from django.utils import timezone
from datetime import timedelta
import random
from .models import (Utilisateur, RoleChoices,
                     ProfilGerant, ProfilEnseignant,
                     ProfilParent, ProfilEleve)


class DemandeOTPSerializer(serializers.Serializer):
    """Étape 1 : demander l'envoi d'un OTP par SMS."""
    telephone = serializers.CharField(max_length=20)
    nom       = serializers.CharField(max_length=100, required=False)
    prenom    = serializers.CharField(max_length=100, required=False)
    role      = serializers.ChoiceField(choices=RoleChoices.choices, required=False)

    def validate_telephone(self, value):
        # Normalisation : supprimer espaces et tirets
        return value.replace(' ', '').replace('-', '')


class VerificationOTPSerializer(serializers.Serializer):
    """Étape 2 : vérifier l'OTP et retourner les tokens JWT."""
    
    telephone = serializers.CharField(max_length=20)
    code_otp  = serializers.CharField(max_length=6)

    def validate(self, data):

        telephone = data['telephone']

        # ✅ Nettoyage numéro
        telephone = telephone.replace('+222', '')
        telephone = telephone.replace(' ', '')
        telephone = telephone.replace('-', '')

        try:
            user = Utilisateur.objects.get(
                telephone=telephone
            )

        except Utilisateur.DoesNotExist:
            raise serializers.ValidationError(
                "Numéro de téléphone introuvable."
            )

        # ✅ DEBUG
        print("OTP reçu :", data['code_otp'])
        print("OTP DB   :", user.otp_code)

        if str(user.otp_code) != str(data['code_otp']):
            raise serializers.ValidationError(
                "Code OTP incorrect."
            )

        if user.otp_expiry and timezone.now() > user.otp_expiry:
            raise serializers.ValidationError(
                "Code OTP expiré. Demandez un nouveau code."
            )

        data['user'] = user
        return data

    def get_tokens(self, user):
        refresh = RefreshToken.for_user(user)

        refresh['role'] = user.role
        refresh['nom']  = user.nom_complet

        return {
            'refresh': str(refresh),
            'access':  str(refresh.access_token),
        }

class UtilisateurSerializer(serializers.ModelSerializer):
    nom_complet = serializers.ReadOnlyField()

    class Meta:
        model  = Utilisateur
        fields = ['id', 'telephone', 'nom', 'prenom', 'nom_complet',
                  'role', 'actif', 'date_inscription']
        read_only_fields = ['id', 'date_inscription']


class ProfilEnseignantSerializer(serializers.ModelSerializer):
    utilisateur = UtilisateurSerializer(read_only=True)

    class Meta:
        model  = ProfilEnseignant
        fields = '__all__'


class ProfilParentSerializer(serializers.ModelSerializer):
    utilisateur = UtilisateurSerializer(read_only=True)

    class Meta:
        model  = ProfilParent
        fields = '__all__'


class ProfilEleveSerializer(serializers.ModelSerializer):
    utilisateur = UtilisateurSerializer(read_only=True)

    class Meta:
        model  = ProfilEleve
        fields = '__all__'


class InscriptionSerializer(serializers.Serializer):
    """Inscription complète d'un nouvel utilisateur."""
    telephone = serializers.CharField(max_length=20)
    nom       = serializers.CharField(max_length=100)
    prenom    = serializers.CharField(max_length=100)
    role      = serializers.ChoiceField(choices=RoleChoices.choices)
    telephone_parent = serializers.CharField(
        required=False,
        allow_blank=True
    )

    def validate_telephone(self, value):
        value = value.replace(' ', '').replace('-', '')
        if Utilisateur.objects.filter(telephone=value).exists():
            raise serializers.ValidationError("Ce numéro est déjà enregistré.")
        return value

    def create(self, validated_data):
        role = validated_data['role']
        user = Utilisateur.objects.create_user(
            telephone = validated_data['telephone'],
            nom       = validated_data['nom'],
            prenom    = validated_data['prenom'],
            role      = role,
            password  = None,
        )
        # Créer le profil selon le rôle
        if role == RoleChoices.GERANT:
            ProfilGerant.objects.create(utilisateur=user)
        elif role == RoleChoices.ENSEIGNANT:
            ProfilEnseignant.objects.create(utilisateur=user)
        elif role == RoleChoices.PARENT:
            ProfilParent.objects.create(utilisateur=user)
        elif role == RoleChoices.ELEVE:
            profil = ProfilEleve.objects.create(
            utilisateur=user,
            telephone_parent=validated_data.get(
                'telephone_parent',
                ''
            )
        )

        # ✅ Liaison automatique parent ↔ élève
        telephone_parent = validated_data.get(
            'telephone_parent',
            ''
        )

        if telephone_parent:

            parent = Utilisateur.objects.filter(
                telephone=telephone_parent,
                role=RoleChoices.PARENT
            ).first()

            if parent:
                from .models import LienParentEleve

                LienParentEleve.objects.get_or_create(
                    parent=parent,
                    eleve=user,
                    defaults={
                        'niveau': 'مبتدئ',
                        'hizb_debut': 1,
                    }
                )

        # Générer OTP
        otp = str(random.randint(100000, 999999))
        user.otp_code   = otp
        user.otp_expiry = timezone.now() + timedelta(minutes=30)
        user.save()

        return user, otp
