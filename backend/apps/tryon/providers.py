"""Сервисы примерки за общим интерфейсом: generate(фото человека, фото вещи, категория) → PNG.

fake — заглушка для разработки и CI, fashn — FASHN API, gemini — модель изображений Google (запасной).
Смена провайдера — настройка, а не переписывание кода.
"""

import base64
import io
import time
from dataclasses import dataclass
from decimal import Decimal

import httpx
from django.conf import settings
from PIL import Image, ImageDraw


class ProviderError(Exception):
    """Сервис не ответил или вернул ошибку — можно повторить или переключиться на запасной."""


class ProviderUnavailable(ProviderError):
    """Провайдер не настроен."""


@dataclass
class Generated:
    image: bytes
    cost_usd: Decimal
    meta: dict


def data_uri(content: bytes, mime: str = "image/jpeg") -> str:
    return f"data:{mime};base64,{base64.b64encode(content).decode()}"


def decode_data_uri(value: str) -> bytes:
    return base64.b64decode(value.split(",", 1)[1] if value.startswith("data:") else value)


class FakeProvider:
    """Кладёт фото вещи на фото человека. Ничего не стоит и не ходит в сеть."""

    name = "fake"
    model = "fake-1"

    def generate(self, person: bytes, garment: bytes, category: str) -> Generated:
        base = Image.open(io.BytesIO(person)).convert("RGB")
        item = Image.open(io.BytesIO(garment)).convert("RGBA")
        item.thumbnail((base.width // 2, base.height // 2))
        top = base.height // 5 if category != "bottoms" else base.height // 2
        base.paste(item, ((base.width - item.width) // 2, top), item)
        ImageDraw.Draw(base).text((12, 12), "TRY-ON PREVIEW", fill=(255, 255, 255))
        buffer = io.BytesIO()
        base.save(buffer, "PNG")
        return Generated(buffer.getvalue(), Decimal(0), {})


class FashnProvider:
    """FASHN API: POST /v1/run, затем опрос GET /v1/status/{id}. Результат в base64 — не остаётся у FASHN."""

    name = "fashn"
    base_url = "https://api.fashn.ai/v1"

    def __init__(self):
        if not settings.FASHN_API_KEY:
            raise ProviderUnavailable("FASHN_API_KEY не задан")
        self.model = settings.FASHN_MODEL

    def inputs(self, person: bytes, garment: bytes, category: str) -> dict:
        if self.model == "tryon-max":
            return {
                "model_image": data_uri(person),
                "product_image": data_uri(garment),
                "generation_mode": "fast",
                "resolution": "1k",
            }
        return {
            "model_image": data_uri(person),
            "garment_image": data_uri(garment),
            "category": category,
            "mode": "balanced",
            "garment_photo_type": "auto",
        }

    def generate(self, person: bytes, garment: bytes, category: str) -> Generated:
        headers = {"Authorization": f"Bearer {settings.FASHN_API_KEY}"}
        body = {
            "model_name": self.model,
            "inputs": {**self.inputs(person, garment, category), "return_base64": True, "output_format": "png"},
        }
        with httpx.Client(headers=headers, timeout=60) as client:
            run = client.post(f"{self.base_url}/run", json=body)
            if run.status_code >= 400:
                raise ProviderError(f"FASHN run HTTP {run.status_code}: {run.text[:200]}")
            prediction_id = run.json()["id"]
            deadline = time.monotonic() + 120
            while time.monotonic() < deadline:
                time.sleep(1.5)
                status = client.get(f"{self.base_url}/status/{prediction_id}")
                if status.status_code >= 400:
                    raise ProviderError(f"FASHN status HTTP {status.status_code}")
                payload = status.json()
                if payload["status"] == "completed":
                    cost = Decimal(str(settings.FASHN_USD_PER_CREDIT))
                    return Generated(decode_data_uri(payload["output"][0]), cost, {"prediction_id": prediction_id})
                if payload["status"] == "failed":
                    raise ProviderError(f"FASHN: {payload.get('error')}")
        raise ProviderError(f"FASHN: нет результата за 120 с ({prediction_id})")


class GeminiProvider:
    """Модель изображений Google. Формат запроса не проверен на живом ключе."""

    name = "gemini"
    PROMPT = (
        "Dress the person in the first image in the garment from the second image. "
        "Keep the person's face, hair, body shape, pose, skin tone, background and lighting "
        "exactly the same. Reproduce the garment faithfully: color, fabric, print, collar, "
        "length and fit. Return one photorealistic image."
    )

    def __init__(self):
        if not settings.GEMINI_API_KEY or not settings.GEMINI_MODEL:
            raise ProviderUnavailable("GEMINI_API_KEY или GEMINI_MODEL не заданы")
        self.model = settings.GEMINI_MODEL

    def generate(self, person: bytes, garment: bytes, category: str) -> Generated:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        body = {
            "contents": [
                {
                    "parts": [
                        {"text": self.PROMPT},
                        {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(person).decode()}},
                        {"inline_data": {"mime_type": "image/png", "data": base64.b64encode(garment).decode()}},
                    ]
                }
            ],
            "generationConfig": {"responseModalities": ["IMAGE"]},
        }
        response = httpx.post(url, json=body, headers={"x-goog-api-key": settings.GEMINI_API_KEY}, timeout=120)
        if response.status_code >= 400:
            raise ProviderError(f"Gemini HTTP {response.status_code}: {response.text[:200]}")
        for part in response.json()["candidates"][0]["content"]["parts"]:
            inline = part.get("inline_data") or part.get("inlineData")
            if inline:
                return Generated(base64.b64decode(inline["data"]), Decimal(str(settings.GEMINI_USD_PER_IMAGE)), {})
        raise ProviderError("Gemini: в ответе нет изображения")


PROVIDERS = {"fake": FakeProvider, "fashn": FashnProvider, "gemini": GeminiProvider}


def chain() -> list[str]:
    """Порядок провайдеров: основной, затем запасной."""
    names = [settings.TRYON_PROVIDER]
    if settings.TRYON_FALLBACK_PROVIDER and settings.TRYON_FALLBACK_PROVIDER not in names:
        names.append(settings.TRYON_FALLBACK_PROVIDER)
    return names


def model_version() -> str:
    """Версия основной модели — часть ключа кэша: смена модели не отдаёт старые результаты."""
    name = settings.TRYON_PROVIDER
    if name == "fashn":
        return f"fashn:{settings.FASHN_MODEL}"
    if name == "gemini":
        return f"gemini:{settings.GEMINI_MODEL}"
    return "fake:1"
