# /// script
# requires-python = ">=3.12"
# dependencies = ["httpx>=0.28", "pillow>=11"]
# ///
"""Бейк-офф примерочной Rise: одни и те же пары «человек + вещь» через разные модели.

Запуск (ключи — только в переменных окружения, не в аргументах):

    export FASHN_API_KEY=...
    uv run tools/tryon-bakeoff/bakeoff.py --people photos/people --garments photos/garments

Без ключей и без затрат — проверка самого скрипта на заглушке:

    uv run tools/tryon-bakeoff/bakeoff.py --people ... --garments ... --candidates fake --yes

Подробности — tools/tryon-bakeoff/README.md.
"""

from __future__ import annotations

import argparse
import base64
import csv
import html
import io
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import httpx
from PIL import Image, ImageOps

MAX_SIDE = 1536
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
CATEGORIES = {"tops", "bottoms", "one-pieces"}
USD_PER_FASHN_CREDIT = 0.075


@dataclass
class Garment:
    path: Path
    name: str
    category: str


@dataclass
class Job:
    person: Path
    garment: Garment


@dataclass
class Result:
    candidate: str
    job: Job
    status: str = "ok"
    seconds: float = 0.0
    credits: float = 0.0
    error: str = ""
    output: Path | None = None
    extra: dict = field(default_factory=dict)


def prepare_image(path: Path) -> tuple[bytes, Image.Image]:
    """Поворачивает по EXIF, уменьшает до 1536 px, убирает метаданные, кодирует в JPEG."""
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source)
        if image.mode in ("RGBA", "LA", "P"):
            background = Image.new("RGB", image.size, (239, 233, 223))
            rgba = image.convert("RGBA")
            background.paste(rgba, mask=rgba.split()[-1])
            image = background
        image = image.convert("RGB")
        image.thumbnail((MAX_SIDE, MAX_SIDE))
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=92)
        return buffer.getvalue(), image


def data_uri(jpeg: bytes) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()


def decode_data_uri(value: str) -> bytes:
    return base64.b64decode(value.split(",", 1)[1] if value.startswith("data:") else value)


class FashnProvider:
    """FASHN API: POST /v1/run, затем опрос GET /v1/status/{id}."""

    base_url = "https://api.fashn.ai/v1"

    def __init__(self, name: str, model: str, extra_inputs: dict, credits: float):
        key = os.environ.get("FASHN_API_KEY")
        if not key:
            raise SystemExit(f"{name}: задайте переменную окружения FASHN_API_KEY.")
        self.name = name
        self.model = model
        self.extra_inputs = extra_inputs
        self.credits = credits
        self.client = httpx.Client(headers={"Authorization": f"Bearer {key}"}, timeout=httpx.Timeout(60.0))

    def inputs(self, person: bytes, garment: bytes, category: str) -> dict:
        if self.model == "tryon-max":
            return {
                "model_image": data_uri(person),
                "product_image": data_uri(garment),
                **self.extra_inputs,
            }
        return {
            "model_image": data_uri(person),
            "garment_image": data_uri(garment),
            "category": category,
            **self.extra_inputs,
        }

    def generate(self, person: bytes, garment: bytes, category: str) -> tuple[bytes, dict]:
        body = {
            "model_name": self.model,
            "inputs": {
                **self.inputs(person, garment, category),
                "return_base64": True,
                "output_format": "png",
            },
        }
        run = self.client.post(f"{self.base_url}/run", json=body)
        if run.status_code >= 400:
            raise RuntimeError(f"run HTTP {run.status_code}: {run.text[:300]}")
        prediction_id = run.json()["id"]
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            time.sleep(2)
            status = self.client.get(f"{self.base_url}/status/{prediction_id}")
            status.raise_for_status()
            payload = status.json()
            if payload["status"] == "completed":
                return decode_data_uri(payload["output"][0]), {"prediction_id": prediction_id}
            if payload["status"] == "failed":
                raise RuntimeError(f"{payload.get('error')}")
        raise TimeoutError(f"нет результата за 180 с (prediction {prediction_id})")


