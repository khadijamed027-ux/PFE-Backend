"""Tests authentification — Système Mahdara"""
import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

Utilisateur = get_user_model()


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def gerant(db):
    return Utilisateur.objects.create_user(
        telephone='32000001',
        nom='Test', prenom='Gerant',
        role='GERANT', password='test123'
    )


@pytest.fixture
def enseignant(db):
    return Utilisateur.objects.create_user(
        telephone='33000001',
        nom='Test', prenom='Enseignant',
        role='ENSEIGNANT', password='test123'
    )


@pytest.fixture
def parent(db):
    return Utilisateur.objects.create_user(
        telephone='46000001',
        nom='Test', prenom='Parent',
        role='PARENT', password='test123'
    )


@pytest.fixture
def eleve(db):
    return Utilisateur.objects.create_user(
        telephone='26000001',
        nom='Test', prenom='Eleve',
        role='ELEVE', password='test123'
    )


@pytest.mark.django_db
class TestInscription:

    def test_inscription_gerant(self, client):
        response = client.post('/api/auth/inscrire/', {
            'telephone': '32000099',
            'nom': 'Diallo',
            'prenom': 'Mohamed',
            'role': 'GERANT'
        }, format='json')
        assert response.status_code == 201
        assert 'otp_dev' in response.data

    def test_inscription_enseignant(self, client):
        response = client.post('/api/auth/inscrire/', {
            'telephone': '33000099',
            'nom': 'Salem',
            'prenom': 'Ahmed',
            'role': 'ENSEIGNANT'
        }, format='json')
        assert response.status_code == 201

    def test_inscription_telephone_duplique(self, client, gerant):
        response = client.post('/api/auth/inscrire/', {
            'telephone': '32000001',
            'nom': 'Test',
            'prenom': 'Double',
            'role': 'GERANT'
        }, format='json')
        assert response.status_code == 400

    def test_verification_otp(self, client, db):
        # Inscrire
        resp = client.post('/api/auth/inscrire/', {
            'telephone': '32000088',
            'nom': 'Test', 'prenom': 'OTP',
            'role': 'GERANT'
        }, format='json')
        otp = resp.data['otp_dev']

        # Vérifier OTP
        resp2 = client.post('/api/auth/otp/verifier/', {
            'telephone': '32000088',
            'code_otp': otp
        }, format='json')
        assert resp2.status_code == 200
        assert 'tokens' in resp2.data
        assert 'access' in resp2.data['tokens']

    def test_otp_invalide(self, client, gerant):
        response = client.post('/api/auth/otp/verifier/', {
            'telephone': '32000001',
            'code_otp': '000000'
        }, format='json')
        assert response.status_code == 400


@pytest.mark.django_db
class TestMahdara:

    def _get_token(self, client, user):
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(user)
        return str(refresh.access_token)

    def test_creer_mahdara(self, client, gerant):
        token = self._get_token(client, gerant)
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        response = client.post('/api/mahdara/', {
            'nom': 'Mahdara Test',
            'lieu': 'Nouakchott',
            'frais_mensuel': 500
        }, format='json')
        assert response.status_code == 201
        assert response.data['nom'] == 'Mahdara Test'

    def test_liste_mahdaras(self, client, gerant):
        token = self._get_token(client, gerant)
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        response = client.get('/api/mahdara/')
        assert response.status_code == 200

    def test_acces_sans_token(self, client):
        response = client.get('/api/mahdara/')
        assert response.status_code == 401


@pytest.mark.django_db
class TestSession:

    def _get_token(self, client, user):
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(user)
        return str(refresh.access_token)

    def test_creer_session(self, client, enseignant, eleve):
        token = self._get_token(client, enseignant)
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        response = client.post('/api/memorisation/sessions/', {
            'eleve_id': eleve.id,
            'sourate': 'Al-Fatiha',
            'hizb': '1',
            'statut': 'MEMORISE'
        }, format='json')
        assert response.status_code == 201
        assert response.data['sourate'] == 'Al-Fatiha'

    def test_progression_eleve(self, client, enseignant, eleve):
        # Créer session
        token = self._get_token(client, enseignant)
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        client.post('/api/memorisation/sessions/', {
            'eleve_id': eleve.id,
            'sourate': 'Al-Baqara',
            'statut': 'MEMORISE'
        }, format='json')

        # Vérifier progression
        response = client.get(f'/api/memorisation/eleve/{eleve.id}/progression/')
        assert response.status_code == 200
        assert response.data['total_sessions'] >= 1


@pytest.mark.django_db
class TestPaiement:

    def _get_token(self, client, user):
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(user)
        return str(refresh.access_token)

    def test_paiement_especes(self, client, parent, eleve):
        token = self._get_token(client, parent)
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        response = client.post('/api/finances/paiement/initier/', {
            'eleve_id': eleve.id,
            'montant': 500,
            'type_paiement': 'FRAIS',
            'moyen': 'ESPECES',
            'periode': '2026-04'
        }, format='json')
        assert response.status_code == 201
        assert response.data['statut'] == 'CONFIRME'

    def test_paiement_bankily(self, client, parent, eleve):
        token = self._get_token(client, parent)
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        response = client.post('/api/finances/paiement/initier/', {
            'eleve_id': eleve.id,
            'montant': 300,
            'type_paiement': 'FRAIS',
            'moyen': 'BANKILY',
        }, format='json')
        assert response.status_code == 201
        assert response.data['statut'] == 'EN_ATTENTE'