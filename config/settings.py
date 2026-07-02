"""
Django Settings — Système Mahdara v2.0
Projet PFE · Mauritanie 2026
"""

from pathlib import Path
from decouple import config
from datetime import timedelta


BASE_DIR = Path(__file__).resolve().parent.parent

# ── Sécurité ──────────────────────────────────────────────────────────────────
SECRET_KEY = config('SECRET_KEY', default='django-insecure-change-me-in-production')
DEBUG      = config('DEBUG', default=True, cast=bool)
ALLOWED_HOSTS = [
    'localhost',
    '127.0.0.1',
    '.ngrok-free.app',
    '.ngrok-free.dev',
    'legend-await-overthrow.ngrok-free.dev',
    '.onrender.com',
]

# ── Applications ──────────────────────────────────────────────────────────────
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Third-party
    'rest_framework',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',
    'corsheaders',
    'django_filters',
    'drf_yasg',
    

    'django_celery_beat',      # ← ajouter
    'django_celery_results',   # ← ajouter

    # Apps Mahdara
    'apps.users',
    'apps.mahdara',
    'apps.memorisation',
    'apps.recitation',
    'apps.messagerie',
    'apps.finances',
    'apps.notifications',
    'apps.rapports',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

# CORS — géré manuellement pour ASGI
CORS_ALLOW_ALL_ORIGINS = True
CORS_ALLOW_HEADERS = [
    'accept',
    'authorization',
    'content-type',
    'ngrok-skip-browser-warning',
]

ROOT_URLCONF    = 'config.urls'
WSGI_APPLICATION = 'config.wsgi.application'

TEMPLATES = [{
    'BACKEND': 'django.template.backends.django.DjangoTemplates',
    'DIRS': [BASE_DIR / 'templates'],
    'APP_DIRS': True,
    'OPTIONS': {
        'context_processors': [
            'django.template.context_processors.debug',
            'django.template.context_processors.request',
            'django.contrib.auth.context_processors.auth',
            'django.contrib.messages.context_processors.messages',
        ],
    },
}]

# ── Base de données PostgreSQL ─────────────────────────────────────────────────
DATABASES = {
    'default': {
        'ENGINE':   'django.db.backends.postgresql',
        'NAME':     config('DB_NAME',     default='mahdara_db'),
        'USER':     config('DB_USER',     default='mahdara_user'),
        'PASSWORD': config('DB_PASSWORD', default='mahdara_pass'),
        'HOST':     config('DB_HOST',     default='localhost'),
        'PORT':     config('DB_PORT',     default='5432'),
        'OPTIONS':  {'client_encoding': 'UTF8'},
    }
}

# ── Modèle utilisateur custom ──────────────────────────────────────────────────
AUTH_USER_MODEL = 'users.Utilisateur'

# ── Django REST Framework ──────────────────────────────────────────────────────
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend',
        'rest_framework.filters.SearchFilter',
        'rest_framework.filters.OrderingFilter',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
}

# ── JWT Configuration ──────────────────────────────────────────────────────────
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME':  timedelta(hours=2),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=30),
    'ROTATE_REFRESH_TOKENS':  True,
    'BLACKLIST_AFTER_ROTATION': True,
    'AUTH_HEADER_TYPES': ('Bearer',),
    'UPDATE_LAST_LOGIN': True,
}

# ── CORS ───────────────────────────────────────────────────────────────────────
CORS_ALLOW_ALL_ORIGINS = DEBUG
CORS_ALLOWED_ORIGINS = config(
    'CORS_ORIGINS',
    default='http://localhost:3000,http://localhost:8080'
).split(',')

# ── Celery (tâches asynchrones) ────────────────────────────────────────────────
CELERY_BROKER_URL        = config('REDIS_URL', default='redis://localhost:6379/0')
CELERY_RESULT_BACKEND    = config('REDIS_URL', default='redis://localhost:6379/0')
CELERY_TASK_ALWAYS_EAGER = config('CELERY_EAGER', default=False, cast=bool)
CELERY_TASK_EAGER_PROPAGATES = True
CELERY_ACCEPT_CONTENT    = ['json']
CELERY_TASK_SERIALIZER   = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE          = 'Africa/Nouakchott'

# ── Firebase (OTP + Notifications) ────────────────────────────────────────────
FIREBASE_CREDENTIALS_PATH = config(
    'FIREBASE_CREDENTIALS_PATH',
    default=str(BASE_DIR / 'firebase-credentials.json')
)

# ── Google Speech-to-Text ──────────────────────────────────────────────────────
GOOGLE_APPLICATION_CREDENTIALS = config(
    'GOOGLE_APPLICATION_CREDENTIALS',
    default=str(BASE_DIR / 'google-credentials.json')
)

