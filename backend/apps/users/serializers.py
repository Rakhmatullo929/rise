from django.contrib.auth import password_validation
from rest_framework import serializers

from .models import Address, Language, SocialAccount, User
from .phone import normalize_phone


class PhoneField(serializers.CharField):
    def to_internal_value(self, data):
        from django.core.exceptions import ValidationError as DjangoValidationError

        value = super().to_internal_value(data)
        try:
            return normalize_phone(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages[0]) from exc


class UserSerializer(serializers.ModelSerializer):
    providers = serializers.SerializerMethodField()
    has_password = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "phone",
            "phone_verified",
            "first_name",
            "last_name",
            "email",
            "language",
            "providers",
            "has_password",
        )
        read_only_fields = ("id", "phone")

    phone_verified = serializers.SerializerMethodField()

    def get_phone_verified(self, obj) -> bool:
        return obj.phone_verified_at is not None

    def get_providers(self, obj) -> list[str]:
        return sorted({account.provider for account in obj.social_accounts.all()})

    def get_has_password(self, obj) -> bool:
        return obj.has_usable_password()


class ProfileUpdateSerializer(serializers.ModelSerializer):
    language = serializers.ChoiceField(choices=Language.choices, required=False)

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email", "language")


class AuthResponseSerializer(serializers.Serializer):
    user = UserSerializer()
    access = serializers.CharField(required=False, help_text="Только для приложения. Сайт получает cookie.")
    refresh = serializers.CharField(required=False, help_text="Только для приложения. Сайт получает cookie.")


class PhoneRequestSerializer(serializers.Serializer):
    phone = PhoneField()


class CodeSentSerializer(serializers.Serializer):
    expires_in = serializers.IntegerField(help_text="Сколько секунд действует код")
    resend_in = serializers.IntegerField(help_text="Через сколько секунд можно запросить снова")


class CodeVerifySerializer(serializers.Serializer):
    phone = PhoneField()
    code = serializers.RegexField(r"^\s*\d{6}\s*$", error_messages={"invalid": "Код — шесть цифр."})


class StepTokenSerializer(serializers.Serializer):
    token = serializers.CharField(help_text="Подтверждение кода на 15 минут")


class PasswordField(serializers.CharField):
    def __init__(self, **kwargs):
        kwargs.setdefault("write_only", True)
        kwargs.setdefault("min_length", 8)
        kwargs.setdefault("max_length", 128)
        kwargs.setdefault("trim_whitespace", False)
        super().__init__(**kwargs)


class RegisterConfirmSerializer(serializers.Serializer):
    token = serializers.CharField()
    password = PasswordField()
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)

    def validate_password(self, value):
        password_validation.validate_password(value)
        return value


class PasswordResetConfirmSerializer(serializers.Serializer):
    token = serializers.CharField()
    password = PasswordField()

    def validate_password(self, value):
        password_validation.validate_password(value)
        return value


class LoginSerializer(serializers.Serializer):
    phone = PhoneField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class RefreshSerializer(serializers.Serializer):
    refresh = serializers.CharField(required=False, help_text="Для приложения. Сайт передаёт cookie.")


class GoogleLoginSerializer(serializers.Serializer):
    id_token = serializers.CharField()


class AppleLoginSerializer(serializers.Serializer):
    identity_token = serializers.CharField()
    first_name = serializers.CharField(required=False, allow_blank=True, max_length=150)
    last_name = serializers.CharField(required=False, allow_blank=True, max_length=150)


class TelegramLoginSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    first_name = serializers.CharField(required=False, allow_blank=True)
    last_name = serializers.CharField(required=False, allow_blank=True)
    username = serializers.CharField(required=False, allow_blank=True)
    photo_url = serializers.CharField(required=False, allow_blank=True)
    auth_date = serializers.IntegerField()
    hash = serializers.CharField()


class ProvidersSerializer(serializers.Serializer):
    google_client_id = serializers.CharField(allow_null=True)
    telegram_bot = serializers.CharField(allow_null=True, help_text="Имя бота для Telegram Login")
    apple = serializers.BooleanField(help_text="Вход с Apple настроен (только в приложении для iOS)")


class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = Address
        fields = ("id", "label", "city", "street", "house", "apartment", "landmark", "comment", "is_default")


class SocialAccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = SocialAccount
        fields = ("provider", "display_name")
