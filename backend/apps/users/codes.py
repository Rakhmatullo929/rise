"""Коды из SMS: выдача с лимитами и проверка с ограничением попыток."""

import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.core import signing
from django.utils import timezone
from django.utils.translation import get_language

from apps.core.sms import SmsError, get_sms_provider

from .exceptions import CodeExpired, CodeInvalid, RateLimited, SmsFailed, TooManyAttempts
from .models import PhoneCode

CODE_TTL = timedelta(minutes=5)
RESEND_AFTER = timedelta(seconds=60)
MAX_PER_PHONE_HOUR = 5
MAX_PER_IP_HOUR = 20
MAX_ATTEMPTS = 5
STEP_TOKEN_MAX_AGE = 15 * 60

TEXTS = {
    "ru": "Rise: код подтверждения {code}. Никому не сообщайте его.",
    "uz": "Rise: tasdiqlash kodi {code}. Uni hech kimga aytmang.",
    "en": "Rise: your verification code is {code}. Do not share it.",
}


def _hash(code: str) -> str:
    return hmac.new(settings.SECRET_KEY.encode(), code.encode(), hashlib.sha256).hexdigest()


def send_code(phone: str, purpose: str, ip: str | None) -> dict:
    now = timezone.now()
    last = PhoneCode.objects.filter(phone=phone).order_by("-created_at").first()
    if last and now - last.created_at < RESEND_AFTER:
        raise RateLimited(int((RESEND_AFTER - (now - last.created_at)).total_seconds()) + 1)
    hour_ago = now - timedelta(hours=1)
    if PhoneCode.objects.filter(phone=phone, created_at__gte=hour_ago).count() >= MAX_PER_PHONE_HOUR:
        raise RateLimited(3600, "На этот номер отправлено слишком много кодов. Попробуйте через час.")
    if ip and PhoneCode.objects.filter(ip=ip, created_at__gte=hour_ago).count() >= MAX_PER_IP_HOUR:
        raise RateLimited(3600, "Слишком много запросов с этого адреса. Попробуйте через час.")

    code = f"{secrets.randbelow(1_000_000):06d}"
    PhoneCode.objects.create(phone=phone, purpose=purpose, code_hash=_hash(code), ip=ip, expires_at=now + CODE_TTL)
    lang = (get_language() or "ru")[:2]
    try:
        get_sms_provider().send(phone, TEXTS.get(lang, TEXTS["ru"]).format(code=code))
    except SmsError as exc:
        raise SmsFailed() from exc
    return {"expires_in": int(CODE_TTL.total_seconds()), "resend_in": int(RESEND_AFTER.total_seconds())}


def check_code(phone: str, purpose: str, code: str) -> None:
    record = (
        PhoneCode.objects.filter(phone=phone, purpose=purpose, used_at__isnull=True).order_by("-created_at").first()
    )
    if record is None or record.expires_at < timezone.now():
        raise CodeExpired()
    if record.attempts >= MAX_ATTEMPTS:
        raise TooManyAttempts()
    if not hmac.compare_digest(record.code_hash, _hash(code.strip())):
        record.attempts += 1
        record.save(update_fields=["attempts"])
        left = MAX_ATTEMPTS - record.attempts
        if left == 0:
            raise TooManyAttempts()
        raise CodeInvalid(f"Неверный код. Осталось попыток: {left}.")
    record.used_at = timezone.now()
    record.save(update_fields=["used_at"])


def step_token(phone: str, purpose: str) -> str:
    """Подтверждение, что код верный: с ним можно сделать следующий шаг в течение 15 минут."""
    return signing.dumps({"phone": phone, "purpose": purpose}, salt="rise.phone-step")


def read_step_token(token: str, purpose: str) -> str:
    try:
        data = signing.loads(token, salt="rise.phone-step", max_age=STEP_TOKEN_MAX_AGE)
    except signing.BadSignature as exc:
        raise CodeExpired("Подтверждение устарело. Запросите код заново.") from exc
    if data.get("purpose") != purpose:
        raise CodeExpired("Подтверждение не подходит. Запросите код заново.")
    return data["phone"]
