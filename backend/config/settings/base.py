"""Общие настройки Django для всех окружений.

Значения, которые меняются между окружениями, читаются из переменных окружения.
Пример — backend/.env.example.
"""

from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env", overwrite=False)

APP_VERSION = env("APP_VERSION", default="0.1.0")

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=[])
CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "drf_spectacular",
    "django.contrib.postgres",
    "apps.core",
    "apps.users",
    "apps.catalog",
    "apps.content",
    "apps.cart",
    "apps.wishlist",
    "apps.delivery",
    "apps.promo",
    "apps.orders",
    "apps.payments",
    "apps.tryon",
    "apps.analytics",
    "apps.devices",
    "apps.ops",
    "django_otp",
    "django_otp.plugins.otp_totp",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_otp.middleware.OTPMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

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

DATABASES = {"default": env.db("DATABASE_URL")}
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DATABASE_CONN_MAX_AGE", default=60)
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REDIS_URL = env("REDIS_URL")
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_URL,
        "KEY_PREFIX": "rise",
    }
}

AUTH_USER_MODEL = "users.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Язык и время. Контент магазина — на трёх языках, интерфейс админки — русский.
LANGUAGE_CODE = "ru"
LANGUAGES = [("ru", "Русский"), ("uz", "Oʻzbekcha"), ("en", "English")]
TIME_ZONE = "Asia/Tashkent"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# Фото товаров. Без S3 — папка media/, которую в проде отдаёт Caddy по /media/.
# MEDIA_URL — полный адрес: по нему картинки открывают браузер и приложение.
MEDIA_ROOT = BASE_DIR / "media"
MEDIA_URL = env("MEDIA_URL", default="http://localhost:8000/media/")
S3_BUCKET = env("S3_BUCKET", default="")
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
# Фото покупателей и образы: не публичные, отдаются только по подписанной ссылке через API.
PRIVATE_MEDIA_ROOT = env("PRIVATE_MEDIA_ROOT", default=str(BASE_DIR / "private"))
STORAGES["private"] = {
    "BACKEND": "django.core.files.storage.FileSystemStorage",
    "OPTIONS": {"location": PRIVATE_MEDIA_ROOT},
}
if S3_BUCKET:
    STORAGES["default"] = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": S3_BUCKET,
            "endpoint_url": env("S3_ENDPOINT"),
            "access_key": env("S3_ACCESS_KEY_ID"),
            "secret_key": env("S3_SECRET_ACCESS_KEY"),
            "custom_domain": env("S3_PUBLIC_DOMAIN", default=None),
            "default_acl": "public-read",
            "querystring_auth": False,
            "file_overwrite": False,
        },
    }

# Сайт: адрес для сброса кеша страниц и ссылки «открыть на сайте» из админки.
SITE_URL = env("SITE_URL", default="http://localhost:3000")
# Адрес API для браузера: тестовая страница оплаты. На сервере API живёт на том же домене, что и сайт.
API_PUBLIC_URL = env("API_PUBLIC_URL", default=SITE_URL)
WEB_REVALIDATE_URL = env("WEB_REVALIDATE_URL", default="")
WEB_REVALIDATE_SECRET = env("WEB_REVALIDATE_SECRET", default="")

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    # Приложение передаёт токен в заголовке Authorization, сайт — в httpOnly-cookie.
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.users.authentication.HeaderJWTAuthentication",
        "apps.users.authentication.CookieJWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticatedOrReadOnly",
    ],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.DefaultPagination",
    "PAGE_SIZE": 24,
    "EXCEPTION_HANDLER": "apps.core.exceptions.api_exception_handler",
    # Общие лимиты запросов с одного адреса и от одного покупателя. Запросы сайта изнутри Docker не считаются.
    "DEFAULT_THROTTLE_CLASSES": ["apps.core.throttling.ClientRateThrottle", "apps.core.throttling.UserThrottle"],
    "DEFAULT_THROTTLE_RATES": {
        "client": env("THROTTLE_ANON", default="300/min"),
        "user": env("THROTTLE_USER", default="600/min"),
    },
    "NUM_PROXIES": env.int("NUM_PROXIES", default=1),
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=30),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}
# Cookie сессии сайта. В проде — только по HTTPS.
AUTH_COOKIE_SECURE = env.bool("AUTH_COOKIE_SECURE", default=not DEBUG)

