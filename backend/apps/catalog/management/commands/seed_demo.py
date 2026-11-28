"""Демо-каталог для разработки: категории, размеры, цвета, 14 товаров, баннер, подборка, страницы.

    uv run python manage.py seed_demo

Фото — синтетические, из docs/design/demo-images. Повторный запуск обновляет те же записи.
"""

from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.catalog.models import (
    Category,
    Color,
    Product,
    ProductColor,
    ProductImage,
    Size,
    SizeChart,
    SizeChartRow,
    SizeScale,
    Variant,
)
from apps.catalog.services import build_sku
from apps.content.models import Banner, Collection, CollectionItem, Page
from apps.delivery.models import DeliveryMethod, DeliveryZone
from apps.promo.models import PromoCode

DEFAULT_IMAGES = settings.BASE_DIR.parent / "docs" / "design" / "demo-images"

COLORS = [
    ("black", "Чёрный", "Qora", "Black", "#1E1E1F"),
    ("graphite", "Графит", "Grafit", "Graphite", "#3A3B3D"),
    ("navy", "Тёмно-синий", "To‘q ko‘k", "Navy", "#1F2636"),
    ("denim", "Индиго", "Indigo", "Indigo", "#5B7391"),
    ("steel", "Стальной", "Po‘lat", "Steel", "#6F8496"),
    ("olive", "Олива", "Zaytun", "Olive", "#6B6A4C"),
    ("sand", "Песочный", "Qum rang", "Sand", "#CFC6B4"),
    ("ivory", "Молочный", "Sutrang", "Ivory", "#EEE9DD"),
    ("ash", "Пепельный", "Kul rang", "Ash", "#B9B6B0"),
]

# slug, родитель, рус, узб, англ, ряд
CATEGORIES = [
    ("clothing", None, "Одежда", "Kiyim", "Clothing", "tops"),
    ("jackets", "clothing", "Куртки", "Kurtkalar", "Jackets", "tops"),
    (
        "hoodies",
        "clothing",
        "Худи и свитшоты",
        "Xudi va svitshotlar",
        "Hoodies & sweatshirts",
        "tops",
    ),
    ("tees", "clothing", "Футболки и лонгсливы", "Futbolkalar", "T-shirts", "tops"),
    (
        "trousers",
        "clothing",
        "Брюки и джинсы",
        "Shimlar va jinsilar",
        "Trousers & jeans",
        "bottoms",
    ),
    ("shoes", None, "Обувь", "Poyabzal", "Shoes", "shoes"),
    ("accessories", None, "Аксессуары", "Aksessuarlar", "Accessories", "one"),
    ("headwear", "accessories", "Головные уборы", "Bosh kiyimlar", "Headwear", "one"),
    ("bags", "accessories", "Сумки", "Sumkalar", "Bags", "one"),
]

SCALES = {
    "tops": ("Одежда: верх", SizeScale.Kind.CLOTHING, ["S", "M", "L", "XL", "XXL"]),
    "bottoms": ("Одежда: брюки", SizeScale.Kind.CLOTHING, ["46", "48", "50", "52", "54"]),
    "shoes": ("Обувь", SizeScale.Kind.SHOES, ["40", "41", "42", "43", "44", "45"]),
    "one": ("Без размера", SizeScale.Kind.ONE_SIZE, []),
}

