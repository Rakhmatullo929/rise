import pytest
from django.core.exceptions import ValidationError

from apps.users.phone import normalize_phone


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("+998 90 123 45 67", "+998901234567"),
        ("998901234567", "+998901234567"),
        ("(90) 123-45-67", "+998901234567"),
        ("901234567", "+998901234567"),
        ("+7 912 345 67 89", "+79123456789"),
    ],
)
def test_normalize_phone(raw, expected):
    assert normalize_phone(raw) == expected


@pytest.mark.parametrize("raw", ["", "12345", "+998 90 123 45", "+998 90 123 45 678", "телефон"])
def test_normalize_phone_rejects_invalid(raw):
    with pytest.raises(ValidationError):
        normalize_phone(raw)
