import contextlib

from django.conf import settings
from django.contrib.auth import authenticate
from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions, status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from apps.core.net import client_ip

from . import codes, services, social
from .authentication import REFRESH_COOKIE, is_web_client
from .exceptions import InvalidCredentials, PhoneTaken
from .models import Address, PhoneCode, SocialAccount, User
from .serializers import (
    AddressSerializer,
    AppleLoginSerializer,
    AuthResponseSerializer,
    CodeSentSerializer,
    CodeVerifySerializer,
    GoogleLoginSerializer,
    LoginSerializer,
    PasswordResetConfirmSerializer,
    PhoneRequestSerializer,
    ProfileUpdateSerializer,
    ProvidersSerializer,
    RefreshSerializer,
    RegisterConfirmSerializer,
    StepTokenSerializer,
    TelegramLoginSerializer,
    UserSerializer,
)

AUTH = ["auth"]


def registered(phone: str) -> bool:
    # Пароль, начинающийся с «!», Django ставит как «неиспользуемый»: такой аккаунт пароля не имеет.
    return User.objects.filter(phone=phone, is_active=True).exclude(password__startswith="!").exists()  # noqa: S106


class PublicView(APIView):
    authentication_classes: list = []
    permission_classes = [permissions.AllowAny]


class AuthenticatedOrGuestView(APIView):
    """Работает и для гостя, и для вошедшего: нужен, чтобы привязать сервис к текущему аккаунту."""

    permission_classes = [permissions.AllowAny]


class RegisterRequestCodeView(PublicView):
    @extend_schema(
        operation_id="auth_register_request_code",
        request=PhoneRequestSerializer,
        responses=CodeSentSerializer,
        tags=AUTH,
    )
    def post(self, request):
        data = PhoneRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        phone = data.validated_data["phone"]
        if registered(phone):
            raise PhoneTaken()
        return Response(codes.send_code(phone, PhoneCode.Purpose.REGISTER, client_ip(request)))


class RegisterVerifyCodeView(PublicView):
    @extend_schema(
        operation_id="auth_register_verify_code", request=CodeVerifySerializer, responses=StepTokenSerializer, tags=AUTH
    )
    def post(self, request):
        data = CodeVerifySerializer(data=request.data)
        data.is_valid(raise_exception=True)
        phone = data.validated_data["phone"]
        codes.check_code(phone, PhoneCode.Purpose.REGISTER, data.validated_data["code"])
        return Response({"token": codes.step_token(phone, PhoneCode.Purpose.REGISTER)})


class RegisterConfirmView(PublicView):
    @extend_schema(
        operation_id="auth_register_confirm",
        request=RegisterConfirmSerializer,
        responses={201: AuthResponseSerializer},
        tags=AUTH,
    )
    def post(self, request):
        data = RegisterConfirmSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        phone = codes.read_step_token(data.validated_data["token"], PhoneCode.Purpose.REGISTER)
        with transaction.atomic():
            if registered(phone):
                raise PhoneTaken()
            user = User.objects.filter(phone=phone, is_active=True).first() or User(phone=phone)
            user.set_password(data.validated_data["password"])
            user.first_name = data.validated_data.get("first_name", "") or user.first_name
            user.phone_verified_at = user.phone_verified_at or timezone.now()
            user.save()
        return services.login_response(request, user, UserSerializer, status=status.HTTP_201_CREATED)


class LoginView(PublicView):
    @extend_schema(operation_id="auth_login", request=LoginSerializer, responses=AuthResponseSerializer, tags=AUTH)
    def post(self, request):
        data = LoginSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        phone = data.validated_data["phone"]
        services.check_login_lock(phone)
        user = authenticate(request, username=phone, password=data.validated_data["password"])
        if user is None:
            services.register_login_failure(phone)
            raise InvalidCredentials()
        services.clear_login_failures(phone)
        return services.login_response(request, user, UserSerializer)