# slug, категория, рус, узб, англ, цена, старая, [(цвет, фото)], примерка, популярность
PRODUCTS = [
    (
        "denim-jacket",
        "jackets",
        "Куртка джинсовая",
        "Jinsi kurtka",
        "Denim jacket",
        890_000,
        None,
        [("black", "jacket-denim-black"), ("denim", "jacket-denim-denim")],
        "tops",
        90,
    ),
    (
        "work-jacket",
        "jackets",
        "Куртка-рубашка",
        "Kurtka-ko‘ylak",
        "Overshirt jacket",
        760_000,
        None,
        [("navy", "jacket-studio-midnight")],
        "tops",
        70,
    ),
    (
        "zip-hoodie",
        "hoodies",
        "Худи на молнии",
        "Zamokli xudi",
        "Zip hoodie",
        540_000,
        None,
        [("graphite", "hoodie-zip-charcoal"), ("steel", "hoodie-zip-steel")],
        "tops",
        85,
    ),
    (
        "crew-sweatshirt",
        "hoodies",
        "Свитшот",
        "Svitshot",
        "Crew sweatshirt",
        294_000,
        420_000,
        [("olive", "sweatshirt-field-olive"), ("graphite", "sweatshirt-field-charcoal")],
        "tops",
        60,
    ),
    (
        "basic-tee",
        "tees",
        "Футболка базовая",
        "Oddiy futbolka",
        "Basic tee",
        190_000,
        None,
        [("black", "tee-form-black"), ("ivory", "tee-form-ivory")],
        "tops",
        95,
    ),
    (
        "striped-longsleeve",
        "tees",
        "Лонгслив в полоску",
        "Chiziqli longsliv",
        "Striped longsleeve",
        280_000,
        None,
        [("ivory", "longsleeve-line-ink")],
        "tops",
        40,
    ),
    (
        "wide-trousers",
        "trousers",
        "Брюки широкие",
        "Keng shim",
        "Wide trousers",
        480_000,
        None,
        [("black", "trousers-fold-black")],
        "bottoms",
        65,
    ),
    (
        "chinos",
        "trousers",
        "Чиносы",
        "Chinos",
        "Chinos",
        450_000,
        None,
        [("sand", "chinos-plain-stone")],
        "bottoms",
        55,
    ),
    (
        "straight-jeans",
        "trousers",
        "Джинсы прямые",
        "To‘g‘ri jinsi",
        "Straight jeans",
        520_000,
        None,
        [("denim", "jeans-drift-denim")],
        "bottoms",
        75,
    ),
    (
        "cargo-trousers",
        "trousers",
        "Карго",
        "Kargo shim",
        "Cargo trousers",
        560_000,
        None,
        [("olive", "cargo-route-olive")],
        "bottoms",
        50,
    ),
    (
        "joggers",
        "trousers",
        "Джоггеры",
        "Joggerlar",
        "Joggers",
        330_000,
        None,
        [("ash", "joggers-off-ash")],
        "bottoms",
        45,
    ),
    (
        "rib-beanie",
        "headwear",
        "Шапка вязаная",
        "To‘qilgan shapka",
        "Rib beanie",
        120_000,
        None,
        [("black", "beanie-rib-black")],
        "",
        35,
    ),
    (
        "six-panel-cap",
        "headwear",
        "Кепка",
        "Kepka",
        "Six-panel cap",
        150_000,
        None,
        [("olive", "cap-shade-olive")],
        "",
        30,
    ),
    (
        "crossbody-bag",
        "bags",
        "Сумка через плечо",
        "Yelka sumkasi",
        "Crossbody bag",
        390_000,
        None,
        [("graphite", "bag-transit-charcoal")],
        "",
        25,
    ),
]

DESCRIPTION = (
    "Демо-товар для разработки. Описание вещи: посадка, плотность ткани, особенности кроя — две-три строки от магазина."
)

PAGES = [
    (
        "delivery",
        "Доставка",
        "Yetkazib berish",
        "Delivery",
        "## Курьер по Бухаре\n\n1–2 дня.\n\n## По Узбекистану\n\n2–5 дней.\n\n## Самовывоз\n\n"
        "Ул. Академика Ибрагима Муминова, 20/1, ежедневно 10:00–22:00.\n\n[Стоимость и сроки уточнит магазин.]",
    ),
    (
        "payment",
        "Оплата",
        "To‘lov",
        "Payment",
        "Картой онлайн через Atmos или при получении — наличными или картой.\n\n[Текст уточнит магазин.]",
    ),
    ("returns", "Возврат", "Qaytarish", "Returns", "[Условия возврата пришлёт магазин.]"),
    (
        "contacts",
        "Контакты",
        "Aloqa",
        "Contacts",
        "Телефон: +998 50 900 88 58\n\n"
        "Адрес: ул. Академика Ибрагима Муминова, 20/1 — напротив Крытого рынка, Бухара.\n\n"
        "Ежедневно 10:00–22:00.",
    ),
    (
        "offer",
        "Публичная оферта",
        "Ommaviy oferta",
        "Public offer",
        "[Текст оферты подготовит юрист.]",
    ),
    (
        "privacy",
        "Политика конфиденциальности",
        "Maxfiylik siyosati",
        "Privacy policy",
        "[Текст политики подготовит юрист.]",
    ),
]