class GeminiProvider:
    """Модель изображений Google через generateContent. Формат запроса не проверен на живом ключе."""

    PROMPT = (
        "Dress the person in the first image in the garment from the second image. "
        "Keep the person's face, hair, body shape, pose, skin tone, background and lighting "
        "exactly the same. Reproduce the garment faithfully: color, fabric, print, collar, "
        "length and fit. Return one photorealistic image."
    )

    def __init__(self, model: str):
        key = os.environ.get("GEMINI_API_KEY")
        if not key:
            raise SystemExit("gemini: задайте переменную окружения GEMINI_API_KEY.")
        if not model:
            raise SystemExit("gemini: укажите --gemini-model (id модели из документации Google).")
        self.name = f"gemini:{model}"
        self.credits = 0.0
        self.url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        self.client = httpx.Client(headers={"x-goog-api-key": key}, timeout=httpx.Timeout(120.0))

    def generate(self, person: bytes, garment: bytes, category: str) -> tuple[bytes, dict]:
        body = {
            "contents": [
                {
                    "parts": [
                        {"text": self.PROMPT},
                        {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(person).decode()}},
                        {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(garment).decode()}},
                    ]
                }
            ],
            "generationConfig": {"responseModalities": ["IMAGE"]},
        }
        response = self.client.post(self.url, json=body)
        if response.status_code >= 400:
            raise RuntimeError(f"HTTP {response.status_code}: {response.text[:300]}")
        for part in response.json()["candidates"][0]["content"]["parts"]:
            inline = part.get("inline_data") or part.get("inlineData")
            if inline:
                return base64.b64decode(inline["data"]), {}
        raise RuntimeError("в ответе нет изображения")


