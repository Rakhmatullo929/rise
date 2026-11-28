"""Проверка входа через Google и Telegram. Данные от клиента не принимаются на веру."""

import hashlib
import hmac
import time
from dataclasses import dataclass

import jwt
from django.conf import settings
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

from .exceptions import InvalidCredentials, ProviderNotConfigured

TELEGRAM_MAX_AGE = 24 * 60 * 60


@dataclass
class SocialProfile:
    uid: str
    display_name: str
    first_name: str = ""
    last_name: str = ""
    email: str = ""


def verify_google(token: str) -> SocialProfile:
    """ID-токен от Google Sign-In: подпись, срок и получатель — один из наших client id."""
    if not settings.GOOGLE_CLIENT_IDS:
        raise ProviderNotConfigured()
    try:
        payload = id_token.verify_oauth2_token(token, google_requests.Request(), audience=settings.GOOGLE_CLIENT_IDS)
    except ValueError as exc:
        raise InvalidCredentials("Google не подтвердил вход.") from exc
    if payload.get("iss") not in ("accounts.google.com", "https://accounts.google.com"):
        raise InvalidCredentials("Google не подтвердил вход.")
    return SocialProfile(
        uid=payload["sub"],
        display_name=payload.get("name") or payload.get("email", ""),
        first_name=payload.get("given_name", ""),
        last_name=payload.get("family_name", ""),
        email=payload.get("email", "") if payload.get("email_verified") else "",
    )


APPLE_KEYS_URL = "https://appleid.apple.com/auth/keys"


def verify_apple(token: str, first_name: str = "", last_name: str = "") -> SocialProfile:
    """Identity token из «Войти с Apple»: подпись ключом Apple, срок, издатель и получатель — наш bundle id.

    Имя Apple присылает приложению только при первом входе, поэтому оно приходит отдельно от токена.
    """
    if not settings.APPLE_CLIENT_IDS:
        raise ProviderNotConfigured()
    try:
        payload = id_token.verify_token(
            token, google_requests.Request(), audience=settings.APPLE_CLIENT_IDS, certs_url=APPLE_KEYS_URL
        )
    except (ValueError, jwt.PyJWTError) as exc:
        raise InvalidCredentials("Apple не подтвердил вход.") from exc
    if payload.get("iss") != "https://appleid.apple.com":
        raise InvalidCredentials("Apple не подтвердил вход.")
    name = " ".join(part for part in (first_name, last_name) if part)
    email = payload.get("email", "") if str(payload.get("email_verified")).lower() == "true" else ""
    return SocialProfile(
        uid=payload["sub"], display_name=name or email, first_name=first_name, last_name=last_name, email=email
    )


def verify_telegram(data: dict) -> SocialProfile:
    """Данные Telegram Login: HMAC-SHA256 от полей с ключом SHA256(токен бота), не старше суток."""
    if not settings.TELEGRAM_BOT_TOKEN:
        raise ProviderNotConfigured()
    fields = {key: str(value) for key, value in data.items() if key != "hash" and value is not None}
    check_string = "\n".join(f"{key}={fields[key]}" for key in sorted(fields))
    secret = hashlib.sha256(settings.TELEGRAM_BOT_TOKEN.encode()).digest()
    expected = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, str(data.get("hash", ""))):
        raise InvalidCredentials("Telegram не подтвердил вход.")
    if time.time() - int(fields.get("auth_date", 0)) > TELEGRAM_MAX_AGE:
        raise InvalidCredentials("Вход через Telegram устарел. Попробуйте ещё раз.")
    name = " ".join(part for part in (fields.get("first_name"), fields.get("last_name")) if part)
    return SocialProfile(
        uid=fields["id"],
        display_name=name or fields.get("username", ""),
        first_name=fields.get("first_name", ""),
        last_name=fields.get("last_name", ""),
    )
