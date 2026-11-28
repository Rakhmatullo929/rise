import pytest
from django.contrib.auth import authenticate, get_user_model
from django.db import IntegrityError

User = get_user_model()


@pytest.mark.django_db
def test_create_user_normalizes_phone_and_hashes_password():
    user = User.objects.create_user(phone="90 123 45 67", password="s3cret-pass")

    assert user.phone == "+998901234567"
    assert user.check_password("s3cret-pass")
    assert not user.is_staff


@pytest.mark.django_db
def test_user_without_phone_is_allowed_for_social_login():
    first = User.objects.create_user(email="a@example.com")
    second = User.objects.create_user(email="b@example.com")

    assert first.phone is None and second.phone is None
    assert not first.has_usable_password()


@pytest.mark.django_db
def test_phone_is_unique():
    User.objects.create_user(phone="+998901234567")
    with pytest.raises(IntegrityError):
        User.objects.create_user(phone="90 123 45 67")


@pytest.mark.django_db
def test_login_accepts_phone_in_any_format():
    User.objects.create_user(phone="+998901234567", password="s3cret-pass")

    assert authenticate(username="+998 (90) 123-45-67", password="s3cret-pass") is not None


@pytest.mark.django_db
def test_create_superuser_requires_phone():
    admin = User.objects.create_superuser(phone="+998901112233", password="s3cret-pass")
    assert admin.is_staff and admin.is_superuser

    with pytest.raises(ValueError):
        User.objects.create_superuser(phone="", password="s3cret-pass")


@pytest.mark.django_db
def test_admin_form_normalizes_phone(admin_client):
    response = admin_client.post(
        "/admin/users/user/add/",
        {
            "phone": "+998 (93) 555-44-33",
            "usable_password": "true",
            "password1": "Rise-strong-2026",
            "password2": "Rise-strong-2026",
        },
    )

    assert response.status_code == 302
    assert User.objects.filter(phone="+998935554433").exists()
