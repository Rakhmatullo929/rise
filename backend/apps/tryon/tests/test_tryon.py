import io
import time
from decimal import Decimal
from pathlib import Path

import pytest
from django.core.files.storage import storages
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from apps.catalog.models import ProductColor, Variant
from apps.catalog.tests import factories as f
from apps.tryon import providers, services
from apps.tryon.models import TryOnJob, TryOnPhoto, TryOnSettings
from apps.tryon.tasks import purge_expired
from apps.users.models import User

DEMO = Path(__file__).resolve().parents[4] / "docs" / "design" / "demo-images"


def person_bytes(crop_half: bool = False, twice: bool = False, size: int | None = None) -> bytes:
    image = Image.open(DEMO / "fitting-full-body.webp").convert("RGB")
    if crop_half:
        image = image.crop((0, 0, image.width, image.height // 2))
    if twice:
        pair = Image.new("RGB", (image.width * 2, image.height))
        pair.paste(image, (0, 0))
        pair.paste(image, (image.width, 0))
        image = pair
    if size:
        image.thumbnail((size, size))
    buffer = io.BytesIO()
    image.save(buffer, "JPEG")
    return buffer.getvalue()


def garment_bytes_large() -> bytes:
    image = Image.open(DEMO / "tee-form-black.webp").convert("RGB").resize((900, 1200))
    buffer = io.BytesIO()
    image.save(buffer, "JPEG")
    return buffer.getvalue()


def garment_file(name="tee-form-black.webp"):
    return SimpleUploadedFile(name, (DEMO / name).read_bytes(), content_type="image/webp")


@pytest.fixture
def items(db):
    cat = f.category("tees", size_scale=f.scale())
    tee = f.product("tee", cat, 190_000, colors=("black", "white"), tryon_enabled=True, tryon_category="tops")
    for pc in ProductColor.objects.filter(product=tee):
        pc.tryon_asset = garment_file()
        pc.save()
    pants = f.product("pants", cat, 300_000, tryon_enabled=True, tryon_category="bottoms")
    pc = ProductColor.objects.get(product=pants)
    pc.tryon_asset = garment_file("trousers-fold-black.webp")
    pc.save()
    shoes = f.product("shoes", cat, 500_000)
    return {
        "tee_black": Variant.objects.get(product=tee, color__color__slug="black", size__value="M"),
        "tee_black_l": Variant.objects.get(product=tee, color__color__slug="black", size__value="L"),
        "tee_white": Variant.objects.get(product=tee, color__color__slug="white", size__value="M"),
        "pants": Variant.objects.get(product=pants, size__value="M"),
        "shoes": Variant.objects.get(product=shoes, size__value="M"),
    }


def upload(client, content=None, consent=True):
    file = SimpleUploadedFile("me.jpg", content or person_bytes(), content_type="image/jpeg")
    return client.post("/api/v1/tryon/photos", {"image": file, "consent": consent}, format="multipart")


def guest() -> APIClient:
    """Гость: токен устройства из первого ответа сервера передаётся дальше в заголовке."""
    client = APIClient()
    client.guest_token = None
    return client


def guest_upload(client, **kwargs):
    response = upload(client, **kwargs)
    token = response.headers.get("X-Guest-Token")
    if token:
        client.credentials(HTTP_X_GUEST_TOKEN=token)
    return response


def user_client(phone="+998901112233") -> tuple[APIClient, User]:
    user = User.objects.create_user(phone=phone, phone_verified_at=timezone.now())
    client = APIClient()
    client.force_authenticate(user)
    return client, user


def try_on(client, photo_id, variant, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        response = client.post("/api/v1/tryon/jobs", {"photo_id": photo_id, "variant_id": variant.pk}, format="json")
    return response


# ── Фото ───────────────────────────────────────────────────────────────────


def test_photo_needs_consent(items):
    response = upload(guest(), consent=False)
    assert response.status_code == 400 and response.json()["error"]["code"] == "consent_required"
    assert TryOnPhoto.objects.count() == 0


@pytest.mark.parametrize(
    ("content", "code"),
    [
        (lambda: garment_bytes_large(), "no_person"),
        (lambda: person_bytes(twice=True), "many_people"),
        (lambda: person_bytes(size=400), "too_small"),
        (lambda: b"not an image", "bad_format"),
    ],
)
def test_bad_photos_are_rejected_before_provider(items, content, code, monkeypatch):
    called = []
    monkeypatch.setattr(providers.FakeProvider, "generate", lambda *a: called.append(1))
    response = upload(guest(), content=content())
    assert response.status_code == 400 and response.json()["error"]["code"] == code
    assert response.json()["error"]["message"] and not called


def test_full_and_half_body_framing(items):
    client = guest()
    full = guest_upload(client).json()
    half = guest_upload(client, content=person_bytes(crop_half=True)).json()
    assert (full["framing"], half["framing"]) == ("full", "half")


def test_trousers_need_full_body_photo(items, django_capture_on_commit_callbacks):
    client = guest()
    half = guest_upload(client, content=person_bytes(crop_half=True)).json()
    response = try_on(client, half["id"], items["pants"], django_capture_on_commit_callbacks)
    assert response.status_code == 400 and response.json()["error"]["code"] == "need_full_body"


# ── Примерка, кэш, квоты ───────────────────────────────────────────────────


def test_try_on_flow_and_cache(items, django_capture_on_commit_callbacks):
    client = guest()
    photo = guest_upload(client).json()
    response = try_on(client, photo["id"], items["tee_black"], django_capture_on_commit_callbacks)
    assert response.status_code == 202
    job = client.get(f"/api/v1/tryon/jobs/{response.json()['id']}").json()
    assert job["status"] == "done" and job["result_url"] and job["product"]["slug"] == "tee"
    image = client.get(job["result_url"])
    assert image.status_code == 200 and image["Content-Type"] == "image/png"

    # Та же вещь другого размера — из кэша, быстро и без списания.
    started = time.monotonic()
    again = try_on(client, photo["id"], items["tee_black_l"], django_capture_on_commit_callbacks)
    assert again.status_code == 200 and again.json()["from_cache"] and again.json()["status"] == "done"
    assert time.monotonic() - started < 1
    quota = client.get("/api/v1/tryon/quota").json()
    assert (quota["used"], quota["left"], quota["period"]) == (1, 2, "device")


def test_guest_limit_and_user_daily_limit(items, django_capture_on_commit_callbacks):
    TryOnSettings.objects.create(pk=1, guest_limit=1, user_daily_limit=1)
    client = guest()
    photo = guest_upload(client).json()
    assert try_on(client, photo["id"], items["tee_black"], django_capture_on_commit_callbacks).status_code == 202
    blocked = try_on(client, photo["id"], items["tee_white"], django_capture_on_commit_callbacks)
    assert blocked.status_code == 429 and blocked.json()["error"]["code"] == "quota_exceeded"

    # Чёрная футболка на том же фото уже есть в кэше — не тратит лимит; белая тратит единственную примерку дня.
    user, _ = user_client()
    photo = upload(user).json()
    assert try_on(user, photo["id"], items["tee_black"], django_capture_on_commit_callbacks).status_code == 200
    assert try_on(user, photo["id"], items["tee_white"], django_capture_on_commit_callbacks).status_code == 202
    pants = try_on(user, photo["id"], items["pants"], django_capture_on_commit_callbacks)
    assert pants.status_code == 429


def test_daily_budget_stops_new_generations(items, django_capture_on_commit_callbacks):
    TryOnSettings.objects.create(pk=1, daily_budget_usd=Decimal("1.00"))
    client = guest()
    photo = guest_upload(client).json()
    TryOnJob.objects.create(
        photo_id=photo["id"], variant=items["shoes"], cache_key="x", status="done", cost_usd=Decimal("1.00")
    )
    response = try_on(client, photo["id"], items["tee_black"], django_capture_on_commit_callbacks)
    assert response.status_code == 503 and response.json()["error"]["code"] == "tryon_unavailable"
    assert client.get("/api/v1/tryon/quota").json()["reason"] == "budget"


def test_items_without_tryon_are_refused(items, django_capture_on_commit_callbacks):
    client = guest()
    photo = guest_upload(client).json()
    response = try_on(client, photo["id"], items["shoes"], django_capture_on_commit_callbacks)
    assert response.json()["error"]["code"] == "not_available"


def test_retry_then_fallback_then_error_without_charge(
    items, settings, monkeypatch, django_capture_on_commit_callbacks
):
    settings.TRYON_FALLBACK_PROVIDER = "gemini"
    settings.GEMINI_API_KEY, settings.GEMINI_MODEL = "k", "m"
    calls = []

    def broken(self, *args):
        calls.append(self.name)
        raise providers.ProviderError("down")

    monkeypatch.setattr(providers.FakeProvider, "generate", broken)
    monkeypatch.setattr(providers.GeminiProvider, "generate", broken)
    client = guest()
    photo = guest_upload(client).json()
    job_id = try_on(client, photo["id"], items["tee_black"], django_capture_on_commit_callbacks).json()["id"]
    job = client.get(f"/api/v1/tryon/jobs/{job_id}").json()
    assert calls == ["fake", "fake", "gemini"]
    assert job["status"] == "failed" and job["error"]["code"] == "provider_failed"
    assert client.get("/api/v1/tryon/quota").json()["used"] == 0

    def gemini_ok(self, person, garment, category):
        return providers.Generated(person, Decimal("0.04"), {})

    monkeypatch.setattr(providers.GeminiProvider, "generate", gemini_ok)
    job_id = try_on(client, photo["id"], items["tee_white"], django_capture_on_commit_callbacks).json()["id"]
    done = TryOnJob.objects.get(pk=job_id)
    assert (done.status, done.provider, done.cost_usd) == ("done", "gemini", Decimal("0.0400"))


# ── Приватность ────────────────────────────────────────────────────────────


def test_strangers_cannot_reach_photos_or_looks(items, django_capture_on_commit_callbacks):
    owner = guest()
    photo = guest_upload(owner).json()
    job = try_on(owner, photo["id"], items["tee_black"], django_capture_on_commit_callbacks).json()
    stranger, _ = user_client()
    assert stranger.get(f"/api/v1/tryon/photos/{photo['id']}").status_code == 404
    assert stranger.get(f"/api/v1/tryon/jobs/{job['id']}").status_code == 404
    assert stranger.get("/api/v1/tryon/looks").json() == []
    # Файлы не лежат в публичном /media.
    assert not TryOnPhoto.objects.get().image.url.startswith("/media/")


def test_signed_link_expires_after_10_minutes(items, monkeypatch):
    client = guest()
    url = guest_upload(client).json()["url"]
    assert APIClient().get(url).status_code == 200
    real = time.time
    monkeypatch.setattr(time, "time", lambda: real() + 601)
    assert APIClient().get(url).status_code == 400
    forged = url[:-3] + "abc"
    monkeypatch.setattr(time, "time", real)
    assert APIClient().get(forged).status_code == 400


def test_deleting_photo_removes_files_and_looks(items, django_capture_on_commit_callbacks):
    client = guest()
    photo = guest_upload(client).json()
    try_on(client, photo["id"], items["tee_black"], django_capture_on_commit_callbacks)
    stored = [TryOnPhoto.objects.get().image.name, TryOnJob.objects.get().result.name]
    storage = storages["private"]
    assert all(storage.exists(name) for name in stored)
    assert client.delete(f"/api/v1/tryon/photos/{photo['id']}").status_code == 204
    assert TryOnJob.objects.count() == 0
    assert not any(storage.exists(name) for name in stored)


def test_expired_files_are_purged(items, django_capture_on_commit_callbacks):
    client = guest()
    photo = guest_upload(client).json()
    try_on(client, photo["id"], items["tee_black"], django_capture_on_commit_callbacks)
    names = [TryOnPhoto.objects.get().image.name, TryOnJob.objects.get().result.name]
    TryOnPhoto.objects.update(expires_at=timezone.now() - timezone.timedelta(minutes=1))
    assert purge_expired() == 1
    assert not any(storages["private"].exists(name) for name in names)


def test_cancel_running_job_keeps_no_result(items, django_capture_on_commit_callbacks):
    client = guest()
    guest_upload(client)
    owner = services.Owner(None, TryOnPhoto.objects.get().guest_token)
    job = services.start_job(owner, TryOnPhoto.objects.get(), items["tee_black"])  # без on_commit — не запущена
    assert client.delete(f"/api/v1/tryon/jobs/{job.pk}").status_code == 204
    assert services.run_job(str(job.pk)) is None
    assert TryOnJob.objects.get(pk=job.pk).status == "cancelled"


def test_guest_looks_move_to_account_on_login(items, django_capture_on_commit_callbacks):
    from apps.users.tests.test_auth import register

    client = guest()
    photo = guest_upload(client).json()
    try_on(client, photo["id"], items["tee_black"], django_capture_on_commit_callbacks)
    register(client)
    user = User.objects.get(phone="+998901234567")
    assert TryOnJob.objects.filter(user=user).count() == 1 and TryOnPhoto.objects.filter(user=user).count() == 1


def test_admin_stats_page(items, admin_client, django_capture_on_commit_callbacks):
    client = guest()
    photo = guest_upload(client).json()
    try_on(client, photo["id"], items["tee_black"], django_capture_on_commit_callbacks)
    page = admin_client.get("/admin/tryon/tryonjob/stats/")
    assert page.status_code == 200 and "fake" in page.content.decode()
    assert admin_client.get("/admin/tryon/tryonsettings/").status_code == 200