# SMS: console — код пишется в лог (разработка), eskiz — настоящая отправка.
SMS_PROVIDER = env("SMS_PROVIDER", default="console")
ESKIZ_EMAIL = env("ESKIZ_EMAIL", default="")
ESKIZ_PASSWORD = env("ESKIZ_PASSWORD", default="")
ESKIZ_SENDER = env("ESKIZ_SENDER", default="4546")

# Вход через сервисы. Пусто — кнопка не работает, API отвечает «не настроено».
APPLE_CLIENT_IDS = env.list("APPLE_CLIENT_IDS", default=[])
GOOGLE_CLIENT_IDS = env.list("GOOGLE_CLIENT_IDS", default=[])
TELEGRAM_BOT_TOKEN = env("TELEGRAM_BOT_TOKEN", default="")
TELEGRAM_BOT_NAME = env("TELEGRAM_BOT_NAME", default="")

# Оплата: fake — тестовая страница вместо банка (разработка), atmos — настоящая оплата.
PAYMENT_PROVIDER = env("PAYMENT_PROVIDER", default="fake")
ATMOS_API_BASE = env("ATMOS_API_BASE", default="https://apigw.atmos.uz")
ATMOS_CHECKOUT_URL = env("ATMOS_CHECKOUT_URL", default="https://checkout.pays.uz/invoice/get")
ATMOS_CONSUMER_KEY = env("ATMOS_CONSUMER_KEY", default="")
ATMOS_CONSUMER_SECRET = env("ATMOS_CONSUMER_SECRET", default="")
ATMOS_STORE_ID = env("ATMOS_STORE_ID", default="")
ATMOS_TERMINAL_ID = env("ATMOS_TERMINAL_ID", default="")
ATMOS_API_KEY = env("ATMOS_API_KEY", default="")
# ИКПУ услуги доставки для чека. Пусто — стоимость доставки добавляется к последней позиции чека.
ATMOS_DELIVERY_IKPU = env("ATMOS_DELIVERY_IKPU", default="")
# Уведомления Atmos принимаются только с этих адресов. Пусто — без проверки адреса.
ATMOS_CALLBACK_NETWORKS = env.list("ATMOS_CALLBACK_NETWORKS", default=["92.63.207.0/24"])
# Сколько ждём оплату онлайн, прежде чем отменить заказ и вернуть товар на склад.
ORDER_PAYMENT_TIMEOUT_MINUTES = env.int("ORDER_PAYMENT_TIMEOUT_MINUTES", default=30)
# Примерочная: fake — заглушка без затрат (разработка и CI), fashn — FASHN API.
TRYON_PROVIDER = env("TRYON_PROVIDER", default="fake")
# Второй провайдер на случай сбоя основного: gemini или пусто.
TRYON_FALLBACK_PROVIDER = env("TRYON_FALLBACK_PROVIDER", default="")
FASHN_API_KEY = env("FASHN_API_KEY", default="")
FASHN_MODEL = env("FASHN_MODEL", default="tryon-v1.6")
FASHN_USD_PER_CREDIT = env.float("FASHN_USD_PER_CREDIT", default=0.075)
GEMINI_API_KEY = env("GEMINI_API_KEY", default="")
GEMINI_MODEL = env("GEMINI_MODEL", default="")
GEMINI_USD_PER_IMAGE = env.float("GEMINI_USD_PER_IMAGE", default=0.04)
TRYON_RETENTION_DAYS = env.int("TRYON_RETENTION_DAYS", default=30)
TRYON_LINK_SECONDS = 600

