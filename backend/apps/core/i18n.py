"""Тексты на трёх языках.

В модели у переводимого поля три колонки: name_ru (обязательная), name_uz, name_en.
API отдаёт одно значение на языке запроса (Accept-Language), а если перевода нет — русское.
"""

from django.utils.translation import get_language
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

LANGS = ("ru", "uz", "en")
LANG_LABELS = {"ru": "рус", "uz": "узб", "en": "англ"}


def current_lang() -> str:
    lang = (get_language() or "ru")[:2]
    return lang if lang in LANGS else "ru"


def translate(obj, base: str, lang: str | None = None) -> str:
    lang = lang or current_lang()
    return getattr(obj, f"{base}_{lang}", "") or getattr(obj, f"{base}_ru", "") or ""


@extend_schema_field(OpenApiTypes.STR)
class TranslatedField(serializers.Field):
    """Отдаёт поле на языке запроса. Имя поля сериализатора — основа: name → name_ru/name_uz/name_en."""

    def __init__(self, base: str | None = None, **kwargs):
        self.base = base
        kwargs["source"] = "*"
        kwargs["read_only"] = True
        super().__init__(**kwargs)

    def bind(self, field_name, parent):
        super().bind(field_name, parent)
        self.base = self.base or field_name

    def to_representation(self, value):
        return translate(value, self.base)
