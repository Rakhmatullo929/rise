"""Отправка SMS. Провайдер выбирается настройкой SMS_PROVIDER: console или eskiz."""

import logging
from dataclasses import dataclass

import httpx
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)


class SmsError(Exception):
    """SMS не отправлено."""


@dataclass
class SentSms:
    phone: str
    text: str


class ConsoleSms:
    """Разработка и тесты: SMS не уходит, текст пишется в лог и в outbox."""

    outbox: list[SentSms] = []

    def send(self, phone: str, text: str) -> None:
        self.outbox.append(SentSms(phone, text))
        logger.warning("SMS на %s: %s", phone, text)


class EskizSms:
    """Eskiz.uz: токен по email и паролю живёт 30 дней, храним его в кеше.

    Тексты SMS нужно заранее согласовать в кабинете Eskiz — иначе сообщения не уйдут.
    """

    base_url = "https://notify.eskiz.uz/api"
    token_key = "eskiz:token"  # noqa: S105 — ключ кеша, не секрет

    def _login(self) -> str:
        response = httpx.post(
            f"{self.base_url}/auth/login",
            data={"email": settings.ESKIZ_EMAIL, "password": settings.ESKIZ_PASSWORD},
            timeout=10,
        )
        if response.status_code != 200:
            raise SmsError(f"Eskiz: вход не удался, HTTP {response.status_code}")
        token = response.json()["data"]["token"]
        cache.set(self.token_key, token, timeout=60 * 60 * 24 * 29)
        return token

    def send(self, phone: str, text: str) -> None:
        token = cache.get(self.token_key) or self._login()
        for attempt in range(2):
            response = httpx.post(
                f"{self.base_url}/message/sms/send",
                data={"mobile_phone": phone.lstrip("+"), "message": text, "from": settings.ESKIZ_SENDER},
                headers={"Authorization": f"Bearer {token}"},
                timeout=10,
            )
            if response.status_code == 401 and attempt == 0:
                token = self._login()
                continue
            if response.status_code >= 400:
                raise SmsError(f"Eskiz: HTTP {response.status_code} {response.text[:200]}")
            return


def get_sms_provider():
    return EskizSms() if settings.SMS_PROVIDER == "eskiz" else ConsoleSms()
