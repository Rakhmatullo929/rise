from django.db import models
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.core.i18n import TranslatedField, current_lang, translate

from .models import Category, Color, Product, ProductColor, SizeChart, SizeChartRow, Variant

LOW_STOCK = 2


class StockLevel(models.TextChoices):
    IN_STOCK = "in_stock", "Есть"
    LOW = "low", "Осталось мало"
    OUT = "out", "Нет в наличии"


def stock_level(stock: int) -> str:
    if stock <= 0:
        return StockLevel.OUT
    return StockLevel.LOW if stock <= LOW_STOCK else StockLevel.IN_STOCK


def image_url(field) -> str | None:
    return field.url if field else None


def discount_percent(price: int, old_price: int | None) -> int | None:
    if not old_price or old_price <= price:
        return None
    return round((old_price - price) * 100 / old_price)


class ColorSerializer(serializers.ModelSerializer):
    name = TranslatedField()

    class Meta:
        model = Color
        fields = ("slug", "name", "hex")


class CategoryLinkSerializer(serializers.ModelSerializer):
    name = TranslatedField()

    class Meta:
        model = Category
        fields = ("slug", "name")


class CategorySerializer(serializers.ModelSerializer):
    name = TranslatedField()
    children = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ("slug", "name", "children")

    @extend_schema_field(CategoryLinkSerializer(many=True))
    def get_children(self, obj):
        children = [child for child in obj.children.all() if child.is_published]
        return CategoryLinkSerializer(children, many=True).data


class CardColorSerializer(serializers.Serializer):
    slug = serializers.CharField(source="color.slug")
    name = serializers.SerializerMethodField()
    hex = serializers.CharField(source="color.hex")

    def get_name(self, obj: ProductColor) -> str:
        return translate(obj.color, "name")


class ProductCardSerializer(serializers.ModelSerializer):
    """Товар в сетке каталога, подборках и поиске."""

    name = TranslatedField()
    price = serializers.SerializerMethodField()
    old_price = serializers.SerializerMethodField()
    discount_percent = serializers.SerializerMethodField()
    is_new = serializers.BooleanField(read_only=True)
    in_stock = serializers.SerializerMethodField()
    image = serializers.SerializerMethodField()
    colors = CardColorSerializer(many=True, read_only=True)

    class Meta:
        model = Product
        fields = (
            "slug",
            "name",
            "price",
            "old_price",
            "discount_percent",
            "is_new",
            "in_stock",
            "tryon_enabled",
            "image",
            "colors",
        )

    def get_price(self, obj) -> int:
        return getattr(obj, "min_price", None) or obj.price

    def get_old_price(self, obj) -> int | None:
        return obj.old_price

    def get_discount_percent(self, obj) -> int | None:
        return discount_percent(self.get_price(obj), obj.old_price)

    def get_in_stock(self, obj) -> bool:
        stock = getattr(obj, "stock_total", None)
        if stock is None:
            stock = sum(variant.stock for variant in obj.variants.all())
        return stock > 0

    def get_image(self, obj) -> str | None:
        images = list(obj.images.all())
        return image_url(images[0].image) if images else None


class ProductColorDetailSerializer(serializers.Serializer):
    slug = serializers.CharField(source="color.slug")
    name = serializers.SerializerMethodField()
    hex = serializers.CharField(source="color.hex")
    images = serializers.SerializerMethodField()
    tryon_available = serializers.SerializerMethodField()

    def get_name(self, obj) -> str:
        return translate(obj.color, "name")

    def get_images(self, obj) -> list[str]:
        product_images = self.context["product_images"]
        own = [image for image in product_images if image.color_id == obj.pk]
        shared = [image for image in product_images if image.color_id is None]
        return [image.image.url for image in own + shared]

    def get_tryon_available(self, obj) -> bool:
        return bool(obj.product.tryon_enabled and obj.tryon_asset)


class VariantSerializer(serializers.ModelSerializer):
    color = serializers.CharField(source="color.color.slug")
    size = serializers.CharField(source="size.value", allow_null=True)
    price = serializers.IntegerField(source="effective_price")
    old_price = serializers.IntegerField(source="effective_old_price", allow_null=True)
    stock_level = serializers.SerializerMethodField()

    class Meta:
        model = Variant
        fields = ("id", "sku", "color", "size", "price", "old_price", "stock_level")

    @extend_schema_field(serializers.ChoiceField(choices=StockLevel.choices))
    def get_stock_level(self, obj) -> str:
        return stock_level(obj.stock)


