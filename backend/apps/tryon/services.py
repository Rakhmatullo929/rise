"""Примерочная: владелец, квоты и бюджет, кэш, запуск и выполнение примерки, ссылки на файлы."""

import hashlib
import io
import logging
import time
import uuid
from dataclasses import dataclass
from decimal import Decimal

from django.conf import settings
from django.core import signing
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone
from PIL import Image
from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError

from apps.analytics.models import Event
from apps.analytics.services import track
from apps.catalog.models import Variant
from apps.core.guest import read_guest_token

from . import providers
from .models import TryOnJob, TryOnPhoto, TryOnSettings

logger = logging.getLogger(__name__)
J = TryOnJob.Status
FILE_SALT = "tryon-file"


class TryOnError(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "tryon_error"

    def __init__(self, code: str, message: str, http_status: int | None = None):
        super().__init__(message, code)
        if http_status:
            self.status_code = http_status


def unavailable(message: str = "Примерочная временно недоступна. Попробуйте позже."):
    return TryOnError("tryon_unavailable", message, status.HTTP_503_SERVICE_UNAVAILABLE)


# ── Владелец ───────────────────────────────────────────────────────────────


@dataclass
class Owner:
    user: object | None
    guest_token: uuid.UUID | None
    new_token: bool = False

    @property
    def filter(self) -> Q:
        if self.user is not None:
            return Q(user=self.user)
        return Q(guest_token=self.guest_token) if self.guest_token else Q(pk__in=[])

    @property
    def fields(self) -> dict:
        return {"user": self.user, "guest_token": None if self.user else self.guest_token}


def owner_of(request, create: bool = False) -> Owner:
    if request.user.is_authenticated:
        return Owner(request.user, None)
    token = read_guest_token(request)
    if token is None and create:
        return Owner(None, uuid.uuid4(), new_token=True)
    return Owner(None, token)


def merge_guest(guest_token: uuid.UUID | None, user) -> None:
    """При входе фото и образы гостя переходят к покупателю."""
    if guest_token:
        TryOnPhoto.objects.filter(guest_token=guest_token).update(user=user, guest_token=None)
        TryOnJob.objects.filter(guest_token=guest_token).update(user=user, guest_token=None)


# ── Квота и бюджет ─────────────────────────────────────────────────────────


@dataclass
class Quota:
    limit: int
    used: int
    available: bool
    reason: str  # "", disabled, budget, limit
    period: str  # device или day

    @property
    def left(self) -> int:
        return max(self.limit - self.used, 0)


def spent_today() -> Decimal:
    today = timezone.localdate()
    total = TryOnJob.objects.filter(created_at__date=today).aggregate(total=Sum("cost_usd"))["total"]
    return total or Decimal(0)


def quota_for(owner: Owner) -> Quota:
    conf = TryOnSettings.load()
    charged = TryOnJob.objects.filter(owner.filter, from_cache=False, status__in=[J.QUEUED, J.RUNNING, J.DONE])
    if owner.user is not None:
        limit, period = conf.user_daily_limit, "day"
        used = charged.filter(created_at__date=timezone.localdate()).count()
    else:
        limit, period = conf.guest_limit, "device"
        used = charged.count() if owner.guest_token else 0
    reason = ""
    if not conf.enabled:
        reason = "disabled"
    elif spent_today() >= conf.daily_budget_usd:
        reason = "budget"
    elif used >= limit:
        reason = "limit"
    return Quota(limit=limit, used=used, available=not reason, reason=reason, period=period)


# ── Фото ───────────────────────────────────────────────────────────────────


def save_photo(owner: Owner, prepared) -> TryOnPhoto:
    photo = TryOnPhoto(
        **owner.fields,
        sha256=prepared.sha256,
        framing=prepared.framing,
        width=prepared.width,
        height=prepared.height,
        consent_at=timezone.now(),
    )
    photo.image.save(f"{photo.id}.jpg", ContentFile(prepared.content), save=False)
    photo.save()
    return photo


# ── Примерка ───────────────────────────────────────────────────────────────


def garment_for(variant: Variant):
    product = variant.product
    color = variant.color
    if not (product.tryon_enabled and product.tryon_category and color.tryon_asset):
        raise TryOnError("not_available", "Для этой вещи примерка пока недоступна.")
    return color


def cache_key(photo: TryOnPhoto, variant: Variant) -> str:
    """Фото + вещь (цвет и её кадр для примерки) + версия модели. Размер на картинку не влияет."""
    color = variant.color
    raw = f"{photo.sha256}|{color.pk}|{color.tryon_asset.name}|{providers.model_version()}"
    return hashlib.sha256(raw.encode()).hexdigest()


def start_job(owner: Owner, photo: TryOnPhoto, variant: Variant) -> TryOnJob:
    color = garment_for(variant)
    if variant.product.tryon_category in ("bottoms", "one-pieces") and photo.framing == TryOnPhoto.Framing.HALF:
        raise TryOnError("need_full_body", "Для этой вещи нужно фото в полный рост: чтобы были видны ноги.")
    key = cache_key(photo, variant)

    cached = TryOnJob.objects.filter(cache_key=key, status=J.DONE).exclude(result="").order_by("-created_at").first()
    if cached:
        job = TryOnJob(
            **owner.fields,
            photo=photo,
            variant=variant,
            cache_key=key,
            status=J.DONE,
            from_cache=True,
            provider=cached.provider,
            model=cached.model,
            seconds=0,
            finished_at=timezone.now(),
        )
        with cached.result.open("rb") as source:
            job.result.save(f"{job.id}.png", ContentFile(source.read()), save=False)
        job.save()
        return job

    quota = quota_for(owner)
    if quota.reason == "limit":
        message = (
            "Бесплатные примерки закончились. Войдите, чтобы примерять дальше."
            if owner.user is None
            else "На сегодня примерки закончились. Приходите завтра."
        )
        raise TryOnError("quota_exceeded", message, status.HTTP_429_TOO_MANY_REQUESTS)
    if not quota.available:
        raise unavailable()

    job = TryOnJob.objects.create(**owner.fields, photo=photo, variant=variant, cache_key=key)
    track(Event.Name.TRYON_START, owner.user, product_slug=variant.product.slug)
    logger.info("Примерка %s: %s, цвет %s", job.id, variant.product.slug, color.pk)
    from .tasks import run_tryon

    transaction.on_commit(lambda: run_tryon.delay(str(job.id)))
    return job


def _garment_bytes(color) -> bytes:
    with color.tryon_asset.open("rb") as file:
        image = Image.open(file)
        image.load()
    buffer = io.BytesIO()
    image.convert("RGBA").save(buffer, "PNG")
    return buffer.getvalue()


def run_job(job_id: str) -> TryOnJob | None:
    """Выполняет примерку: основной провайдер с одним повтором, затем запасной. Ошибка не списывает лимит."""
    updated = TryOnJob.objects.filter(pk=job_id, status=J.QUEUED).update(status=J.RUNNING)
    if not updated:
        return None
    job = TryOnJob.objects.select_related("photo", "variant__product", "variant__color").get(pk=job_id)
    started = time.monotonic()
    with job.photo.image.open("rb") as file:
        person = file.read()
    garment = _garment_bytes(job.variant.color)
    category = job.variant.product.tryon_category

    errors = []
    for index, name in enumerate(providers.chain()):
        try:
            provider = providers.PROVIDERS[name]()
        except providers.ProviderUnavailable as error:
            errors.append(f"{name}: {error}")
            continue
        tries = 2 if index == 0 else 1
        for attempt in range(tries):
            job.attempts += 1
            try:
                generated = provider.generate(person, garment, category)
            except (providers.ProviderError, Exception) as error:
                logger.warning("Примерка %s: %s, попытка %s: %s", job.id, name, attempt + 1, error)
                errors.append(f"{name}: {error}")
                continue
            return _finish(job, provider, generated, time.monotonic() - started)

    job.status = J.FAILED
    job.error_code = "provider_failed"
    job.error = "; ".join(errors)[:300]
    job.seconds = time.monotonic() - started
    job.finished_at = timezone.now()
    job.save()
    return job


def _finish(job: TryOnJob, provider, generated, seconds: float) -> TryOnJob:
    current = TryOnJob.objects.filter(pk=job.pk).values_list("status", flat=True).first()
    job.provider = provider.name
    job.model = provider.model
    job.cost_usd = generated.cost_usd
    job.seconds = seconds
    job.finished_at = timezone.now()
    if current != J.RUNNING:
        # Покупатель отменил, пока шла генерация: результат не сохраняем, но расход учитываем.
        TryOnJob.objects.filter(pk=job.pk).update(
            cost_usd=job.cost_usd, provider=job.provider, model=job.model, attempts=job.attempts
        )
        return job
    job.result.save(f"{job.id}.png", ContentFile(generated.image), save=False)
    job.status = J.DONE
    job.save()
    track(Event.Name.TRYON_DONE, job.user, product_slug=job.variant.product.slug if job.variant else "")
    if job.user_id:
        from apps.devices import push

        push.send(job.user, "Rise", "Образ готов — посмотрите, как сидит вещь.", {"type": "look", "id": str(job.id)})
    return job


def cancel_or_delete(job: TryOnJob) -> None:
    if job.status in (J.QUEUED, J.RUNNING):
        TryOnJob.objects.filter(pk=job.pk).update(status=J.CANCELLED, finished_at=timezone.now())
    else:
        job.delete()


def purge_expired() -> int:
    count = 0
    for photo in TryOnPhoto.objects.filter(expires_at__lt=timezone.now()):
        photo.delete()
        count += 1
    return count


# ── Подписанные ссылки ─────────────────────────────────────────────────────


def file_url(kind: str, obj_id) -> str:
    token = signing.TimestampSigner(salt=FILE_SALT).sign(f"{kind}:{obj_id}")
    return f"/api/v1/tryon/files/{token}"


def resolve_file(token: str):
    try:
        value = signing.TimestampSigner(salt=FILE_SALT).unsign(token, max_age=settings.TRYON_LINK_SECONDS)
    except signing.BadSignature as error:
        raise ValidationError({"token": ["Ссылка устарела."]}) from error
    kind, obj_id = value.split(":", 1)
    if kind == "photo":
        photo = TryOnPhoto.objects.filter(pk=obj_id).first()
        return photo.image if photo else None
    job = TryOnJob.objects.filter(pk=obj_id, status=J.DONE).first()
    return job.result if job else None
