"""Локальная разработка: отладка, понятные логи, база и Redis из docker compose."""

import os

os.environ.setdefault("DJANGO_SECRET_KEY", "dev-only-not-a-secret-key-long-enough-for-hs256")
os.environ.setdefault("DATABASE_URL", "postgres://rise:rise@localhost:5432/rise")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("DJANGO_DEBUG", "true")
os.environ.setdefault("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,0.0.0.0,10.0.2.2,backend")
os.environ.setdefault("LOG_FORMAT", "plain")
# Без docker compose воркера Celery нет — задачи выполняются сразу.
os.environ.setdefault("CELERY_TASK_ALWAYS_EAGER", "true")
os.environ.setdefault("WEB_REVALIDATE_URL", "http://localhost:3000/revalidate")
os.environ.setdefault("WEB_REVALIDATE_SECRET", "dev-revalidate")

from .base import *  # noqa: F403

# Статику отдаёт WhiteNoise прямо из приложений, без collectstatic.
WHITENOISE_USE_FINDERS = True
WHITENOISE_AUTOREFRESH = True