# Цены доставки — примерные, владелец задаёт свои в админке.
DELIVERY = [
    (
        "bukhara",
        "courier",
        "Курьером по Бухаре",
        "Buxoro boʻylab kuryer",
        "Courier in Bukhara",
        "в день заказа или завтра",
        "bugun yoki ertaga",
        "today or tomorrow",
        25_000,
        1_000_000,
    ),
    (
        "uzbekistan",
        "courier",
        "Доставка по Узбекистану",
        "Oʻzbekiston boʻylab",
        "Across Uzbekistan",
        "2–4 дня",
        "2–4 kun",
        "2–4 days",
        0,
        1_500_000,
    ),
    (
        "pickup",
        "pickup",
        "Самовывоз из магазина",
        "Doʻkondan olib ketish",
        "Pick up in store",
        "Бухара, магазин Rise — через 2 часа",
        "Buxoro, Rise doʻkoni — 2 soatdan keyin",
        "Bukhara, Rise store — in 2 hours",
        0,
        None,
    ),
]
REGIONS = [
    ("Ташкент", "Toshkent", "Tashkent", 40_000),
    ("Самарканд", "Samarqand", "Samarkand", 40_000),
    ("Навои", "Navoiy", "Navoi", 35_000),
    ("Кашкадарья", "Qashqadaryo", "Kashkadarya", 45_000),
    ("Андижан", "Andijon", "Andijan", 55_000),
    ("Фергана", "Fargʻona", "Fergana", 55_000),
    ("Наманган", "Namangan", "Namangan", 55_000),
    ("Хорезм", "Xorazm", "Khorezm", 45_000),
    ("Каракалпакстан", "Qoraqalpogʻiston", "Karakalpakstan", 60_000),
]