# Push через Firebase Cloud Messaging: id проекта и JSON ключа сервисного аккаунта. Пусто — push только в лог.
FCM_PROJECT_ID = env("FCM_PROJECT_ID", default="")
FCM_SERVICE_ACCOUNT_JSON = env("FCM_SERVICE_ACCOUNT_JSON", default="")
STORE_PHONE = env("STORE_PHONE", default="+998509008858")

# Второй фактор для входа в админку (TOTP). На сервере включён всегда.
ADMIN_REQUIRE_2FA = env.bool("ADMIN_REQUIRE_2FA", default=False)
# Оповещения команде: чат в Telegram (бот — TELEGRAM_BOT_TOKEN) и ожидается ли ежедневная резервная копия.
TELEGRAM_OPS_CHAT_ID = env("TELEGRAM_OPS_CHAT_ID", default="")
BACKUP_EXPECTED = env.bool("BACKUP_EXPECTED", default=False)

# Уведомление о новых заказах в Telegram: бот и чат операторов. Пусто — не отправляем.
TELEGRAM_ORDERS_CHAT_ID = env("TELEGRAM_ORDERS_CHAT_ID", default="")

SPECTACULAR_SETTINGS = {
    "TITLE": "Rise API",
    "DESCRIPTION": "Единый REST API сайта и мобильного приложения Rise.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SCHEMA_PATH_PREFIX": r"/api/v1",
    "COMPONENT_SPLIT_REQUEST": True,
    "ENUM_NAME_OVERRIDES": {
        "HealthStatusEnum": "apps.core.serializers.HealthStatus",
        "ServiceStatusEnum": "apps.core.serializers.ServiceStatus",
        "OrderStatusEnum": "apps.orders.models.Order.Status",
        "PaymentMethodEnum": "apps.orders.models.Order.PaymentMethod",
        "DeliveryKindEnum": "apps.delivery.models.DeliveryMethod.Kind",
    },
}

CELERY_BROKER_URL = env("CELERY_BROKER_URL", default=REDIS_URL)
CELERY_RESULT_BACKEND = None
CELERY_TASK_ALWAYS_EAGER = env.bool("CELERY_TASK_ALWAYS_EAGER", default=False)
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TIMEZONE = TIME_ZONE
CELERY_BEAT_SCHEDULE: dict = {
    "orders-expire-unpaid": {"task": "apps.orders.tasks.expire_unpaid_orders", "schedule": 60.0},
    "tryon-purge-expired": {"task": "apps.tryon.tasks.purge_expired", "schedule": 60.0 * 60},
    "ops-checks": {"task": "apps.ops.tasks.run_checks", "schedule": 60.0 * 5},
}

LOG_LEVEL = env("LOG_LEVEL", default="INFO")
LOG_FORMAT = env("LOG_FORMAT", default="json")
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {
            "()": "pythonjsonlogger.json.JsonFormatter",
            "fmt": "%(asctime)s %(levelname)s %(name)s %(message)s",
            "rename_fields": {"asctime": "time", "levelname": "level", "name": "logger"},
        },
        "plain": {"format": "%(asctime)s %(levelname)-8s %(name)s: %(message)s"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": LOG_FORMAT},
    },
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
    "loggers": {
        "django.db.backends": {"level": "WARNING"},
    },
}

SENTRY_DSN = env("SENTRY_DSN", default="")
SENTRY_ENVIRONMENT = env("SENTRY_ENVIRONMENT", default="development")
if SENTRY_DSN:
    import sentry_sdk

    sentry_sdk.init(
        dsn=SENTRY_DSN,
        environment=SENTRY_ENVIRONMENT,
        release=APP_VERSION,
        send_default_pii=False,
        traces_sample_rate=env.float("SENTRY_TRACES_SAMPLE_RATE", default=0.0),
    )
