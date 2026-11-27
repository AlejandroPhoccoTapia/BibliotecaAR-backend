"""Isolated settings for the local HTTP load test.

The load test always uses a temporary SQLite database and local files. It
cannot connect to the configured production database or Supabase Storage.
"""

import os
from pathlib import Path

from .settings import *  # noqa: F403


LOADTEST_DIR = Path(os.environ["BIBLIOTECAAR_LOADTEST_DIR"]).resolve()
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": LOADTEST_DIR / "loadtest.sqlite3",
        "OPTIONS": {"timeout": 30},
    }
}
MEDIA_ROOT = LOADTEST_DIR / "media"
STATIC_ROOT = LOADTEST_DIR / "staticfiles"
STATIC_ROOT.mkdir(parents=True, exist_ok=True)
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
USE_SUPABASE_STORAGE = False
SERVE_MEDIA_FILES = False
DEBUG = False
SECRET_KEY = "bibliotecaar-local-load-test-only"
SECURE_SSL_REDIRECT = False
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "testserver"]
