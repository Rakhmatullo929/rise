"""Проверка и подготовка фото до обращения к платному сервису.

Человека ищем детектором лиц OpenCV: ноль лиц — «человека не видно», больше одного —
«в кадре несколько человек». По размеру лица относительно кадра определяем, снят ли
человек в полный рост (нужно для брюк и цельных вещей) или по пояс.
"""

import hashlib
import io
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_BYTES = 12 * 1024 * 1024
MIN_SIDE = 512
MAX_SIDE = 1536
DETECT_SIDE = 900
# Лицо меньше этой доли высоты кадра — человек снят в полный рост.
FULL_BODY_FACE_RATIO = 0.13


class PhotoRejected(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


REASONS = {
    "too_large": "Файл больше 12 МБ.",
    "bad_format": "Нужна фотография в формате JPEG, PNG или WEBP.",
    "too_small": f"Фото слишком маленькое: нужна сторона не меньше {MIN_SIDE} пикселей.",
    "no_person": "Не видно человека. Снимитесь анфас, чтобы лицо было в кадре.",
    "many_people": "В кадре несколько человек. Нужен снимок, где вы одни.",
}


def reject(code: str):
    raise PhotoRejected(code, REASONS[code])


@dataclass
class PreparedPhoto:
    content: bytes
    sha256: str
    framing: str
    width: int
    height: int


def count_faces(image: Image.Image) -> tuple[list[tuple[int, int, int, int]], int]:
    import cv2
    import numpy as np

    gray = np.array(image.convert("L"))
    scale = DETECT_SIDE / max(gray.shape)
    if scale < 1:
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    detector = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    faces = detector.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=6, minSize=(24, 24))
    height = gray.shape[0]
    return [(int(x), int(y), int(w), int(h)) for x, y, w, h in faces], height


def framing_for(faces, height: int) -> str:
    _, y, _, h = faces[0]
    return "full" if h / height < FULL_BODY_FACE_RATIO and y / height < 0.35 else "half"


def prepare(raw: bytes) -> PreparedPhoto:
    if len(raw) > MAX_BYTES:
        reject("too_large")
    try:
        image = Image.open(io.BytesIO(raw))
        image.load()
    except (UnidentifiedImageError, OSError):
        reject("bad_format")
    if image.format not in ("JPEG", "PNG", "WEBP", "MPO"):
        reject("bad_format")
    image = ImageOps.exif_transpose(image).convert("RGB")
    if min(image.size) < MIN_SIDE:
        reject("too_small")
    faces, height = count_faces(image)
    if not faces:
        reject("no_person")
    if len(faces) > 1:
        reject("many_people")
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=90)
    content = buffer.getvalue()
    return PreparedPhoto(
        content, hashlib.sha256(content).hexdigest(), framing_for(faces, height), image.width, image.height
    )
