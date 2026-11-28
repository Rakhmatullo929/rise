from unittest import mock

import pytest
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_health_reports_ok_when_services_respond():
    response = APIClient().get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "version": "0.1.0",
        "services": {"database": "ok", "cache": "ok"},
    }


@pytest.mark.django_db
def test_health_reports_degraded_when_cache_fails():
    with mock.patch("apps.core.views.cache.set", side_effect=ConnectionError("redis down")):
        response = APIClient().get("/api/v1/health")

    assert response.status_code == 503
    assert response.json()["status"] == "degraded"
    assert response.json()["services"] == {"database": "ok", "cache": "error"}
