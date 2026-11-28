import logging

from django.conf import settings
from django.core.cache import cache
from django.db import connection
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import HealthSerializer, HealthStatus, ServiceStatus

logger = logging.getLogger(__name__)


def _check_database() -> str:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:
        logger.exception("health: база данных недоступна")
        return ServiceStatus.ERROR
    return ServiceStatus.OK


def _check_cache() -> str:
    try:
        cache.set("health:ping", "1", timeout=5)
        if cache.get("health:ping") != "1":
            raise RuntimeError("значение не прочиталось")
    except Exception:
        logger.exception("health: Redis недоступен")
        return ServiceStatus.ERROR
    return ServiceStatus.OK


class HealthView(APIView):
    """Состояние сервиса для мониторинга и проверки выкладки."""

    authentication_classes: list = []
    permission_classes = [AllowAny]

    @extend_schema(
        operation_id="health",
        responses={200: HealthSerializer, 503: HealthSerializer},
        tags=["service"],
    )
    def get(self, request: Request) -> Response:
        services = {"database": _check_database(), "cache": _check_cache()}
        healthy = all(state == ServiceStatus.OK for state in services.values())
        payload = {
            "status": HealthStatus.OK if healthy else HealthStatus.DEGRADED,
            "version": settings.APP_VERSION,
            "services": services,
        }
        return Response(HealthSerializer(payload).data, status=200 if healthy else 503)
