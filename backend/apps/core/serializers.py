from django.db import models
from rest_framework import serializers


class HealthStatus(models.TextChoices):
    OK = "ok", "Всё работает"
    DEGRADED = "degraded", "Есть сбой"


class ServiceStatus(models.TextChoices):
    OK = "ok", "Работает"
    ERROR = "error", "Недоступен"


class HealthServicesSerializer(serializers.Serializer):
    database = serializers.ChoiceField(choices=ServiceStatus.choices)
    cache = serializers.ChoiceField(choices=ServiceStatus.choices)


class HealthSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=HealthStatus.choices)
    version = serializers.CharField()
    services = HealthServicesSerializer()
