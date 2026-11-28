"""Тесты: та же PostgreSQL, что в разработке, кэш в памяти, задачи Celery выполняются сразу."""

import os

os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-not-a-secret-key-long-enough-for-hs256")
os.environ.setdefault("DATABASE_URL", "postgres://rise:rise@localhost:5432/rise")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("LOG_FORMAT", "plain")

from .base import *  # noqa: F403

WHITENOISE_USE_FINDERS = True
WHITENOISE_AUTOREFRESH = True
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
CELERY_TASK_ALWAYS_EAGER = True
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "private": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

# Лимиты запросов в тестах не мешают: проверяются отдельным тестом.
REST_FRAMEWORK = {**REST_FRAMEWORK, "DEFAULT_THROTTLE_RATES": {"client": "10000/min", "user": "10000/min"}}  # noqa: F405