# ── AWS S3 (stockage fichiers) ─────────────────────────────────────────────────
AWS_ACCESS_KEY_ID      = config('AWS_ACCESS_KEY_ID',      default='')
AWS_SECRET_ACCESS_KEY  = config('AWS_SECRET_ACCESS_KEY',  default='')
AWS_STORAGE_BUCKET_NAME = config('AWS_BUCKET',            default='mahdara-files')
AWS_S3_REGION_NAME     = config('AWS_REGION',             default='eu-west-1')
AWS_S3_FILE_OVERWRITE  = False

# ── Bankily / Masrvi (Mobile Money) ───────────────────────────────────────────
BANKILY_API_URL = config('BANKILY_API_URL', default='https://api.bankily.mr')
BANKILY_API_KEY = config('BANKILY_API_KEY', default='')
MASRVI_API_URL  = config('MASRVI_API_URL',  default='https://api.masrvi.mr')
MASRVI_API_KEY  = config('MASRVI_API_KEY',  default='')

# ── Fichiers statiques & médias ────────────────────────────────────────────────
STATIC_URL  = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'
MEDIA_URL   = '/media/'
MEDIA_ROOT  = BASE_DIR / 'media'

# ── Internationalisation ───────────────────────────────────────────────────────
LANGUAGE_CODE = 'fr-fr'
TIME_ZONE     = 'Africa/Nouakchott'
USE_I18N      = True
USE_TZ        = True

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ── Swagger ────────────────────────────────────────────────────────────────────
SWAGGER_SETTINGS = {
    'SECURITY_DEFINITIONS': {
        'Bearer': {
            'type': 'apiKey',
            'name': 'Authorization',
            'in':   'header',
            'description': 'Entrez: Bearer <votre_token_JWT>'
        }
    },
    'USE_SESSION_AUTH': False,
    'JSON_EDITOR': True,
    'SUPPORTED_SUBMIT_METHODS': ['get', 'post', 'put', 'delete', 'patch'],
    'OPERATIONS_SORTER': 'alpha',
    'TAGS_SORTER': 'alpha',
    'DOC_EXPANSION': 'list',
    'DEFAULT_MODEL_RENDERING': 'example',
    'SHOW_REQUEST_HEADERS': True,
    'VALIDATOR_URL': None,
    'apis': [
        {'url': 'http://127.0.0.1:8000/api/', 'description': 'API Mahdara'},
    ],
}

REDOC_SETTINGS = {
    'LAZY_RENDERING': False,
    'HIDE_HOSTNAME': False,
    'EXPAND_RESPONSES': 'all',
}
LANGUAGES = [
    ('ar', 'العربية'),
    ('fr', 'Français'),
]
LANGUAGE_CODE = 'ar'

# ── Channels + Redis ──────────────────────────────────────────────────────────
INSTALLED_APPS += ['channels']

ASGI_APPLICATION = 'config.asgi.application'

CHANNEL_LAYERS = {
    'default': {
        'BACKEND': 'channels.layers.InMemoryChannelLayer',
    },
}


# ── Logging propre ────────────────────────────────────────────────────────────
LOGGING = {
    'version':            1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {message}',
            'style':  '{',
        },
        'simple': {
            'format': '{levelname} {message}',
            'style':  '{',
        },
    },
    'handlers': {
        'console': {
            'class':     'logging.StreamHandler',
            'formatter': 'verbose',
        },
        'file': {
            'class':     'logging.FileHandler',
            'filename':  BASE_DIR / 'logs' / 'mahdara.log',
            'formatter': 'verbose',
            'encoding':  'utf-8',
        },
    },
    'loggers': {
        'django':          {'handlers': ['console', 'file'], 'level': 'INFO'},
        'apps.recitation': {'handlers': ['console', 'file'], 'level': 'DEBUG'},
        'apps.users':      {'handlers': ['console', 'file'], 'level': 'DEBUG'},
        'channels':        {'handlers': ['console'],          'level': 'INFO'},
    },
    
}
# ══════════════════════════════════════════════════════
# ⬇️ أضف هذا في نهاية config/settings.py
# إعدادات SMS — خدمة Chinguisoft
# ══════════════════════════════════════════════════════

# 🔴 الآن (قبل الدفع): False → الرمز يُطبع في الـ terminal فقط (مجاني)
# 🟢 بعد الدفع: غيّره إلى True → SMS حقيقي يُرسل تلقائياً
CHINGUISOFT_ENABLED = config('CHINGUISOFT_ENABLED', default=False, cast=bool)

# المفاتيح من حساب Chinguisoft (صفحة SMS → تطبيقك)
# املأها بعد إنشاء التطبيق على chinguisoft.com
CHINGUISOFT_VALIDATION_KEY = config('CHINGUISOFT_VALIDATION_KEY', default='')
CHINGUISOFT_TOKEN          = config('CHINGUISOFT_TOKEN',          default='')

# هل يظهر الرمز في رد الـ API؟
# 🔴 الآن: True (مفيد للاختبار — يظهر otp_dev في التطبيق)
# 🟢 بعد الدفع: False (الرمز يصل عبر SMS فقط — أكثر أماناً)
OTP_SHOW_IN_RESPONSE = config('OTP_SHOW_IN_RESPONSE', default=True, cast=bool)