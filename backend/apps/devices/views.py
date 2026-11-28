from django.conf import settings
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.i18n import translate

from .models import AppSettings, Device


class VersionsSerializer(serializers.Serializer):
    ios = serializers.CharField()
    android = serializers.CharField()


class StoreUrlsSerializer(serializers.Serializer):
    ios = serializers.CharField(allow_blank=True)
    android = serializers.CharField(allow_blank=True)


class FeaturesSerializer(serializers.Serializer):
    tryon = serializers.BooleanField()
    apple_login = serializers.BooleanField()
    google_login = serializers.BooleanField()
    push = serializers.BooleanField()


class AppConfigSerializer(serializers.Serializer):
    min_version = VersionsSerializer()
    store_url = StoreUrlsSerializer()
    features = FeaturesSerializer()
    google_ios_client_id = serializers.CharField(allow_null=True)
    banner = serializers.CharField(allow_blank=True)
    support_phone = serializers.CharField()


class AppConfigView(APIView):
    """Настройки с сервера: минимальная версия для принудительного обновления и включённые функции."""

    authentication_classes: list = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(operation_id="app_config", responses=AppConfigSerializer, tags=["app"])
    def get(self, request):
        from apps.devices.push import configured

        conf = AppSettings.load()
        ids = settings.GOOGLE_CLIENT_IDS
        return Response(
            {
                "min_version": {"ios": conf.min_version_ios, "android": conf.min_version_android},
                "store_url": {"ios": conf.store_url_ios, "android": conf.store_url_android},
                "features": {
                    "tryon": conf.tryon_enabled,
                    "apple_login": bool(settings.APPLE_CLIENT_IDS),
                    "google_login": len(ids) > 1,
                    "push": configured(),
                },
                "google_ios_client_id": ids[1] if len(ids) > 1 else None,
                "banner": translate(conf, "banner"),
                "support_phone": settings.STORE_PHONE,
            }
        )


class DeviceSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=255)
    platform = serializers.ChoiceField(choices=Device.Platform.choices)
    marketing = serializers.BooleanField(default=False)
    app_version = serializers.CharField(max_length=20, required=False, allow_blank=True)


class DevicesView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(operation_id="me_device_register", request=DeviceSerializer, responses={204: None}, tags=["me"])
    def post(self, request):
        """Токен push этого устройства. Один токен — один покупатель: при входе другим аккаунтом токен переходит."""
        data = DeviceSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        Device.objects.update_or_create(token=values.pop("token"), defaults={**values, "user": request.user})
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(operation_id="me_device_remove", request=DeviceSerializer, responses={204: None}, tags=["me"])
    def delete(self, request):
        """При выходе из аккаунта приложение убирает свой токен."""
        Device.objects.filter(user=request.user, token=request.data.get("token", "")).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
