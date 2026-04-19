"""
========================================================
 GUIDE COMPLET — Système Mahdara v2.0
 Backend Django · Jours 1 à 60
========================================================
"""

# ══════════════════════════════════════════════════════
# ÉTAPE 1 — Installation (Jour 1)
# ══════════════════════════════════════════════════════

"""
# 1. Créer l'environnement virtuel
python -m venv venv
source venv/bin/activate          # Linux/Mac
venv\\Scripts\\activate            # Windows

# 2. Installer les dépendances
pip install -r requirements.txt

# 3. Créer le projet Django
django-admin startproject config .

# 4. Créer toutes les apps
python manage.py startapp users
python manage.py startapp mahdara
python manage.py startapp memorisation
python manage.py startapp recitation
python manage.py startapp messagerie
python manage.py startapp finances
python manage.py startapp notifications
python manage.py startapp rapports

# Déplacer dans le dossier apps/
mkdir apps
mv users mahdara memorisation recitation messagerie finances notifications rapports apps/
touch apps/__init__.py
"""

# ══════════════════════════════════════════════════════
# ÉTAPE 2 — Fichier .env (Jour 1)
# ══════════════════════════════════════════════════════

ENV_CONTENT = """
# ── Django ────────────────────────────────────────────
SECRET_KEY=votre-cle-secrete-tres-longue-et-aleatoire
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

# ── PostgreSQL ────────────────────────────────────────
DB_NAME=mahdara_db
DB_USER=mahdara_user
DB_PASSWORD=mahdara_pass_2026
DB_HOST=localhost
DB_PORT=5432

# ── Redis (Celery) ────────────────────────────────────
REDIS_URL=redis://localhost:6379/0

# ── Firebase (OTP + Notifications) ───────────────────
FIREBASE_CREDENTIALS_PATH=firebase-credentials.json

# ── Google Speech-to-Text ─────────────────────────────
GOOGLE_APPLICATION_CREDENTIALS=google-credentials.json

# ── AWS S3 ────────────────────────────────────────────
AWS_ACCESS_KEY_ID=votre-access-key
AWS_SECRET_ACCESS_KEY=votre-secret-key
AWS_BUCKET=mahdara-files
AWS_REGION=eu-west-1

# ── Mobile Money ──────────────────────────────────────
BANKILY_API_URL=https://api.bankily.mr
BANKILY_API_KEY=votre-cle-bankily
MASRVI_API_URL=https://api.masrvi.mr
MASRVI_API_KEY=votre-cle-masrvi

# ── CORS ──────────────────────────────────────────────
CORS_ORIGINS=http://localhost:3000,http://localhost:8080
"""

# ══════════════════════════════════════════════════════
# ÉTAPE 3 — PostgreSQL (Jour 2)
# ══════════════════════════════════════════════════════

SQL_SETUP = """
-- Exécuter dans psql en tant que superuser
CREATE DATABASE mahdara_db
  WITH ENCODING='UTF8'
  LC_COLLATE='fr_FR.UTF-8'
  LC_CTYPE='fr_FR.UTF-8'
  TEMPLATE=template0;

CREATE USER mahdara_user WITH PASSWORD 'mahdara_pass_2026';
GRANT ALL PRIVILEGES ON DATABASE mahdara_db TO mahdara_user;
ALTER USER mahdara_user CREATEDB;  -- pour les tests
"""

# ══════════════════════════════════════════════════════
# ÉTAPE 4 — Migrations (Jour 3)
# ══════════════════════════════════════════════════════

"""
# Générer et appliquer les migrations
python manage.py makemigrations users
python manage.py makemigrations mahdara
python manage.py makemigrations memorisation
python manage.py makemigrations recitation
python manage.py makemigrations messagerie
python manage.py makemigrations finances
python manage.py makemigrations notifications
python manage.py makemigrations rapports
python manage.py migrate

# Créer le superuser (Gérant admin)
python manage.py createsuperuser
"""

# ══════════════════════════════════════════════════════
# ÉTAPE 5 — Lancer le projet (Jour 3)
# ══════════════════════════════════════════════════════

"""
# Terminal 1 — Serveur Django
python manage.py runserver

# Terminal 2 — Worker Celery
celery -A config worker --loglevel=info

# Terminal 3 — Celery Beat (tâches planifiées)
celery -A config beat --loglevel=info --scheduler django_celery_beat.schedulers:DatabaseScheduler

# Terminal 4 — Redis (si pas installé comme service)
redis-server
"""

# ══════════════════════════════════════════════════════
# ENDPOINTS API COMPLETS
# ══════════════════════════════════════════════════════

