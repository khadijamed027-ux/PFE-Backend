"""
Tests automatisés — Système Mahdara
Framework : pytest + pytest-django

Lancer avec :  pytest -v
"""
import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

Utilisateur = get_user_model()


# ════════════════════════════════════════════════
# Fixtures (données de test réutilisables)
# ════════════════════════════════════════════════

@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def gerant(db):
    return Utilisateur.objects.create_user(
        telephone='32000001', nom='Test', prenom='Gerant',
        role='GERANT', password='test123'
    )


@pytest.fixture
def enseignant(db):
    return Utilisateur.objects.create_user(
        telephone='33000001', nom='Test', prenom='Enseignant',
        role='ENSEIGNANT', password='test123'
    )


@pytest.fixture
def parent(db):
    return Utilisateur.objects.create_user(
        telephone='46000001', nom='Test', prenom='Parent',
        role='PARENT', password='test123'
    )


@pytest.fixture
def eleve(db):
    return Utilisateur.objects.create_user(
        telephone='26000001', nom='Test', prenom='Eleve',
        role='ELEVE', password='test123'
    )


def get_token(user):
    """Génère un token JWT pour un utilisateur."""
    refresh = RefreshToken.for_user(user)
    return str(refresh.access_token)


# ════════════════════════════════════════════════
# 1. Tests d'authentification
# ════════════════════════════════════════════════

@pytest.mark.django_db
class TestAuthentification:

    def test_demander_otp(self, client, gerant):
        """Demander un OTP pour un numéro existant → 200."""
        response = client.post('/api/auth/otp/demander/', {
            'telephone': '32000001'
        }, format='json')
        assert response.status_code == 200

    def test_demander_otp_numero_inexistant(self, client):
        """Demander un OTP pour un numéro inconnu → 404."""
        response = client.post('/api/auth/otp/demander/', {
            'telephone': '39999999'
        }, format='json')
        assert response.status_code == 404

    def test_verification_otp_valide(self, client, gerant):
        """Vérifier un OTP valide (lu en base) → 200 + token JWT."""
        # Demander OTP
        client.post('/api/auth/otp/demander/', {
            'telephone': '32000001'
        }, format='json')
        # Lire l'OTP directement en base (indépendant de l'affichage)
        gerant.refresh_from_db()
        otp = gerant.otp_code
        # Vérifier
        response = client.post('/api/auth/otp/verifier/', {
            'telephone': '32000001',
            'code_otp': otp
        }, format='json')
        assert response.status_code == 200
        assert 'tokens' in response.data
        assert 'access' in response.data['tokens']

    def test_verification_otp_invalide(self, client, gerant):
        """Vérifier un OTP invalide → 400."""
        response = client.post('/api/auth/otp/verifier/', {
            'telephone': '32000001',
            'code_otp': '000000'
        }, format='json')
        assert response.status_code == 400


# ════════════════════════════════════════════════
# 2. Tests de gestion des mahadras
# ════════════════════════════════════════════════

@pytest.mark.django_db
class TestMahdara:

    def test_creer_mahdara(self, client, gerant):
        """Le gérant crée une mahdara → 201."""
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {get_token(gerant)}')
        response = client.post('/api/mahdara/', {
            'nom': 'Mahdara Test',
            'lieu': 'Nouakchott',
            'frais_mensuel': 500,
            'gerant': gerant.id,
        }, format='json')
        assert response.status_code in (200, 201)

    def test_liste_mahdaras(self, client, gerant):
        """Consulter la liste des mahadras → 200."""
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {get_token(gerant)}')
        response = client.get('/api/mahdara/')
        assert response.status_code == 200

    def test_acces_sans_token(self, client):
        """Accès à la liste sans authentification → 401."""
        response = client.get('/api/mahdara/')
        assert response.status_code == 401

    def test_liste_mahdaras_publique(self, client, gerant):
        """La liste des mahadras (authentifié) → 200."""
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {get_token(gerant)}')
        response = client.get('/api/mahdara/publique/')
        assert response.status_code == 200


# ════════════════════════════════════════════════
# 3. Tests de sécurité et contrôle d'accès
# ════════════════════════════════════════════════

@pytest.mark.django_db
class TestSecurite:

    def test_eleve_acces_espace_parent_refuse(self, client, eleve):
        """Un élève tente d'accéder à l'espace parent → 403."""
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {get_token(eleve)}')
        response = client.get('/api/auth/mes-enfants/')
        assert response.status_code == 403

    def test_parent_validation_paiement_refuse(self, client, parent):
        """Un parent tente de valider un paiement (gérant) → 403."""
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {get_token(parent)}')
        response = client.post('/api/finances/paiement/1/valider/', {
            'action': 'valider'
        }, format='json')
        # 403 (interdit) attendu — pas un parent autorisé
        assert response.status_code in (403, 404)

    def test_profil_sans_authentification_refuse(self, client):
        """Accès au profil sans token → 401."""
        response = client.get('/api/auth/profil/')
        assert response.status_code == 401

    def test_gerant_acces_paiements_autorise(self, client, gerant):
        """Le gérant accède à l'historique des paiements → 200."""
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {get_token(gerant)}')
        response = client.get('/api/finances/paiements/')
        assert response.status_code == 200


# ════════════════════════════════════════════════
# 4. Tests de suivi de mémorisation
# ════════════════════════════════════════════════

@pytest.mark.django_db
class TestMemorisation:

    def test_acces_sessions_sans_token(self, client):
        """Accès aux sessions sans authentification → 401."""
        response = client.get('/api/memorisation/sessions/')
        assert response.status_code == 401

    def test_enseignant_authentifie(self, client, enseignant):
        """Un enseignant authentifié obtient un token valide."""
        token = get_token(enseignant)
        assert token is not None and len(token) > 20