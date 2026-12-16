import math
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dynaconf import Dynaconf

BASE_DIR = Path(__file__).resolve().parent.parent

config = Dynaconf(
    settings_files=[
        BASE_DIR / "settings.toml",
        BASE_DIR / ".secrets.toml",
    ],
    envvar_prefix=False,
    environments=False,
    load_dotenv=False,
    ignore_unknown_envvars=True,
)

for environment_name, setting_name in {
    "POSTGRES_DB": "database.name",
    "POSTGRES_USER": "database.user",
    "POSTGRES_PASSWORD": "database.password",
    "POSTGRES_HOST": "database.host",
    "POSTGRES_PORT": "database.port",
    "LM_STUDIO_BASE_URL": "lmstudio.base_url",
    "LM_STUDIO_MODEL": "lmstudio.model",
    "LM_STUDIO_API_KEY": "lmstudio.api_key",
    "LLM_TIMEOUT": "lmstudio.timeout",
}.items():
    if environment_name in os.environ:
        config.set(setting_name, os.environ[environment_name])


def _boolean_setting(name: str, value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.lower() in {"1", "true", "yes"}:
        return True
    if isinstance(value, str) and value.lower() in {"0", "false", "no"}:
        return False
    raise ImproperlyConfigured(f"{name} must be a boolean.")


def _positive_int_setting(name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ImproperlyConfigured(f"{name} must be a positive integer.")
    if value < 1:
        raise ImproperlyConfigured(f"{name} must be at least 1.")
    return value


def _nonnegative_int_setting(name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ImproperlyConfigured(f"{name} must be a non-negative integer.")
    if value < 0:
        raise ImproperlyConfigured(f"{name} must be non-negative.")
    return value


DEBUG = _boolean_setting("DJANGO_DEBUG", config.DJANGO_DEBUG)
SECRET_KEY = config.DJANGO_SECRET_KEY or None
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY must be configured when DJANGO_DEBUG is disabled."
        )
    SECRET_KEY = "development-only-not-for-production"

_allowed_hosts = config.DJANGO_ALLOWED_HOSTS
if isinstance(_allowed_hosts, str):
    ALLOWED_HOSTS = [host.strip() for host in _allowed_hosts.split(",") if host.strip()]
elif isinstance(_allowed_hosts, list) and all(
    isinstance(host, str) for host in _allowed_hosts
):
    ALLOWED_HOSTS = _allowed_hosts
else:
    raise ImproperlyConfigured(
        "DJANGO_ALLOWED_HOSTS must be a string or list of strings."
    )

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "rest_framework",
    "conversations.apps.ConversationsConfig",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": config.database.name,
        "USER": config.database.user,
        "PASSWORD": config.database.password,
        "HOST": config.database.host,
        "PORT": str(config.database.port),
    }
}
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "UNAUTHENTICATED_USER": None,
}

LM_STUDIO_BASE_URL = str(config.lmstudio.base_url or "").strip()
LM_STUDIO_MODEL = str(config.lmstudio.model or "").strip()
LM_STUDIO_API_KEY = str(config.lmstudio.api_key or "").strip() or None

try:
    LLM_TIMEOUT = float(config.lmstudio.timeout)
except (TypeError, ValueError) as exc:
    raise ImproperlyConfigured("LLM_TIMEOUT must be a positive number.") from exc
if not math.isfinite(LLM_TIMEOUT) or LLM_TIMEOUT <= 0:
    raise ImproperlyConfigured("LLM_TIMEOUT must be a positive finite number.")

MAX_AGENT_ITERATIONS = _positive_int_setting(
    "MAX_AGENT_ITERATIONS",
    config.MAX_AGENT_ITERATIONS,
)
CONTEXT_WINDOW_TOKENS = _positive_int_setting(
    "CONTEXT_WINDOW_TOKENS",
    config.CONTEXT_WINDOW_TOKENS,
)
LLM_MAX_OUTPUT_TOKENS = _positive_int_setting(
    "LLM_MAX_OUTPUT_TOKENS",
    config.LLM_MAX_OUTPUT_TOKENS,
)
CONTEXT_SAFETY_MARGIN_TOKENS = _nonnegative_int_setting(
    "CONTEXT_SAFETY_MARGIN_TOKENS",
    config.CONTEXT_SAFETY_MARGIN_TOKENS,
)
if LLM_MAX_OUTPUT_TOKENS + CONTEXT_SAFETY_MARGIN_TOKENS >= CONTEXT_WINDOW_TOKENS:
    raise ImproperlyConfigured(
        "LLM_MAX_OUTPUT_TOKENS and CONTEXT_SAFETY_MARGIN_TOKENS must be less "
        "than CONTEXT_WINDOW_TOKENS combined."
    )

TOKENIZER_ENCODING = str(config.TOKENIZER_ENCODING).strip()
if not TOKENIZER_ENCODING:
    raise ImproperlyConfigured("TOKENIZER_ENCODING must not be empty.")

CELERY_BROKER_URL = os.environ.get(
    "CELERY_BROKER_URL",
    config.get("celery.broker_url", "redis://localhost:6379/0"),
)
CELERY_TASK_IGNORE_RESULT = True
CELERY_TASK_SERIALIZER = "json"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