class RefreshView(PublicView):
    """Новая пара токенов. Старый refresh-токен после этого не работает."""

    @extend_schema(operation_id="auth_refresh", request=RefreshSerializer, responses=AuthResponseSerializer, tags=AUTH)
    def post(self, request):
        raw = request.data.get("refresh") or request.COOKIES.get(REFRESH_COOKIE)
        serializer = TokenRefreshSerializer(data={"refresh": raw or ""})
        try:
            serializer.is_valid(raise_exception=True)
            refresh = RefreshToken(serializer.validated_data["refresh"])
            user = User.objects.get(pk=refresh["user_id"], is_active=True)
        except (TokenError, InvalidToken, ValidationError, User.DoesNotExist):
            response = Response(
                {"error": {"code": "session_expired", "message": "Сессия закончилась. Войдите снова."}},
                status=status.HTTP_401_UNAUTHORIZED,
            )
            services.clear_auth_cookies(response)
            return response
        body = {"user": UserSerializer(user).data}
        if is_web_client(request):
            response = Response(body)
            services.set_auth_cookies(response, refresh)
            return response
        return Response({**body, "access": serializer.validated_data["access"], "refresh": str(refresh)})


class LogoutView(PublicView):
    @extend_schema(operation_id="auth_logout", request=RefreshSerializer, responses={204: None}, tags=AUTH)
    def post(self, request):
        raw = request.data.get("refresh") or request.COOKIES.get(REFRESH_COOKIE)
        if raw:
            with contextlib.suppress(TokenError):
                RefreshToken(raw).blacklist()
        response = Response(status=status.HTTP_204_NO_CONTENT)
        services.clear_auth_cookies(response)
        return response


class PasswordRequestCodeView(PublicView):
    @extend_schema(
        operation_id="auth_password_request_code",
        request=PhoneRequestSerializer,
        responses=CodeSentSerializer,
        tags=AUTH,
    )
    def post(self, request):
        data = PhoneRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        phone = data.validated_data["phone"]
        if not User.objects.filter(phone=phone, is_active=True).exists():
            # Не сообщаем, есть ли номер в базе: ответ такой же, но SMS не уходит.
            return Response({"expires_in": int(codes.CODE_TTL.total_seconds()), "resend_in": 60})
        return Response(codes.send_code(phone, PhoneCode.Purpose.RESET, client_ip(request)))


class PasswordVerifyCodeView(PublicView):
    @extend_schema(
        operation_id="auth_password_verify_code", request=CodeVerifySerializer, responses=StepTokenSerializer, tags=AUTH
    )
    def post(self, request):
        data = CodeVerifySerializer(data=request.data)
        data.is_valid(raise_exception=True)
        phone = data.validated_data["phone"]
        codes.check_code(phone, PhoneCode.Purpose.RESET, data.validated_data["code"])
        return Response({"token": codes.step_token(phone, PhoneCode.Purpose.RESET)})


class PasswordConfirmView(PublicView):
    @extend_schema(
        operation_id="auth_password_confirm",
        request=PasswordResetConfirmSerializer,
        responses=AuthResponseSerializer,
        tags=AUTH,
    )
    def post(self, request):
        data = PasswordResetConfirmSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        phone = codes.read_step_token(data.validated_data["token"], PhoneCode.Purpose.RESET)
        user = User.objects.filter(phone=phone, is_active=True).first()
        if user is None:
            raise InvalidCredentials("Аккаунт не найден.")
        user.set_password(data.validated_data["password"])
        user.save(update_fields=["password"])
        services.clear_login_failures(phone)
        return services.login_response(request, user, UserSerializer)


class GoogleLoginView(AuthenticatedOrGuestView):
    @extend_schema(
        operation_id="auth_google", request=GoogleLoginSerializer, responses=AuthResponseSerializer, tags=AUTH
    )
    def post(self, request):
        data = GoogleLoginSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        profile = social.verify_google(data.validated_data["id_token"])
        user = services.social_login(SocialAccount.Provider.GOOGLE, profile, request.user)
        return services.login_response(request, user, UserSerializer)


