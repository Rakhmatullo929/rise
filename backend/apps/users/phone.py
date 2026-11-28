"""Номер телефона в формате E.164: +998901234567."""

import re

from django.core.exceptions import ValidationError

UZ_COUNTRY_CODE = "998"
UZ_LOCAL_LENGTH = 9


def normalize_phone(raw: str) -> str:
    """Приводит номер к виду +998901234567.

    Принимает пробелы, скобки, дефисы и номер без кода страны (9 цифр — Узбекистан).
    """
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == UZ_LOCAL_LENGTH:
        digits = UZ_COUNTRY_CODE + digits
    if not 10 <= len(digits) <= 15:
        raise ValidationError("Введите номер телефона полностью.", code="invalid_phone")
    if digits.startswith(UZ_COUNTRY_CODE) and len(digits) != len(UZ_COUNTRY_CODE) + UZ_LOCAL_LENGTH:
        raise ValidationError("Номер в Узбекистане — 9 цифр после +998.", code="invalid_phone")
    return "+" + digits