class Command(BaseCommand):
    help = "Заполняет каталог демо-данными для разработки."

    def add_arguments(self, parser):
        parser.add_argument("--images", type=Path, default=DEFAULT_IMAGES, help="папка с демо-фото")
        parser.add_argument("--force", action="store_true", help="разрешить запуск при DEBUG=False")

    @transaction.atomic
    def handle(self, *args, images: Path, force: bool, **options):
        if not settings.DEBUG and not force:
            raise CommandError("Демо-данные — только для разработки. На стейдже добавьте --force.")
        if not images.is_dir():
            raise CommandError(f"Нет папки с фото: {images}")

        colors = {}
        for position, (slug, ru, uz, en, hex_value) in enumerate(COLORS):
            colors[slug], _ = Color.objects.update_or_create(
                slug=slug,
                defaults={
                    "name_ru": ru,
                    "name_uz": uz,
                    "name_en": en,
                    "hex": hex_value,
                    "position": position,
                },
            )

        scales = {}
        for key, (name, kind, values) in SCALES.items():
            scales[key], _ = SizeScale.objects.update_or_create(name=name, defaults={"kind": kind})
            for position, value in enumerate(values):
                Size.objects.update_or_create(scale=scales[key], value=value, defaults={"position": position})

        chart, _ = SizeChart.objects.update_or_create(
            name="Верх: футболки, худи, куртки",
            defaults={"scale": scales["tops"], "note_ru": "Измерения тела в сантиметрах."},
        )
        for size, chest, waist in zip(scales["tops"].sizes.all(), range(92, 200, 6), range(78, 200, 6), strict=False):
            SizeChartRow.objects.update_or_create(chart=chart, size=size, defaults={"chest": chest, "waist": waist})

        categories = {}
        for position, (slug, parent, ru, uz, en, scale) in enumerate(CATEGORIES):
            categories[slug], _ = Category.objects.update_or_create(
                slug=slug,
                defaults={
                    "parent": categories.get(parent),
                    "name_ru": ru,
                    "name_uz": uz,
                    "name_en": en,
                    "size_scale": scales[scale],
                    "position": position,
                },
            )

        for (
            slug,
            category,
            ru,
            uz,
            en,
            price,
            old_price,
            product_colors,
            tryon,
            popularity,
        ) in PRODUCTS:
            product, _ = Product.objects.update_or_create(
                slug=slug,
                defaults={
                    "category": categories[category],
                    "name_ru": ru,
                    "name_uz": uz,
                    "name_en": en,
                    "description_ru": DESCRIPTION,
                    "composition_ru": "100% хлопок",
                    "composition_en": "100% cotton",
                    "fit_ru": "Прямая",
                    "care_ru": "Стирка при 30 °C, не отбеливать.",
                    "price": price,
                    "old_price": old_price,
                    "is_published": True,
                    "popularity": popularity,
                    "tryon_enabled": bool(tryon),
                    "tryon_category": tryon,
                    "size_chart": chart if categories[category].size_scale == scales["tops"] else None,
                },
            )
            scale = product.effective_size_scale
            sizes = list(scale.sizes.all()) if scale and scale.kind != SizeScale.Kind.ONE_SIZE else [None]
            for color_position, (color_slug, image_name) in enumerate(product_colors):
                product_color, _ = ProductColor.objects.update_or_create(
                    product=product, color=colors[color_slug], defaults={"position": color_position}
                )
                image_path = images / f"{image_name}.webp"
                if not product_color.images.exists():
                    with image_path.open("rb") as handle:
                        ProductImage.objects.create(
                            product=product,
                            color=product_color,
                            image=File(handle, name=image_path.name),
                            position=0,
                        )
                if tryon and not product_color.tryon_asset:
                    with image_path.open("rb") as handle:
                        product_color.tryon_asset.save(image_path.name, File(handle), save=True)
                for size_index, size in enumerate(sizes):
                    # Последний размер первого цвета — нет в наличии, предпоследний — осталось мало.
                    stock = 6
                    if color_position == 0 and size_index == len(sizes) - 1 and size is not None:
                        stock = 0
                    elif color_position == 0 and size_index == len(sizes) - 2:
                        stock = 2
                    Variant.objects.update_or_create(
                        product=product,
                        color=product_color,
                        size=size,
                        defaults={
                            "sku": build_sku(product, color_slug, size.value if size else None),
                            "stock": stock,
                        },
                    )

        Banner.objects.update_or_create(
            position=0,
            defaults={
                "title_ru": "Гардероб без лишнего",
                "title_uz": "Ortiqchasiz garderob",
                "title_en": "A wardrobe without excess",
                "subtitle_ru": "Чистые силуэты, премиальные ткани, честные цены.",
                "subtitle_uz": "Toza siluetlar, premium matolar, halol narxlar.",
                "subtitle_en": "Clean silhouettes, premium fabrics, honest prices.",
                "eyebrow_ru": "Новая коллекция",
                "eyebrow_uz": "Yangi kolleksiya",
                "eyebrow_en": "New collection",
                "product": Product.objects.get(slug="denim-jacket"),
                "link": "/catalog/clothing",
            },
        )
        look, _ = Collection.objects.update_or_create(
            slug="look-01",
            defaults={
                "name_ru": "Образ 01 — на каждый день",
                "name_uz": "Obraz 01",
                "name_en": "Look 01 — everyday",
            },
        )
        for position, slug in enumerate(["work-jacket", "basic-tee", "wide-trousers"]):
            CollectionItem.objects.update_or_create(
                collection=look,
                product=Product.objects.get(slug=slug),
                defaults={"position": position},
            )

        for slug, ru, uz, en, body in PAGES:
            Page.objects.update_or_create(
                slug=slug,
                defaults={"title_ru": ru, "title_uz": uz, "title_en": en, "body_ru": body},
            )

        for position, (code, kind, ru, uz, en, eta_ru, eta_uz, eta_en, price, free_from) in enumerate(DELIVERY):
            method, _ = DeliveryMethod.objects.update_or_create(
                code=code,
                defaults={
                    "kind": kind,
                    "name_ru": ru,
                    "name_uz": uz,
                    "name_en": en,
                    "eta_ru": eta_ru,
                    "eta_uz": eta_uz,
                    "eta_en": eta_en,
                    "price": price,
                    "free_from": free_from,
                    "position": position,
                },
            )
            if code == "uzbekistan":
                for zone_position, (zone_ru, zone_uz, zone_en, zone_price) in enumerate(REGIONS):
                    DeliveryZone.objects.update_or_create(
                        method=method,
                        name_ru=zone_ru,
                        defaults={
                            "name_uz": zone_uz,
                            "name_en": zone_en,
                            "price": zone_price,
                            "position": zone_position,
                        },
                    )
        PromoCode.objects.update_or_create(
            code="RISE10", defaults={"kind": PromoCode.Kind.PERCENT, "value": 10, "min_subtotal": 300_000}
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Готово: товаров {Product.objects.count()}, вариантов {Variant.objects.count()}, "
                f"категорий {Category.objects.count()}."
            )
        )