class AppleLoginView(AuthenticatedOrGuestView):
    @extend_schema(operation_id="auth_apple", request=AppleLoginSerializer, responses=AuthResponseSerializer, tags=AUTH)
    def post(self, request):
        data = AppleLoginSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        profile = social.verify_apple(
            data.validated_data["identity_token"],
            data.validated_data.get("first_name", ""),
            data.validated_data.get("last_name", ""),
        )
        user = services.social_login(SocialAccount.Provider.APPLE, profile, request.user)
        return services.login_response(request, user, UserSerializer)


class TelegramLoginView(AuthenticatedOrGuestView):
    @extend_schema(
        operation_id="auth_telegram", request=TelegramLoginSerializer, responses=AuthResponseSerializer, tags=AUTH
    )
    def post(self, request):
        data = TelegramLoginSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        profile = social.verify_telegram(dict(request.data))
        user = services.social_login(SocialAccount.Provider.TELEGRAM, profile, request.user)
        return services.login_response(request, user, UserSerializer)


class ProvidersView(PublicView):
    """Какие способы входа настроены: сайт и приложение показывают только их."""

    @extend_schema(operation_id="auth_providers", responses=ProvidersSerializer, tags=AUTH)
    def get(self, request):
        return Response(
            {
                "google_client_id": settings.GOOGLE_CLIENT_IDS[0] if settings.GOOGLE_CLIENT_IDS else None,
                "telegram_bot": settings.TELEGRAM_BOT_NAME or None,
                "apple": bool(settings.APPLE_CLIENT_IDS),
            }
        )


class MeView(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(operation_id="me", responses=UserSerializer, tags=["me"])
    def get(self, request):
        return Response(UserSerializer(request.user).data)

    @extend_schema(operation_id="me_update", request=ProfileUpdateSerializer, responses=UserSerializer, tags=["me"])
    def patch(self, request):
        serializer = ProfileUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserSerializer(request.user).data)

    @extend_schema(operation_id="me_delete", responses={204: None}, tags=["me"])
    def delete(self, request):
        """Удаление аккаунта: персональные данные стираются, войти в него больше нельзя."""
        raw = request.COOKIES.get(REFRESH_COOKIE) or request.data.get("refresh")
        services.anonymize(request.user)
        if raw:
            with contextlib.suppress(TokenError):
                RefreshToken(raw).blacklist()
        response = Response(status=status.HTTP_204_NO_CONTENT)
        services.clear_auth_cookies(response)
        return response


class MePhoneRequestCodeView(APIView):
    """Для вошедших через Google или Telegram: подтвердить телефон перед первым заказом."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        operation_id="me_phone_request_code", request=PhoneRequestSerializer, responses=CodeSentSerializer, tags=["me"]
    )
    def post(self, request):
        data = PhoneRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return Response(codes.send_code(data.validated_data["phone"], PhoneCode.Purpose.VERIFY, client_ip(request)))


class MePhoneConfirmView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        operation_id="me_phone_confirm", request=CodeVerifySerializer, responses=AuthResponseSerializer, tags=["me"]
    )
    def post(self, request):
        data = CodeVerifySerializer(data=request.data)
        data.is_valid(raise_exception=True)
        phone = data.validated_data["phone"]
        codes.check_code(phone, PhoneCode.Purpose.VERIFY, data.validated_data["code"])
        user = services.attach_phone(request.user, phone)
        # Если аккаунты объединились, выдаём токены того аккаунта, в который всё перешло.
        return services.login_response(request, user, UserSerializer)


@extend_schema(tags=["me"])
class AddressViewSet(viewsets.ModelViewSet):
    serializer_class = AddressSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Address.objects.none()
        return Address.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        is_first = not self.get_queryset().exists()
        address = serializer.save(
            user=self.request.user, is_default=serializer.validated_data.get("is_default") or is_first
        )
        self._keep_single_default(address)

    def perform_update(self, serializer):
        self._keep_single_default(serializer.save())

    def _keep_single_default(self, address: Address) -> None:
        if address.is_default:
            self.get_queryset().exclude(pk=address.pk).update(is_default=False)