class FakeProvider:
    """Заглушка: склеивает человека и вещь. Проверяет скрипт без ключей и затрат."""

    name = "fake"
    credits = 0.0

    def generate(self, person: bytes, garment: bytes, category: str) -> tuple[bytes, dict]:
        left = Image.open(io.BytesIO(person))
        right = Image.open(io.BytesIO(garment))
        right.thumbnail((left.width // 2, left.height // 2))
        canvas = left.copy()
        canvas.paste(right, (left.width - right.width, left.height - right.height))
        buffer = io.BytesIO()
        canvas.save(buffer, format="PNG")
        return buffer.getvalue(), {}


def build_providers(names: list[str], gemini_model: str) -> list:
    factories = {
        "fashn-v1.6": lambda: FashnProvider(
            "fashn-v1.6", "tryon-v1.6", {"mode": "balanced", "garment_photo_type": "auto"}, 1
        ),
        "fashn-max": lambda: FashnProvider(
            "fashn-max", "tryon-max", {"generation_mode": "fast", "resolution": "1k"}, 1
        ),
        "gemini": lambda: GeminiProvider(gemini_model),
        "fake": FakeProvider,
    }
    unknown = [name for name in names if name not in factories]
    if unknown:
        raise SystemExit(f"Неизвестные кандидаты: {', '.join(unknown)}. Есть: {', '.join(factories)}")
    return [factories[name]() for name in names]


def load_people(folder: Path) -> list[Path]:
    people = sorted(p for p in folder.iterdir() if p.suffix.lower() in IMAGE_SUFFIXES)
    if not people:
        raise SystemExit(f"В {folder} нет фото людей (jpg, png, webp).")
    return people


def load_garments(folder: Path) -> list[Garment]:
    manifest = folder / "garments.csv"
    if not manifest.exists():
        raise SystemExit(f"Нет {manifest}. Колонки: file,name,category (tops, bottoms, one-pieces).")
    garments = []
    with manifest.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            path = folder / row["file"]
            if not path.exists():
                raise SystemExit(f"Файл из garments.csv не найден: {path}")
            if row["category"] not in CATEGORIES:
                raise SystemExit(f"{row['file']}: категория должна быть одной из {sorted(CATEGORIES)}")
            garments.append(Garment(path=path, name=row.get("name") or path.stem, category=row["category"]))
    return garments


def run_job(provider, job: Job, out_dir: Path, cache: dict[Path, bytes]) -> Result:
    result = Result(candidate=provider.name, job=job)
    started = time.monotonic()
    try:
        image, extra = provider.generate(cache[job.person], cache[job.garment.path], job.garment.category)
        target = out_dir / provider.name.replace(":", "_") / f"{job.person.stem}__{job.garment.path.stem}.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(image)
        result.output = target
        result.credits = provider.credits
        result.extra = extra
    except Exception as exc:  # ошибку одной пары пишем в отчёт и идём дальше
        result.status = "failed"
        result.error = str(exc)[:500]
    result.seconds = round(time.monotonic() - started, 1)
    print(f"  {result.status:6} {result.seconds:6.1f} с  {provider.name}  {job.person.stem} × {job.garment.name}")
    return result


def write_reports(out_dir: Path, jobs: list[Job], providers: list, results: list[Result], inputs_dir: Path) -> None:
    with (out_dir / "results.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["candidate", "person", "garment", "category", "status", "seconds", "credits", "usd", "error"])
        for r in results:
            usd = round(r.credits * USD_PER_FASHN_CREDIT, 3) if r.candidate.startswith("fashn") else ""
            writer.writerow(
                [
                    r.candidate,
                    r.job.person.name,
                    r.job.garment.name,
                    r.job.garment.category,
                    r.status,
                    r.seconds,
                    r.credits,
                    usd,
                    r.error,
                ]
            )

    with (out_dir / "scores.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            ["candidate", "person", "garment", "лицо_1-5", "фигура_1-5", "вещь_1-5", "артефакты_1-5", "комментарий"]
        )
        for r in results:
            writer.writerow([r.candidate, r.job.person.name, r.job.garment.name, "", "", "", "", ""])

    by_key = {(r.candidate, r.job.person, r.job.garment.path): r for r in results}
    rows = []
    for job in jobs:
        cells = [
            f'<td><img src="{html.escape(os.path.relpath(inputs_dir / job.person.name, out_dir))}"></td>',
            f'<td><img src="{html.escape(os.path.relpath(inputs_dir / job.garment.path.name, out_dir))}">'
            f"<p>{html.escape(job.garment.name)} · {job.garment.category}</p></td>",
        ]
        for provider in providers:
            r = by_key[(provider.name, job.person, job.garment.path)]
            if r.output:
                cells.append(
                    f'<td><img src="{html.escape(os.path.relpath(r.output, out_dir))}"><p>{r.seconds} с</p></td>'
                )
            else:
                cells.append(f'<td class="err">{html.escape(r.error)}</td>')
        rows.append("<tr>" + "".join(cells) + "</tr>")

    header = "".join(f"<th>{html.escape(p.name)}</th>" for p in providers)
    total_seconds = sum(r.seconds for r in results if r.status == "ok")
    ok = sum(r.status == "ok" for r in results)
    (out_dir / "report.html").write_text(
        f"""<!doctype html><html lang="ru"><head><meta charset="utf-8"><title>Rise — бейк-офф примерочной</title>
<style>body{{font:14px/1.4 -apple-system,Helvetica,Arial,sans-serif;margin:24px;color:#121110}}
table{{border-collapse:collapse}}td,th{{border:1px solid #E6E1D9;padding:8px;vertical-align:top;text-align:left}}
img{{width:220px;height:300px;object-fit:contain;background:#EFE9DF;display:block}}p{{margin:6px 0 0}}
.err{{color:#B23A1E;max-width:220px}}</style></head><body>
<h1>Бейк-офф примерочной</h1>
<p>{datetime.now():%d.%m.%Y %H:%M} · пар: {len(jobs)} · готово: {ok} из {len(results)} ·
среднее время: {total_seconds / max(ok, 1):.1f} с. Оценки ставьте в scores.csv.</p>
<table><tr><th>Человек</th><th>Вещь</th>{header}</tr>{"".join(rows)}</table></body></html>""",
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--people", type=Path, required=True, help="папка с фото людей")
    parser.add_argument("--garments", type=Path, required=True, help="папка с фото вещей и garments.csv")
    parser.add_argument(
        "--candidates",
        default="fashn-v1.6,fashn-max",
        help="через запятую: fashn-v1.6, fashn-max, gemini, fake",
    )
    parser.add_argument("--gemini-model", default="", help="id модели изображений Google")
    parser.add_argument("--out", type=Path, default=Path("tools/tryon-bakeoff/out"))
    parser.add_argument("--workers", type=int, default=4, help="одновременных запросов (у FASHN лимит 6)")
    parser.add_argument("--yes", action="store_true", help="не спрашивать подтверждение расходов")
    args = parser.parse_args()

    people = load_people(args.people)
    garments = load_garments(args.garments)
    providers = build_providers([c.strip() for c in args.candidates.split(",") if c.strip()], args.gemini_model)
    jobs = [Job(person, garment) for person in people for garment in garments]

    credits = sum(p.credits for p in providers) * len(jobs)
    print(f"Людей: {len(people)}, вещей: {len(garments)}, пар: {len(jobs)}, кандидатов: {len(providers)}.")
    usd = credits * USD_PER_FASHN_CREDIT
    print(f"FASHN: примерно {credits:.0f} кредитов ≈ ${usd:.2f}. Gemini оплачивается отдельно.")
    if not args.yes and input("Запустить? [y/N] ").strip().lower() not in {"y", "yes", "д", "да"}:
        sys.exit("Отменено.")

    out_dir = args.out / datetime.now().strftime("%Y%m%d-%H%M%S")
    inputs_dir = out_dir / "inputs"
    inputs_dir.mkdir(parents=True)
    cache: dict[Path, bytes] = {}
    for path in [*people, *(g.path for g in garments)]:
        jpeg, image = prepare_image(path)
        cache[path] = jpeg
        image.save(inputs_dir / path.name)

    results: list[Result] = []
    with ThreadPoolExecutor(max_workers=max(1, min(args.workers, 6))) as pool:
        futures = [pool.submit(run_job, provider, job, out_dir, cache) for provider in providers for job in jobs]
        results = [future.result() for future in futures]

    write_reports(out_dir, jobs, providers, results, inputs_dir)
    failed = sum(r.status != "ok" for r in results)
    print(f"\nГотово: {out_dir / 'report.html'}  (ошибок: {failed})")


if __name__ == "__main__":
    main()
