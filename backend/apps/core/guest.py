"""Гость — покупатель без входа. Его корзину и избранное связывает токен гостя.

Сайт хранит токен в httpOnly-cookie rise_guest, приложение — передаёт в заголовке X-Guest-Token.
"""

import uuid

from django.conf import settings

GUEST_COOKIE = "rise_guest"
GUEST_HEADER = "HTTP_X_GUEST_TOKEN"


def read_guest_token(request) -> uuid.UUID | None:
    raw = request.META.get(GUEST_HEADER) or request.COOKIES.get(GUEST_COOKIE)
    try:
        return uuid.UUID(str(raw)) if raw else None
    except ValueError:
        return None


def remember_guest_token(response, token: uuid.UUID) -> None:
    """Отдаёт токен гостя приложению в заголовке и сайту в cookie."""
    response["X-Guest-Token"] = str(token)
    response.set_cookie(
        GUEST_COOKIE,
        str(token),
        max_age=60 * 60 * 24 * 365,
        httponly=True,
        secure=settings.AUTH_COOKIE_SECURE,
        samesite="Lax",
    )
