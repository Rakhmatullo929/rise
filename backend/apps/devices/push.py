"""Push через Firebase Cloud Messaging (HTTP v1): и Android, и iOS (через APNs-ключ в Firebase).

Без FCM_PROJECT_ID и ключа сервисного аккаунта push не отправляются — только пишутся в лог.
"""

import json
import logging

import httpx
from django.conf import settings

from .models import Device

logger = logging.getLogger(__name__)
SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
_credentials = None


def _access_token() -> str:
    global _credentials
    from google.auth.transport.requests import Request
    from google.oauth2 import service_account

    if _credentials is None:
        info = json.loads(settings.FCM_SERVICE_ACCOUNT_JSON)
        _credentials = service_account.Credentials.from_service_account_info(info, scopes=[SCOPE])
    if not _credentials.valid:
        _credentials.refresh(Request())
    return _credentials.token


def configured() -> bool:
    return bool(settings.FCM_PROJECT_ID and settings.FCM_SERVICE_ACCOUNT_JSON)


def send(user, title: str, body: str, data: dict | None = None, marketing: bool = False) -> int:
    """Отправляет на все устройства покупателя. Рекламные — только тем, кто согласился. Возвращает число доставок."""
    devices = Device.objects.filter(user=user)
    if marketing:
        devices = devices.filter(marketing=True)
    if not devices.exists():
        return 0
    if not configured():
        logger.warning("Push %s: %s — %s (FCM не настроен)", user, title, body)
        return 0
    url = f"https://fcm.googleapis.com/v1/projects/{settings.FCM_PROJECT_ID}/messages:send"
    headers = {"Authorization": f"Bearer {_access_token()}"}
    sent = 0
    for device in devices:
        message = {
            "token": device.token,
            "notification": {"title": title, "body": body},
            "data": {key: str(value) for key, value in (data or {}).items()},
            "apns": {"payload": {"aps": {"sound": "default"}}},
        }
        response = httpx.post(url, json={"message": message}, headers=headers, timeout=10)
        if response.status_code == 404 or "UNREGISTERED" in response.text:
            device.delete()  # приложение удалено или токен сменился
        elif response.status_code >= 400:
            logger.error("Push не отправлен: HTTP %s %s", response.status_code, response.text[:200])
        else:
            sent += 1
    return sent
