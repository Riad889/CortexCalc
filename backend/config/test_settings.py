from .settings import *  # noqa: F403

DATABASES = {  # noqa: F405
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}
LM_STUDIO_BASE_URL = "http://localhost/v1"
LM_STUDIO_MODEL = "test-model"
