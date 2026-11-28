import json

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.devices import push
from apps.devices.models import AppSettings, Device
from apps.users.models import User


@pytest.fixture
def user(db):
    return User.objects.create_user(phone="+998901110000", phone_verified_at=timezone.now())


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def test_app_config_reports_min_version_and_features(db, settings):
    settings.APPLE_CLIENT_IDS = ["luxury.rise.app"]
    AppSettings.objects.create(pk=1, min_version_ios="1.2.0", tryon_enabled=False)
    data = APIClient().get("/api/v1/app/config").json()
    assert data["min_version"]["ios"] == "1.2.0"
    assert data["features"] == {"tryon": False, "apple_login": True, "google_login": False, "push": False}


def test_device_token_moves_to_new_account(user):
    client_for(user).post("/api/v1/me/devices", {"token": "t1", "platform": "ios"})
    other = User.objects.create_user(phone="+998901110001")
    client_for(other).post("/api/v1/me/devices", {"token": "t1", "platform": "ios", "marketing": True})
    device = Device.objects.get()
    assert device.user == other and device.marketing
    client_for(other).delete("/api/v1/me/devices", {"token": "t1"}, format="json")
    assert not Device.objects.exists()


def test_push_sent_through_fcm_and_dead_tokens_removed(user, settings, monkeypatch):
    settings.FCM_PROJECT_ID = "rise"
    settings.FCM_SERVICE_ACCOUNT_JSON = json.dumps({"x": 1})
    Device.objects.create(user=user, token="good", platform="android")
    Device.objects.create(user=user, token="dead", platform="ios", marketing=True)
    monkeypatch.setattr(push, "_access_token", lambda: "token")
    calls = []

    class Answer:
        def __init__(self, code):
            self.status_code, self.text = code, "UNREGISTERED" if code == 404 else "{}"

    def fake_post(url, json, headers, timeout):
        calls.append(json["message"]["token"])
        return Answer(404 if json["message"]["token"] == "dead" else 200)

    monkeypatch.setattr(push.httpx, "post", fake_post)
    assert push.send(user, "Заказ", "Оплачен", {"type": "order", "number": "R000001"}) == 1
    assert sorted(calls) == ["dead", "good"] and list(Device.objects.values_list("token", flat=True)) == ["good"]
    calls.clear()
    assert push.send(user, "Скидки", "…", marketing=True) == 0 and calls == []


def test_apple_login_rejects_bad_token(db, settings):
    settings.APPLE_CLIENT_IDS = ["luxury.rise.app"]
    response = APIClient().post("/api/v1/auth/apple", {"identity_token": "nope"})
    assert response.status_code in (400, 401) and response.json()["error"]["code"] == "invalid_credentials"
