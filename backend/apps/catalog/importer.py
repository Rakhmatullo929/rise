"""Импорт товаров и остатков из CSV или XLSX.

Одна строка — один вариант (цвет × размер). Колонки:

    product      адрес товара, обязательно (denim-jacket)
    category     адрес категории — обязателен для нового товара
    name_ru      название — обязательно для нового товара
    name_uz, name_en
    price        базовая цена товара, сум — обязательна для нового товара
    old_price    старая цена товара, сум
    color        код цвета из справочника (black), обязательно
    size         размер из ряда товара (M, 42); пусто — без размера
    sku          артикул варианта, обязательно
    stock        остаток, целое число
    variant_price  своя цена варианта, сум

Если хоть одна строка с ошибкой, ничего не записывается: менеджер видит номера строк и причины.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from .models import Category, Color, Product, ProductColor, Size, Variant

REQUIRED_COLUMNS = {"product", "color", "sku"}
KNOWN_COLUMNS = REQUIRED_COLUMNS | {
    "category",
    "name_ru",
    "name_uz",
    "name_en",
    "price",
    "old_price",
    "size",
    "stock",
    "variant_price",
}


@dataclass
class RowError:
    row: int
    message: str


@dataclass
class ImportReport:
    rows: int = 0
    products_created: int = 0
    products_updated: int = 0
    variants_created: int = 0
    variants_updated: int = 0
    errors: list[RowError] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


class ImportFileError(Exception):
    """Файл нельзя прочитать: формат, кодировка, нет нужных колонок."""


def read_rows(filename: str, content: bytes) -> list[dict[str, str]]:
    name = filename.lower()
    if name.endswith(".xlsx"):
        rows = _read_xlsx(content)
    elif name.endswith(".csv"):
        rows = _read_csv(content)
    else:
        raise ImportFileError("Поддерживаются файлы .csv и .xlsx.")
    if not rows:
        raise ImportFileError("В файле нет строк с данными.")
    missing = REQUIRED_COLUMNS - set(rows[0])
    if missing:
        raise ImportFileError(f"Нет обязательных колонок: {', '.join(sorted(missing))}.")
    return rows


def _normalize_header(value) -> str:
    return str(value or "").strip().lower()


def _read_csv(content: bytes) -> list[dict[str, str]]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ImportFileError("Сохраните CSV в кодировке UTF-8.") from exc
    dialect = csv.Sniffer().sniff(text.splitlines()[0], delimiters=",;\t") if text.strip() else csv.excel
    reader = csv.reader(io.StringIO(text), dialect)
    header = [_normalize_header(h) for h in next(reader, [])]
    return [
        {header[i]: (cell or "").strip() for i, cell in enumerate(row) if i < len(header)}
        for row in reader
        if any((cell or "").strip() for cell in row)
    ]


def _read_xlsx(content: bytes) -> list[dict[str, str]]:
    from openpyxl import load_workbook

    try:
        sheet = load_workbook(io.BytesIO(content), read_only=True, data_only=True).worksheets[0]
    except Exception as exc:
        raise ImportFileError("Не удалось открыть файл Excel.") from exc
    values = list(sheet.iter_rows(values_only=True))
    if not values:
        return []
    header = [_normalize_header(h) for h in values[0]]
    rows = []
    for raw in values[1:]:
        cells = ["" if c is None else str(int(c)) if isinstance(c, float) and c.is_integer() else str(c) for c in raw]
        if any(cell.strip() for cell in cells):
            rows.append({header[i]: cells[i].strip() for i in range(min(len(header), len(cells)))})
    return rows


def _int(value: str, column: str, *, required: bool = False) -> int | None:
    value = value.replace(" ", "").replace(" ", "")
    if not value:
        if required:
            raise ValidationError(f"Колонка {column} обязательна.")
        return None
    try:
        number = int(float(value))
    except ValueError as exc:
        raise ValidationError(f"{column}: «{value}» — не число.") from exc
    if number < 0:
        raise ValidationError(f"{column}: число не может быть отрицательным.")
    return number


def import_rows(rows: list[dict[str, str]]) -> ImportReport:
    report = ImportReport(rows=len(rows))
    touched_products: set[int] = set()
    created_products: set[int] = set()

    with transaction.atomic():
        for index, row in enumerate(rows, start=2):  # строка 1 — заголовок
            try:
                with transaction.atomic():
                    _import_row(row, report, touched_products, created_products)
            except ValidationError as exc:
                report.errors.append(RowError(index, "; ".join(exc.messages)))
            except IntegrityError:
                report.errors.append(RowError(index, "Конфликт данных: такой вариант уже есть у товара."))
        if report.errors:
            transaction.set_rollback(True)

    report.products_created = len(created_products)
    report.products_updated = len(touched_products - created_products)
    return report


def _import_row(row: dict[str, str], report: ImportReport, touched: set[int], created: set[int]) -> None:
    slug = row.get("product", "")
    color_code = row.get("color", "")
    sku = row.get("sku", "")
    if not slug or not color_code or not sku:
        raise ValidationError("Заполните product, color и sku.")

    product = Product.objects.filter(slug=slug).select_related("category__size_scale", "size_scale").first()
    price = _int(row.get("price", ""), "price")
    old_price = _int(row.get("old_price", ""), "old_price")

    if product is None:
        category = Category.objects.filter(slug=row.get("category", "")).first()
        if category is None:
            raise ValidationError("Для нового товара укажите существующую категорию (category).")
        if not row.get("name_ru"):
            raise ValidationError("Для нового товара укажите название (name_ru).")
        if price is None:
            raise ValidationError("Для нового товара укажите цену (price).")
        product = Product(slug=slug, category=category, price=price)
        created_new = True
    else:
        created_new = False
        if row.get("category"):
            category = Category.objects.filter(slug=row["category"]).first()
            if category is None:
                raise ValidationError(f"Категория «{row['category']}» не найдена.")
            product.category = category
        if price is not None:
            product.price = price

    for lang in ("ru", "uz", "en"):
        if row.get(f"name_{lang}"):
            setattr(product, f"name_{lang}", row[f"name_{lang}"])
    if "old_price" in row:
        product.old_price = old_price
    product.full_clean()
    product.save()
    touched.add(product.pk)
    if created_new:
        created.add(product.pk)

    color = Color.objects.filter(slug=color_code).first()
    if color is None:
        raise ValidationError(f"Цвета «{color_code}» нет в справочнике.")
    product_color, _ = ProductColor.objects.get_or_create(
        product=product, color=color, defaults={"position": product.colors.count()}
    )

    size = None
    size_value = row.get("size", "")
    scale = product.effective_size_scale
    if size_value:
        if scale is None:
            raise ValidationError("У товара нет размерного ряда, а размер указан.")
        size = Size.objects.filter(scale=scale, value__iexact=size_value).first()
        if size is None:
            raise ValidationError(f"Размера «{size_value}» нет в ряду «{scale}».")

    variant = Variant.objects.filter(sku=sku).first()
    if variant and variant.product_id != product.pk:
        raise ValidationError(f"Артикул {sku} уже у другого товара: {variant.product}.")
    if variant is None:
        variant = Variant(product=product, sku=sku)
        report.variants_created += 1
    else:
        report.variants_updated += 1
    variant.color = product_color
    variant.size = size
    stock = _int(row.get("stock", ""), "stock")
    if stock is not None:
        variant.stock = stock
    if "variant_price" in row:
        variant.price = _int(row["variant_price"], "variant_price")
    variant.full_clean(exclude=["product", "color", "size"])
    variant.save()
