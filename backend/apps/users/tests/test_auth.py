import hashlib
import hmac
import re
import time
from datetime import timedelta
from unittest import mock

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core.sms import ConsoleSms
from apps.users.models import PhoneCode, SocialAccount, User
from apps.users.social import SocialProfile

PHONE = "+998901234567"
WEB = {"HTTP_X_RISE_CLIENT": "web"}


def last_code() -> str:
    return re.search(r"\d{6}", ConsoleSms.outbox[-1].text).group()


def register(client: APIClient, phone=PHONE, password="Rise-strong-2026", **headers):
    assert client.post("/api/v1/auth/register/request-code", {"phone": phone}, **headers).status_code == 200
    token = client.post("/api/v1/auth/register/verify-code", {"phone": phone, "code": last_code()}, **headers).json()[
        "token"
    ]
    return client.post("/api/v1/auth/register/confirm", {"token": token, "password": password}, **headers)


@pytest.mark.django_db
def test_registration_confirms_phone_once_and_returns_tokens_to_app():
    response = register(APIClient())
    assert response.status_code == 201
    body = response.json()
    assert body["user"]["phone"] == PHONE and body["user"]["phone_verified"] is True
    assert body["access"] and body["refresh"]
    assert len(ConsoleSms.outbox) == 1


@pytest.mark.django_db
def test_web_gets_httponly_cookies_and_no_tokens_in_body():
    response = register(APIClient(), **WEB)
    assert "access" not in response.json() and "refresh" not in response.json()
    assert response.cookies["rise_access"]["httponly"] and response.cookies["rise_refresh"]["httponly"]
    assert response.cookies["rise_refresh"]["path"] == "/api/v1/auth"
    assert not response.cookies["rise_session"]["httponly"]


@pytest.mark.django_db
def test_login_by_password_sends_no_sms():
    register(APIClient())
    ConsoleSms.outbox.clear()
    response = APIClient().post("/api/v1/auth/login", {"phone": "90 123 45 67", "password": "Rise-strong-2026"})
    assert response.status_code == 200
    assert ConsoleSms.outbox == []


@pytest.mark.django_db
def test_resend_is_blocked_for_60_seconds():
    client = APIClient()
    client.post("/api/v1/auth/register/request-code", {"phone": PHONE})
    response = client.post("/api/v1/auth/register/request-code", {"phone": PHONE})
    assert response.status_code == 429
    assert int(response["Retry-After"]) <= 60
    assert len(ConsoleSms.outbox) == 1


@pytest.mark.django_db
def test_five_codes_per_hour_per_phone():
    client = APIClient()
    for _ in range(5):
        assert client.post("/api/v1/auth/register/request-code", {"phone": PHONE}).status_code == 200
        PhoneCode.objects.update(created_at=timezone.now() - timedelta(seconds=61))
    assert client.post("/api/v1/auth/register/request-code", {"phone": PHONE}).status_code == 429


@pytest.mark.django_db
def test_sixth_wrong_code_attempt_is_blocked_even_with_right_code():
    client = APIClient()
    client.post("/api/v1/auth/register/request-code", {"phone": PHONE})
    right = last_code()
    wrong = "000000" if right != "000000" else "111111"
    statuses = [
        client.post("/api/v1/auth/register/verify-code", {"phone": PHONE, "code": wrong}).status_code for _ in range(5)
    ]
    assert statuses == [400, 400, 400, 400, 429]
    response = client.post("/api/v1/auth/register/verify-code", {"phone": PHONE, "code": right})
    assert response.status_code == 429


@pytest.mark.django_db
def test_expired_code_is_rejected():
    client = APIClient()
    client.post("/api/v1/auth/register/request-code", {"phone": PHONE})
    PhoneCode.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    response = client.post("/api/v1/auth/register/verify-code", {"phone": PHONE, "code": last_code()})
    assert response.json()["error"]["code"] == "code_expired"


@pytest.mark.django_db
def test_registered_phone_cannot_register_again():
    register(APIClient())
    response = APIClient().post("/api/v1/auth/register/request-code", {"phone": PHONE})
    assert response.status_code == 409


@pytest.mark.django_db
def test_login_locks_after_five_wrong_passwords():
    register(APIClient())
    client = APIClient()
    for _ in range(5):
        assert client.post("/api/v1/auth/login", {"phone": PHONE, "password": "wrong-pass"}).status_code == 401
    response = client.post("/api/v1/auth/login", {"phone": PHONE, "password": "Rise-strong-2026"})
    assert response.status_code == 429


@pytest.mark.django_db
def test_refresh_rotates_and_old_token_stops_working():
    tokens = register(APIClient()).json()
    client = APIClient()
    first = client.post("/api/v1/auth/refresh", {"refresh": tokens["refresh"]})
    assert first.status_code == 200 and first.json()["refresh"] != tokens["refresh"]
    assert client.post("/api/v1/auth/refresh", {"refresh": tokens["refresh"]}).status_code == 401


