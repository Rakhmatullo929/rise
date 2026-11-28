from decimal import Decimal
from io import StringIO

import pytest
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.ops import alerts
from apps.tryon.models import TryOnSettings
from apps.users.models import User


@pytest.fixture
def telegram(settings, monkeypatch):
    settings.TELEGRAM_BOT_TOKEN = "123:abc"
    settings.TELEGRAM_OPS_CHAT_ID = "-100"
    sent = []

    class Answer:
        status_code = 200

    monkeypatch.setattr(alerts.httpx, "post", lambda url, json, timeout: sent.append(json["text"]) or Answer())
    return sent


def test_test_alert_reaches_chat(db, telegram):
    call_command("send_test_alert", stdout=StringIO())
    assert telegram and "тестовое оповещение" in telegram[0]


def test_same_alert_is_not_repeated_within_hour(db, telegram):
    assert alerts.send("k", "одно и то же")
    assert not alerts.send("k", "одно и то же")
    assert len(telegram) == 1


def test_tryon_budget_alert(db, telegram, monkeypatch):
    TryOnSettings.objects.create(pk=1, daily_budget_usd=Decimal("10"))
    monkeypatch.setattr("apps.tryon.services.spent_today", lambda: Decimal("8.5"))
    assert any("примерочная потратила" in text for text in alerts.run_checks())


def test_stuck_unpaid_orders_alert(db, telegram):
    from apps.delivery.models import DeliveryMethod
    from apps.orders.models import Order

    method = DeliveryMethod.objects.create(code="pickup", kind="pickup", name_ru="Самовывоз")
    Order.objects.create(
        status="awaiting_payment",
        payment_method="online",
        contact_name="A",
        phone="+998900000000",
        delivery_method=method,
        subtotal=1,
        total=1,
    )
    Order.objects.update(created_at=timezone.now() - timezone.timedelta(hours=2))
    texts = [text for _, text in alerts.check_payments()]
    assert any("ждут оплату дольше срока" in text for text in texts)


@override_settings(BACKUP_EXPECTED=True)
def test_missing_backup_alert(db, settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path)
    assert alerts.check_backup()[0][0] == "backup:missing"
    (tmp_path / ".backup-ok").write_text("ok")
    assert alerts.check_backup() == []


def test_admin_2fa_command_creates_device(db):
    from django_otp.plugins.otp_totp.models import TOTPDevice

    user = User.objects.create_user(phone="+998901112299", is_staff=True)
    out = StringIO()
    call_command("admin_2fa", "+998901112299", stdout=out)
    assert TOTPDevice.objects.filter(user=user, confirmed=True).count() == 1
    assert "otpauth://totp/" in out.getvalue()


def test_external_clients_are_rate_limited(db, monkeypatch):
    from django.core.cache import cache

    from apps.core.throttling import ClientRateThrottle

    monkeypatch.setattr(ClientRateThrottle, "THROTTLE_RATES", {"client": "3/min"})
    cache.clear()
    external = APIClient(HTTP_X_FORWARDED_FOR="203.0.113.5")
    codes = [external.get("/api/v1/catalog/categories").status_code for _ in range(4)]
    assert codes[-1] == 429
    internal = APIClient()  # сайт изнутри Docker — без X-Forwarded-For
    assert all(internal.get("/api/v1/catalog/categories").status_code == 200 for _ in range(5))
