import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache

from apps.core.sms import ConsoleSms


@pytest.fixture(autouse=True)
def clean_outbox_and_cache():
    ConsoleSms.outbox.clear()
    cache.clear()
    yield
    ConsoleSms.outbox.clear()


@pytest.fixture
def admin_user(db):
    return get_user_model().objects.create_superuser(phone="+998900000001", password="admin-pass-1")


@pytest.fixture
def admin_client(client, admin_user):
    client.force_login(admin_user)
    return client
