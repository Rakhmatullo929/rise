"""Выдача токенов, вход через сервисы, слияние и удаление аккаунтов."""

import time
import uuid

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

from apps.cart.models import Cart
from apps.cart.services import merge_guest_cart
from apps.core.guest import GUEST_COOKIE, read_guest_token
from apps.tryon.services import merge_guest as merge_guest_tryon
from apps.wishlist.models import WishlistItem
from apps.wishlist.services import merge_guest_wishlist

from .authentication import ACCESS_COOKIE, REFRESH_COOKIE, is_web_client
from .exceptions import ActiveOrders, RateLimited
from .models import SocialAccount, User
from .social import SocialProfile

SESSION_COOKIE = "rise_session"
ACCESS_EXP_COOKIE = "rise_access_exp"
REFRESH_COOKIE_PATH = "/api/v1/auth"
LOGIN_FAILURES_LIMIT = 5
LOGIN_LOCK_SECONDS = 15 * 60


def set_auth_cookies(response: Response, refresh: RefreshToken) -> None:
    access = refresh.access_token
    secure = settings.AUTH_COOKIE_SECURE
    access_age = int(settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"].total_seconds())
    refresh_age = int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds())
    response.set_cookie(ACCESS_COOKIE, str(access), max_age=access_age, httponly=True, secure=secure, samesite="Lax")
    response.set_cookie(
        REFRESH_COOKIE,
        str(refresh),
        max_age=refresh_age,
        httponly=True,
        secure=secure,
        samesite="Lax",
        path=REFRESH_COOKIE_PATH,
    )
    # Не секреты: по ним сайт понимает, что покупатель вошёл и когда обновить токен.
    response.set_cookie(SESSION_COOKIE, "1", max_age=refresh_age, secure=secure, samesite="Lax")
    response.set_cookie(ACCESS_EXP_COOKIE, str(access["exp"]), max_age=refresh_age, secure=secure, samesite="Lax")


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE)
    response.delete_cookie(REFRESH_COOKIE, path=REFRESH_COOKIE_PATH)
    response.delete_cookie(SESSION_COOKIE)
    response.delete_cookie(ACCESS_EXP_COOKIE)


def login_response(request, user: User, serializer_class, status: int = 200) -> Response:
    """Ответ на успешный вход: гостевые корзина и избранное переходят к покупателю.

    Сайт получает токены в httpOnly-cookie, приложение — в теле ответа.
    """
    guest_token = read_guest_token(request)
    merge_guest_cart(guest_token, user)
    merge_guest_wishlist(guest_token, user)
    merge_guest_tryon(guest_token, user)

    refresh = RefreshToken.for_user(user)
    user.last_login = timezone.now()
    user.save(update_fields=["last_login"])
    body = {"user": serializer_class(user).data}
    if is_web_client(request):
        response = Response(body, status=status)
        set_auth_cookies(response, refresh)
        response.delete_cookie(GUEST_COOKIE)
    else:
        response = Response({**body, "access": str(refresh.access_token), "refresh": str(refresh)}, status=status)
    return response


def check_login_lock(phone: str) -> None:
    locked_until = cache.get(f"login:lock:{phone}")
    if locked_until and locked_until > time.time():
        raise RateLimited(
            int(locked_until - time.time()),
            "Слишком много неверных попыток. Попробуйте через 15 минут или восстановите пароль.",
        )


def register_login_failure(phone: str) -> None:
    key = f"login:fail:{phone}"
    failures = cache.get(key, 0) + 1
    cache.set(key, failures, timeout=LOGIN_LOCK_SECONDS)
    if failures >= LOGIN_FAILURES_LIMIT:
        cache.set(f"login:lock:{phone}", time.time() + LOGIN_LOCK_SECONDS, timeout=LOGIN_LOCK_SECONDS)
        cache.delete(key)


def clear_login_failures(phone: str) -> None:
    cache.delete_many([f"login:fail:{phone}", f"login:lock:{phone}"])


@transaction.atomic
def social_login(provider: str, profile: SocialProfile, current_user: User | None) -> User:
    """Находит покупателя по входу через сервис или создаёт нового.

    Если покупатель уже вошёл, сервис привязывается к его аккаунту — так появляется второй способ входа.
    """
    account = SocialAccount.objects.select_related("user").filter(provider=provider, uid=profile.uid).first()
    if account:
        if account.user.is_active:
            if account.display_name != profile.display_name:
                account.display_name = profile.display_name
                account.save(update_fields=["display_name"])
            return account.user
        account.delete()

    user = current_user if current_user and current_user.is_authenticated else None
    if user is None:
        user = User.objects.create_user(
            phone=None, first_name=profile.first_name[:150], last_name=profile.last_name[:150], email=profile.email
        )
    SocialAccount.objects.create(user=user, provider=provider, uid=profile.uid, display_name=profile.display_name)
    return user


@transaction.atomic
def attach_phone(user: User, phone: str) -> User:
    """Подтверждённый телефон. Если номер уже у другого покупателя — аккаунты объединяются в его аккаунт."""
    owner = User.objects.filter(phone=phone, is_active=True).exclude(pk=user.pk).first()
    if owner is None:
        user.phone = phone
        user.phone_verified_at = timezone.now()
        user.save(update_fields=["phone", "phone_verified_at"])
        return user
    merge_users(source=user, target=owner)
    if not owner.phone_verified_at:
        owner.phone_verified_at = timezone.now()
        owner.save(update_fields=["phone_verified_at"])
    return owner


def merge_users(source: User, target: User) -> None:
    SocialAccount.objects.filter(user=source).update(user=target)
    source.addresses.update(user=target)
    source_cart = Cart.objects.filter(user=source).first()
    if source_cart:
        source_cart.user = None
        source_cart.guest_token = uuid.uuid4()
        source_cart.save(update_fields=["user", "guest_token"])
        merge_guest_cart(source_cart.guest_token, target)
    for item in WishlistItem.objects.filter(user=source):
        if WishlistItem.objects.filter(user=target, product=item.product).exists():
            item.delete()
        else:
            item.user = target
            item.save(update_fields=["user"])
    anonymize(source)


def anonymize(user: User) -> None:
    """Удаление аккаунта: персональные данные стираются, запись остаётся для истории заказов.

    Пока есть заказ в работе, удалить нельзя: курьеру нужны имя, телефон и адрес.
    В завершённых заказах контакты и адрес стираются; суммы и состав остаются для учёта.
    """
    from apps.orders.models import Order

    closed = (Order.Status.DELIVERED, Order.Status.CANCELLED, Order.Status.RETURNED)
    if Order.objects.filter(user=user).exclude(status__in=closed).exists():
        raise ActiveOrders()
    Order.objects.filter(user=user).update(
        contact_name="", phone="", city="", street="", house="", apartment="", landmark="", comment=""
    )
    user.phone = None
    user.phone_verified_at = None
    user.email = ""
    user.first_name = ""
    user.last_name = ""
    user.is_active = False
    user.set_unusable_password()
    user.save()
    user.social_accounts.all().delete()
    user.addresses.all().delete()
    Cart.objects.filter(user=user).delete()
    WishlistItem.objects.filter(user=user).delete()