ENDPOINTS = """
BASE_URL = http://localhost:8000/api

═══════════════════════════════════════════════════════
 AUTHENTIFICATION
═══════════════════════════════════════════════════════
POST   /auth/inscrire/                → Inscription nouvel utilisateur
POST   /auth/otp/demander/            → Demander OTP SMS
POST   /auth/otp/verifier/            → Vérifier OTP → retourne JWT
POST   /token/refresh/                → Rafraîchir token JWT
GET    /auth/profil/                  → Mon profil
PUT    /auth/profil/                  → Modifier mon profil
PUT    /auth/fcm-token/               → Mettre à jour FCM
GET    /auth/utilisateurs/            → Liste utilisateurs (Gérant)
POST   /auth/enseignants/{id}/valider/ → Valider enseignant (Gérant)

═══════════════════════════════════════════════════════
 MAHDARA
═══════════════════════════════════════════════════════
GET    /mahdara/                      → Liste des Mahdaras
POST   /mahdara/                      → Créer Mahdara (Gérant)
GET    /mahdara/{id}/                 → Détail Mahdara
PUT    /mahdara/{id}/                 → Modifier Mahdara
GET    /mahdara/{id}/statistiques/    → Stats globales
POST   /mahdara/{id}/enseignants/     → Ajouter enseignant
POST   /mahdara/{id}/eleves/          → Inscrire élève

═══════════════════════════════════════════════════════
 MÉMORISATION
═══════════════════════════════════════════════════════
GET    /memorisation/sessions/        → Liste sessions
POST   /memorisation/sessions/        → Créer session (Enseignant)
GET    /memorisation/sessions/{id}/   → Détail session
GET    /memorisation/eleve/{id}/progression/ → Progression élève
GET    /memorisation/plan/            → Mon plan mémorisation (SM-2)
GET    /memorisation/badges/          → Mes badges
GET    /memorisation/classement/      → Classement Mahdara

═══════════════════════════════════════════════════════
 RÉCITATION IA
═══════════════════════════════════════════════════════
POST   /recitation/soumettre/         → Soumettre récitation audio (Élève)
GET    /recitation/{id}/              → Détail récitation
POST   /recitation/{id}/valider/      → Valider récitation (Enseignant)
GET    /recitation/eleve/{id}/        → Récitations d'un élève

═══════════════════════════════════════════════════════
 TEST CORAN ENSEIGNANT
═══════════════════════════════════════════════════════
GET    /memorisation/test-coran/questions/ → Obtenir questions
POST   /memorisation/test-coran/evaluer/   → Soumettre réponses + score

═══════════════════════════════════════════════════════
 MESSAGERIE
═══════════════════════════════════════════════════════
GET    /messagerie/conversations/     → Mes conversations
POST   /messagerie/messages/          → Envoyer message
GET    /messagerie/messages/{conv_id}/ → Messages d'une conversation
PUT    /messagerie/messages/{id}/lu/  → Marquer comme lu

═══════════════════════════════════════════════════════
 FINANCES
═══════════════════════════════════════════════════════
POST   /finances/paiement/initier/    → Initier paiement Bankily/Masrvi
POST   /finances/paiement/confirmer/  → Confirmer paiement
GET    /finances/paiements/           → Historique paiements
GET    /finances/dashboard/           → Tableau de bord (Gérant)
GET    /finances/exporter-excel/      → Export Excel (Gérant)
GET    /finances/alertes/             → Alertes retards

═══════════════════════════════════════════════════════
 NOTIFICATIONS
═══════════════════════════════════════════════════════
GET    /notifications/                → Mes notifications
PUT    /notifications/{id}/lue/       → Marquer lue
POST   /notifications/send-push/      → Envoyer push FCM (Gérant)

═══════════════════════════════════════════════════════
 RAPPORTS
═══════════════════════════════════════════════════════
GET    /rapports/mensuel/{periode}/   → Rapport mensuel PDF
GET    /rapports/certificat/{badge_id}/ → Certificat PDF
POST   /rapports/generer/             → Générer rapport (Gérant)

═══════════════════════════════════════════════════════
 DOCUMENTATION
═══════════════════════════════════════════════════════
GET    /swagger/                      → Interface Swagger UI
GET    /redoc/                        → Documentation ReDoc
"""

# ══════════════════════════════════════════════════════
# PLANNING JOURS 1-60
# ══════════════════════════════════════════════════════