@pytest.mark.django_db
def test_logout_revokes_refresh_token():
    tokens = register(APIClient()).json()
    client = APIClient()
    assert client.post("/api/v1/auth/logout", {"refresh": tokens["refresh"]}).status_code == 204
    assert client.post("/api/v1/auth/refresh", {"refresh": tokens["refresh"]}).status_code == 401


@pytest.mark.django_db
def test_cookie_session_works_for_reads_and_requires_header_for_writes():
    client = APIClient()
    register(client, **WEB)
    assert client.get("/api/v1/me").json()["phone"] == PHONE
    assert client.patch("/api/v1/me", {"first_name": "Тимур"}, format="json").status_code == 403
    response = client.patch("/api/v1/me", {"first_name": "Тимур"}, format="json", **WEB)
    assert response.json()["first_name"] == "Тимур"


@pytest.mark.django_db
def test_password_reset_by_sms():
    register(APIClient())
    PhoneCode.objects.update(created_at=timezone.now() - timedelta(seconds=61))
    client = APIClient()
    client.post("/api/v1/auth/password/request-code", {"phone": PHONE})
    token = client.post("/api/v1/auth/password/verify-code", {"phone": PHONE, "code": last_code()}).json()["token"]
    assert (
        client.post("/api/v1/auth/password/confirm", {"token": token, "password": "New-pass-2026"}).status_code == 200
    )
    assert client.post("/api/v1/auth/login", {"phone": PHONE, "password": "New-pass-2026"}).status_code == 200


@pytest.mark.django_db
def test_password_reset_for_unknown_phone_sends_nothing():
    response = APIClient().post("/api/v1/auth/password/request-code", {"phone": PHONE})
    assert response.status_code == 200
    assert ConsoleSms.outbox == []


def telegram_payload(bot_token: str, **fields) -> dict:
    data = {"id": 777, "first_name": "Aziz", "auth_date": int(time.time()), **fields}
    check = "\n".join(f"{k}={data[k]}" for k in sorted(data))
    data["hash"] = hmac.new(hashlib.sha256(bot_token.encode()).digest(), check.encode(), hashlib.sha256).hexdigest()
    return data


@pytest.mark.django_db
def test_telegram_login_checks_signature(settings):
    settings.TELEGRAM_BOT_TOKEN = "123:abc"
    client = APIClient()
    response = client.post("/api/v1/auth/telegram", telegram_payload("123:abc"), format="json")
    assert response.status_code == 200
    assert SocialAccount.objects.get(provider="telegram").uid == "777"
    forged = telegram_payload("other-bot")
    assert client.post("/api/v1/auth/telegram", forged, format="json").status_code == 401


@pytest.mark.django_db
def test_social_login_not_configured(settings):
    settings.GOOGLE_CLIENT_IDS = []
    assert APIClient().post("/api/v1/auth/google", {"id_token": "x"}).status_code == 503


@pytest.mark.django_db
def test_google_user_confirming_existing_phone_is_merged_into_that_account(settings):
    settings.GOOGLE_CLIENT_IDS = ["web-client"]
    owner = register(APIClient()).json()["user"]
    profile = SocialProfile(uid="g-1", display_name="Aziz", first_name="Aziz")
    client = APIClient()
    with mock.patch("apps.users.views.social.verify_google", return_value=profile):
        google_user = client.post("/api/v1/auth/google", {"id_token": "t"}).json()
    assert google_user["user"]["phone"] is None
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {google_user['access']}")
    PhoneCode.objects.update(created_at=timezone.now() - timedelta(seconds=61))
    assert client.post("/api/v1/me/phone/request-code", {"phone": PHONE}).status_code == 200
    merged = client.post("/api/v1/me/phone/confirm", {"phone": PHONE, "code": last_code()}).json()
    assert merged["user"]["id"] == owner["id"]
    assert merged["user"]["providers"] == ["google"]
    assert not User.objects.get(pk=google_user["user"]["id"]).is_active


@pytest.mark.django_db
def test_deleting_account_erases_personal_data_and_frees_phone():
    tokens = register(APIClient()).json()
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    client.post("/api/v1/me/addresses", {"city": "Бухара", "street": "Муминова", "house": "20"})
    assert client.delete("/api/v1/me").status_code == 204
    old = User.objects.get(pk=tokens["user"]["id"])
    assert (old.phone, old.first_name, old.is_active, old.addresses.count()) == (None, "", False, 0)
    ConsoleSms.outbox.clear()
    PhoneCode.objects.all().delete()
    new = register(APIClient()).json()
    assert new["user"]["id"] != old.pk


@pytest.mark.django_db
def test_addresses_keep_single_default():
    tokens = register(APIClient()).json()
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    first = client.post("/api/v1/me/addresses", {"city": "Бухара", "street": "А", "house": "1"}).json()
    assert first["is_default"] is True
    client.post("/api/v1/me/addresses", {"city": "Бухара", "street": "Б", "house": "2", "is_default": True})
    defaults = [a for a in client.get("/api/v1/me/addresses").json() if a["is_default"]]
    assert [a["street"] for a in defaults] == ["Б"]