class SizeChartRowSerializer(serializers.Serializer):
    size = serializers.CharField()
    values = serializers.ListField(child=serializers.CharField(allow_null=True))


class SizeChartSerializer(serializers.Serializer):
    columns = serializers.ListField(child=serializers.CharField())
    rows = SizeChartRowSerializer(many=True)
    note = serializers.CharField()


COLUMN_LABELS = {
    "chest": {"ru": "Грудь", "uz": "Koʻkrak", "en": "Chest"},
    "waist": {"ru": "Талия", "uz": "Bel", "en": "Waist"},
    "hips": {"ru": "Бёдра", "uz": "Son", "en": "Hips"},
    "length": {"ru": "Длина", "uz": "Uzunlik", "en": "Length"},
    "sleeve": {"ru": "Рукав", "uz": "Yeng", "en": "Sleeve"},
    "foot_length": {"ru": "Стопа", "uz": "Oyoq", "en": "Foot"},
}


def size_chart_data(chart: SizeChart | None) -> dict | None:
    if chart is None:
        return None
    rows: list[SizeChartRow] = list(chart.rows.select_related("size"))
    used = [m for m in SizeChartRow.MEASURES if any(getattr(row, m) is not None for row in rows)]
    lang = current_lang()
    return {
        "columns": [COLUMN_LABELS[m][lang] for m in used],
        "rows": [
            {
                "size": row.size.value,
                "values": [None if getattr(row, m) is None else str(getattr(row, m)) for m in used],
            }
            for row in rows
        ],
        "note": translate(chart, "note"),
    }


class ProductDetailSerializer(ProductCardSerializer):
    description = TranslatedField()
    composition = TranslatedField()
    fit = TranslatedField()
    care = TranslatedField()
    category = serializers.SerializerMethodField()
    colors = serializers.SerializerMethodField()
    sizes = serializers.SerializerMethodField()
    variants = VariantSerializer(many=True, read_only=True)
    size_chart = serializers.SerializerMethodField()
    related = serializers.SerializerMethodField()

    class Meta(ProductCardSerializer.Meta):
        fields = (
            *ProductCardSerializer.Meta.fields,
            "description",
            "composition",
            "fit",
            "care",
            "season",
            "tryon_category",
            "category",
            "sizes",
            "variants",
            "size_chart",
            "related",
        )

    @extend_schema_field(CategoryLinkSerializer(many=True))
    def get_category(self, obj) -> list:
        """Цепочка для хлебных крошек: от верхней категории к категории товара."""
        chain = [obj.category.parent, obj.category] if obj.category.parent_id else [obj.category]
        return CategoryLinkSerializer(chain, many=True).data

    @extend_schema_field(ProductColorDetailSerializer(many=True))
    def get_colors(self, obj):
        context = {**self.context, "product_images": list(obj.images.all())}
        return ProductColorDetailSerializer(obj.colors.all(), many=True, context=context).data

    def get_sizes(self, obj) -> list[str]:
        seen: dict[str, int] = {}
        for variant in obj.variants.all():
            if variant.size and variant.size.value not in seen:
                seen[variant.size.value] = variant.size.position
        return sorted(seen, key=lambda value: seen[value])

    @extend_schema_field(SizeChartSerializer(allow_null=True))
    def get_size_chart(self, obj):
        return size_chart_data(obj.size_chart)

    @extend_schema_field(ProductCardSerializer(many=True))
    def get_related(self, obj):
        return ProductCardSerializer(self.context.get("related", []), many=True, context=self.context).data


class FacetSizeSerializer(serializers.Serializer):
    value = serializers.CharField()


class PriceRangeSerializer(serializers.Serializer):
    min = serializers.IntegerField(allow_null=True)
    max = serializers.IntegerField(allow_null=True)


class FacetsSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    sizes = serializers.ListField(child=serializers.CharField())
    colors = ColorSerializer(many=True)
    price = PriceRangeSerializer()


class SuggestProductSerializer(serializers.Serializer):
    slug = serializers.CharField()
    name = serializers.CharField()
    price = serializers.IntegerField()
    image = serializers.CharField(allow_null=True)


class SuggestSerializer(serializers.Serializer):
    products = SuggestProductSerializer(many=True)
    categories = CategoryLinkSerializer(many=True)
