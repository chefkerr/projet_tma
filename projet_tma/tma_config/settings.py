"""
Django settings for tma_config project.

Fonctionne à l'identique en local et sur Vercel : tout ce qui change entre
les deux vient des variables d'environnement (fichier .env en local,
"Environment Variables" du projet Vercel en production).
"""
import os
import sys
import urllib.parse
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------------
# Pipeline RAG : dossier FRÈRE de ce projet Django (rag_pipeline_updates/).
# Surchargeable par la variable d'environnement RAG_PIPELINE_DIR.
# ---------------------------------------------------------------------------
RAG_PIPELINE_DIR = Path(
    os.environ.get("RAG_PIPELINE_DIR", str(BASE_DIR / "rag_pipeline_updates" if (BASE_DIR / "rag_pipeline_updates").exists() else BASE_DIR.parent / "rag_pipeline_updates"))
).resolve()
if str(RAG_PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(RAG_PIPELINE_DIR))

# Fichiers .env locaux (absents sur Vercel, où les variables sont définies
# dans le tableau de bord). Les variables déjà définies ne sont pas écrasées.
load_dotenv(BASE_DIR / ".env")
load_dotenv(RAG_PIPELINE_DIR / ".env")

# ---------------------------------------------------------------------------
# Sécurité
# ---------------------------------------------------------------------------
DEBUG = os.environ.get("DJANGO_DEBUG", "True") == "True"

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "dev-only-cle-non-secrete"   # seulement en local
    else:
        raise RuntimeError("DJANGO_SECRET_KEY doit être définie en production.")

# ".vercel.app" autorise tous les sous-domaines Vercel (prévisualisations incluses)
ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,.vercel.app").split(",")
    if h.strip()
]
CSRF_TRUSTED_ORIGINS = [
    f"https://*{h}" if h.startswith(".") else f"https://{h}"
    for h in ALLOWED_HOSTS
    if h not in ("localhost", "127.0.0.1")
]

# Derrière le proxy HTTPS de Vercel
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# ---------------------------------------------------------------------------
# Applications
# ---------------------------------------------------------------------------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework.authtoken",
    "corsheaders",
    "diagnostics",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

# Frontend autorisé à appeler l'API : Vite en local + l'URL Vercel du frontend
# (variable FRONTEND_URL, ex. https://tma-frontend.vercel.app ; plusieurs
# URL possibles séparées par des virgules).
CORS_ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
] + [u.strip().rstrip("/") for u in os.environ.get("FRONTEND_URL", "").split(",") if u.strip()]

ROOT_URLCONF = "tma_config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "tma_config.wsgi.application"

# ---------------------------------------------------------------------------
# Base de données : PostgreSQL (Neon) si DATABASE_URL est définie,
# sinon SQLite local. Sur Vercel, DATABASE_URL est OBLIGATOIRE (disque en
# lecture seule).
# ---------------------------------------------------------------------------
if os.environ.get("DATABASE_URL"):
    _db = urllib.parse.urlparse(os.environ["DATABASE_URL"])
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": _db.path.lstrip("/"),
            "USER": urllib.parse.unquote(_db.username or ""),
            "PASSWORD": urllib.parse.unquote(_db.password or ""),
            "HOST": _db.hostname,
            "PORT": _db.port or 5432,
            # Reprend les options de l'URL (sslmode=require, channel_binding...)
            "OPTIONS": {k: v[0] for k, v in urllib.parse.parse_qs(_db.query).items()},
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_PASSWORD_VALIDATORS = []

LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "Africa/Casablanca"
USE_I18N = True
USE_TZ = True

# Vercel exécute collectstatic automatiquement (STATIC_ROOT défini) et sert
# les fichiers (ex. CSS de l'admin) depuis son CDN.
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Authentification API : par token (simple, adapté à une SPA React).
# ---------------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.TokenAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
}
