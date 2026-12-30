"""Isolated test settings; production configuration always uses PostgreSQL."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit, urlunsplit

from .settings import *  # noqa: F403

TEST_MEDIA = TemporaryDirectory(prefix="videoflix-tests-")
MEDIA_ROOT = Path(TEST_MEDIA.name) / "public"
PRIVATE_MEDIA_ROOT = Path(TEST_MEDIA.name) / "private"
STATIC_ROOT = Path(TEST_MEDIA.name) / "static"
STATIC_ROOT.mkdir()
TEST_REDIS = urlsplit(CACHES["default"]["LOCATION"])
CACHES["default"]["LOCATION"] = urlunsplit(TEST_REDIS._replace(path="/15"))
RQ_QUEUES["default"]["DB"] = 14
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage."
                    "StaticFilesStorage"},
}
if os.getenv("VIDEOFLIX_TEST_LOCAL") == "1":
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:",
    }}
    CACHES = {"default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    }}