PLANNING = """
JOURS 1-10 : Mise en place
├── Jour 1  : Créer projet Django, virtualenv, installer requirements.txt
├── Jour 2  : Configurer PostgreSQL, créer la base de données
├── Jour 3  : Copier settings.py, urls.py, faire les migrations, tester
├── Jour 4  : Copier models.py users, créer les profils par rôle
├── Jour 5  : Copier serializers.py + permissions.py
├── Jour 6  : Copier views.py auth (inscription, OTP, JWT)
├── Jour 7  : Tester tous les endpoints auth avec Postman/Swagger
├── Jour 8  : Configurer Firebase (télécharger firebase-credentials.json)
├── Jour 9  : Tester OTP réel + JWT sur mobile
└── Jour 10 : Créer modèles Mahdara + MahdaraEnseignant + MahdaraEleve

JOURS 11-25 : API principales
├── Jour 11 : API CRUD Mahdara (Gérant)
├── Jour 12 : API inscription élève dans Mahdara (Parent)
├── Jour 13 : Modèle Session + API créer session (Enseignant)
├── Jour 14 : API suivi progression par élève
├── Jour 15 : API tableau de bord Enseignant
├── Jour 16 : Modèle TestCoran + questions
├── Jour 17 : API passer test Coran + calcul score automatique
├── Jour 18 : API valider enseignant après test (Gérant)
├── Jour 19 : API statistiques globales (Gérant)
├── Jour 20 : API tableau de bord Parent
├── Jour 21 : API profil Élève + progression Mushaf
├── Jour 22 : API classement Mahdara
├── Jour 23 : API badges + vérification automatique
├── Jour 24 : Tester tous les endpoints Jours 11-23
└── Jour 25 : Corriger les bugs identifiés

JOURS 26-40 : Fonctionnalités avancées
├── Jour 26 : Configurer Google STT (google-credentials.json)
├── Jour 27 : Copier services.py recitation (ServiceRecitationIA)
├── Jour 28 : API soumettre récitation audio + transcription
├── Jour 29 : API calculer score précision
├── Jour 30 : API valider récitation (Enseignant)
├── Jour 31 : Implémenter algorithme SM-2 (PlanMemorisation)
├── Jour 32 : Configurer Celery + Redis
├── Jour 33 : Tâche Celery rappels révision (SM-2)
├── Jour 34 : Modèle Message + API messagerie
├── Jour 35 : API conversations Parent ↔ Enseignant
├── Jour 36 : Configurer Firebase Cloud Messaging (FCM)
├── Jour 37 : API notifications push (FCM)
├── Jour 38 : Notifications automatiques (absences, progrès)
├── Jour 39 : Tester récitation IA + messagerie
└── Jour 40 : Corriger bugs + optimiser requêtes DB

JOURS 41-55 : Finances & automatisations
├── Jour 41 : Copier finances/models.py
├── Jour 42 : API initier paiement Bankily
├── Jour 43 : API initier paiement Masrvi
├── Jour 44 : API confirmer paiement + webhook
├── Jour 45 : Configurer AWS S3 (boto3)
├── Jour 46 : Upload audio récitations sur S3
├── Jour 47 : Copier services.py rapports (ServicePDF)
├── Jour 48 : API génération certificats PDF badges
├── Jour 49 : API génération reçus paiement PDF
├── Jour 50 : API rapport mensuel complet PDF
├── Jour 51 : Tâche Celery rapport mensuel automatique
├── Jour 52 : Tâche Celery alertes retards paiement
├── Jour 53 : API export Excel finances (openpyxl)
├── Jour 54 : Tester toutes les finances
└── Jour 55 : Corriger bugs finances

JOURS 56-60 : Tests & Documentation
├── Jour 56 : Écrire tests unitaires (pytest-django)
├── Jour 57 : Tester tous les endpoints avec Postman
├── Jour 58 : Configurer Swagger UI (drf-yasg)
├── Jour 59 : Documenter tous les endpoints
└── Jour 60 : Déploiement test sur serveur / review finale
"""

if __name__ == '__main__':
    print("=" * 60)
    print(" SYSTÈME MAHDARA v2.0 — Guide Backend")
    print("=" * 60)
    print(PLANNING)
    print("\n" + "=" * 60)
    print(" ENDPOINTS API")
    print("=" * 60)
    print(ENDPOINTS)

    # Créer le fichier .env
    with open('.env', 'w') as f:
        f.write(ENV_CONTENT.strip())
    print("\n✅ Fichier .env créé !")

    # Créer le SQL setup
    with open('setup_database.sql', 'w') as f:
        f.write(SQL_SETUP.strip())
    print("✅ Fichier setup_database.sql créé !")
