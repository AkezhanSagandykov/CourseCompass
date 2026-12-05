"""Django settings for CourseCompass KBTU.

All secrets and environment-specific values come from the .env file (see .env.example).
On Render they come from the service's Environment settings (see render.yaml and DEPLOY.md).
"""
import os
import re
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env_list(name, default=""):
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


def env_bool(name, default="False"):
    return os.getenv(name, default).lower() in ("1", "true", "yes")


DEBUG = env_bool("DEBUG", "True")
SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-insecure-key")
if not DEBUG and SECRET_KEY in ("", "dev-only-insecure-key", "change-me"):
    raise ImproperlyConfigured("Set a long random SECRET_KEY before running with DEBUG=False.")

# Render gives every service its address in RENDER_EXTERNAL_HOSTNAME / RENDER_EXTERNAL_URL
RENDER_HOSTNAME = os.getenv("RENDER_EXTERNAL_HOSTNAME", "")
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1") + ([RENDER_HOSTNAME] if RENDER_HOSTNAME else [])
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS") + ([f"https://{RENDER_HOSTNAME}"] if RENDER_HOSTNAME else [])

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
    "accounts",
    "reviews",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",  # must be before CommonMiddleware
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # serves static files and the built React app
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# On Render: DATABASE_URL (the Neon connection string; it carries ?sslmode=require). Locally: the POSTGRES_* values.
if os.getenv("DATABASE_URL"):
    DATABASES = {
        "default": dj_database_url.parse(
            os.environ["DATABASE_URL"], conn_max_age=60, conn_health_checks=True
        )
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.getenv("POSTGRES_DB", "coursecompass"),
            "USER": os.getenv("POSTGRES_USER", "coursecompass"),
            "PASSWORD": os.getenv("POSTGRES_PASSWORD", "coursecompass"),
            "HOST": os.getenv("POSTGRES_HOST", "localhost"),
            "PORT": os.getenv("POSTGRES_PORT", "5432"),
        }
    }

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Almaty"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": (
            "whitenoise.storage.CompressedManifestStaticFilesStorage"
            if not DEBUG
            else "django.contrib.staticfiles.storage.StaticFilesStorage"
        )
    },
}

# The built React app (npm run build). In production Django serves it: files such as /assets/*.js
# come from here, and every other page that is not /api/ or /admin/ gets its index.html.
FRONTEND_DIST = BASE_DIR.parent / "frontend" / "dist"
WHITENOISE_ROOT = FRONTEND_DIST if FRONTEND_DIST.is_dir() else None
WHITENOISE_INDEX_FILE = False  # "/" goes to the Django view, which sends index.html without caching


def WHITENOISE_IMMUTABLE_FILE_TEST(path, url):
    """Files with a content hash in the name never change, so browsers may keep them for a year."""
    return url.startswith("/assets/") or bool(re.match(r"^.+\.[0-9a-f]{12}\..+$", url))
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.TokenAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
}

# CORS: the React dev server runs on another port, so the API must allow it explicitly.
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:5173")

# Project-specific settings
# Address of the React app, used in verification links. On Render the site and the API share one address.
FRONTEND_URL = os.getenv("FRONTEND_URL") or os.getenv("RENDER_EXTERNAL_URL") or "http://localhost:5173"
ALLOWED_EMAIL_DOMAIN = os.getenv("ALLOWED_EMAIL_DOMAIN", "kbtu.kz").lower()
EMAIL_VERIFICATION_MAX_AGE = 60 * 60 * 48  # verification links work for 48 hours

# Moderation. True: every review waits for a moderator. False: reviews are published at once,
# except those the banned-word filter catches (reviews/data/banned_words.txt) — they always wait.
REVIEWS_REQUIRE_APPROVAL = env_bool("REVIEWS_REQUIRE_APPROVAL", "True")
# A review with this many open reports is hidden until a moderator looks at it
REVIEW_REPORTS_TO_HIDE = int(os.getenv("REVIEW_REPORTS_TO_HIDE", "3"))

EMAIL_BACKEND = os.getenv("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = os.getenv("EMAIL_HOST", "")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", "True")
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "CourseCompass <no-reply@coursecompass.local>")
# Seconds to wait for the mail server, so sign-up does not hang when it does not answer
EMAIL_TIMEOUT = int(os.getenv("EMAIL_TIMEOUT", "10"))
# A new confirmation link can be requested once per this many seconds
VERIFICATION_RESEND_COOLDOWN = 60

# HTTPS behind Render's proxy. SECURE_SSL_REDIRECT can be turned off to test a production build locally over http.
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", "True")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
    SECURE_CONTENT_TYPE_NOSNIFF = True

# Errors and warnings go to the console, which Render shows under Logs
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
}
