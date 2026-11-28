from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.core.i18n import translate

from .models import TryOnJob, TryOnPhoto
from .services import file_url


class PhotoUploadSerializer(serializers.Serializer):
    image = serializers.FileField(help_text="JPEG, PNG или WEBP до 12 МБ; сторона не меньше 512 px")
    consent = serializers.BooleanField(help_text="Согласие на обработку фото внешним сервисом")


class PhotoSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField(help_text="Подписанная ссылка, действует 10 минут")

    class Meta:
        model = TryOnPhoto
        fields = ("id", "framing", "url", "created_at", "expires_at")
        read_only_fields = fields

    def get_url(self, obj) -> str:
        return file_url("photo", obj.id)


class JobCreateSerializer(serializers.Serializer):
    photo_id = serializers.UUIDField()
    variant_id = serializers.IntegerField()


class JobProductSerializer(serializers.Serializer):
    slug = serializers.CharField()
    name = serializers.CharField()
    color = serializers.CharField()
    color_name = serializers.CharField()
    size = serializers.CharField(allow_null=True)
    price = serializers.IntegerField()


class JobErrorSerializer(serializers.Serializer):
    code = serializers.CharField()
    message = serializers.CharField()


class JobSerializer(serializers.ModelSerializer):
    photo_id = serializers.UUIDField(read_only=True)
    variant_id = serializers.IntegerField(read_only=True, allow_null=True)
    product = serializers.SerializerMethodField()
    photo_url = serializers.SerializerMethodField()
    result_url = serializers.SerializerMethodField()
    error = serializers.SerializerMethodField()

    class Meta:
        model = TryOnJob
        fields = (
            "id",
            "status",
            "photo_id",
            "variant_id",
            "product",
            "photo_url",
            "result_url",
            "from_cache",
            "error",
            "seconds",
            "created_at",
        )
        read_only_fields = fields

    @extend_schema_field(JobProductSerializer(allow_null=True))
    def get_product(self, obj):
        variant = obj.variant
        if variant is None:
            return None
        return {
            "slug": variant.product.slug,
            "name": translate(variant.product, "name"),
            "color": variant.color.color.slug,
            "color_name": translate(variant.color.color, "name"),
            "size": variant.size.value if variant.size else None,
            "price": variant.effective_price,
        }

    def get_photo_url(self, obj) -> str:
        return file_url("photo", obj.photo_id)

    def get_result_url(self, obj) -> str | None:
        return file_url("look", obj.id) if obj.status == TryOnJob.Status.DONE and obj.result else None

    @extend_schema_field(JobErrorSerializer(allow_null=True))
    def get_error(self, obj):
        if obj.status != TryOnJob.Status.FAILED:
            return None
        return {"code": obj.error_code or "provider_failed", "message": "Не получилось примерить. Попробуйте ещё раз."}


class QuotaSerializer(serializers.Serializer):
    limit = serializers.IntegerField()
    used = serializers.IntegerField()
    left = serializers.IntegerField()
    period = serializers.ChoiceField(choices=["device", "day"], help_text="device — для гостя, day — для покупателя")
    available = serializers.BooleanField()
    reason = serializers.ChoiceField(choices=["", "disabled", "budget", "limit"], allow_blank=True)
