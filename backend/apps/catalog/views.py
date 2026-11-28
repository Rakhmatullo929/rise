from django.contrib.postgres.search import TrigramWordSimilarity
from django.db.models import Exists, F, Min, OuterRef, Prefetch, Q, QuerySet, Sum
from django.db.models.functions import Coalesce, Greatest, Lower
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Category, Color, Product, ProductColor, ProductImage, Size, Variant
from .serializers import (
    CategorySerializer,
    FacetsSerializer,
    ProductCardSerializer,
    ProductDetailSerializer,
    SuggestSerializer,
)


class PublicAPIView:
    authentication_classes: list = []
    permission_classes = [AllowAny]


def card_queryset() -> QuerySet[Product]:
    """Опубликованные товары с ценой «от», остатком, цветами и фото — всё, что нужно карточке."""
    return (
        Product.objects.published()
        .annotate(
            min_price=Coalesce(Min(Coalesce("variants__price", "price")), F("price")),
            stock_total=Coalesce(Sum("variants__stock"), 0),
        )
        .prefetch_related(
            Prefetch("colors", queryset=ProductColor.objects.select_related("color")),
            Prefetch("images", queryset=ProductImage.objects.order_by("position", "id")),
        )
    )


class ProductFilter(serializers.Serializer):
    category = serializers.SlugField(required=False, help_text="Адрес категории; включает подкатегории")
    size = serializers.CharField(required=False, help_text="Размеры через запятую: M,L")
    color = serializers.CharField(required=False, help_text="Коды цветов через запятую: black,navy")
    price_min = serializers.IntegerField(required=False, min_value=0)
    price_max = serializers.IntegerField(required=False, min_value=0)
    in_stock = serializers.BooleanField(required=False, default=False)
    tryon = serializers.BooleanField(required=False, default=False, help_text="Только с примеркой")
    q = serializers.CharField(required=False, max_length=100, help_text="Поиск по названию и артикулу")
    sort = serializers.ChoiceField(
        required=False,
        choices=["new", "price_asc", "price_desc", "popular"],
        help_text="По умолчанию: новинки, а при поиске — по совпадению",
    )


FILTER_PARAMETERS = [ProductFilter]


def _csv(value: str | None) -> list[str]:
    return [part.strip() for part in (value or "").split(",") if part.strip()]


SEARCH_SIMILARITY = 0.45


def apply_search(queryset: QuerySet[Product], q: str) -> QuerySet[Product]:
    """Поиск по названию на трёх языках и по артикулу, с опечатками: «кртка» находит «Куртка».

    Сходство считается со словом названия в нижнем регистре. Порог 0.45 подобран на демо-каталоге:
    опечатка в одну букву даёт ~0.5, случайные совпадения — до 0.2.
    """
    term = q.lower()
    sku_match = Exists(Variant.objects.filter(product=OuterRef("pk"), sku__iexact=q))
    contains = Q()
    for lang in ("ru", "uz", "en"):
        contains |= Q(**{f"name_{lang}__icontains": q})
    return queryset.annotate(
        relevance=Greatest(
            TrigramWordSimilarity(term, Lower("name_ru")),
            TrigramWordSimilarity(term, Lower("name_uz")),
            TrigramWordSimilarity(term, Lower("name_en")),
        )
    ).filter(contains | sku_match | Q(relevance__gte=SEARCH_SIMILARITY))


def filter_products(queryset: QuerySet[Product], params: dict, *, with_sort: bool = True) -> QuerySet[Product]:
    if params.get("category"):
        queryset = queryset.filter(Q(category__slug=params["category"]) | Q(category__parent__slug=params["category"]))

    variant_filter = Q(product=OuterRef("pk"))
    sizes, colors = _csv(params.get("size")), _csv(params.get("color"))
    if sizes:
        variant_filter &= Q(size__value__in=sizes)
    if colors:
        variant_filter &= Q(color__color__slug__in=colors)
    if params.get("in_stock") or sizes:
        variant_filter &= Q(stock__gt=0)
    if sizes or colors or params.get("in_stock"):
        queryset = queryset.filter(Exists(Variant.objects.filter(variant_filter)))

    if params.get("tryon"):
        queryset = queryset.filter(tryon_enabled=True)
    if params.get("price_min") is not None:
        queryset = queryset.filter(min_price__gte=params["price_min"])
    if params.get("price_max") is not None:
        queryset = queryset.filter(min_price__lte=params["price_max"])
    if params.get("q"):
        queryset = apply_search(queryset, params["q"])

    if not with_sort:
        return queryset
    sort = params.get("sort") or ("relevance" if params.get("q") else "new")
    ordering = {
        "new": ("-published_at", "-id"),
        "price_asc": ("min_price", "-id"),
        "price_desc": ("-min_price", "-id"),
        "popular": ("-popularity", "-published_at"),
        "relevance": ("-relevance", "-popularity"),
    }[sort]
    return queryset.order_by(*ordering)


@extend_schema_view(get=extend_schema(operation_id="catalog_categories", tags=["catalog"]))
class CategoryListView(PublicAPIView, generics.ListAPIView):
    """Дерево опубликованных категорий: верхний уровень и подкатегории."""

    serializer_class = CategorySerializer
    pagination_class = None

    def get_queryset(self):
        return (
            Category.objects.filter(parent__isnull=True, is_published=True)
            .prefetch_related("children")
            .order_by("position", "name_ru")
        )


@extend_schema_view(get=extend_schema(operation_id="catalog_products", parameters=FILTER_PARAMETERS, tags=["catalog"]))
class ProductListView(PublicAPIView, generics.ListAPIView):
    """Каталог с фильтрами, поиском и сортировкой."""

    serializer_class = ProductCardSerializer

    def get_queryset(self):
        params = ProductFilter(data=self.request.query_params)
        params.is_valid(raise_exception=True)
        return filter_products(card_queryset(), params.validated_data)


@extend_schema_view(get=extend_schema(operation_id="catalog_product", tags=["catalog"]))
class ProductDetailView(PublicAPIView, generics.RetrieveAPIView):
    serializer_class = ProductDetailSerializer
    lookup_field = "slug"

    def get_queryset(self):
        return (
            card_queryset()
            .select_related("category__parent", "size_chart")
            .prefetch_related(
                Prefetch("variants", queryset=Variant.objects.select_related("color__color", "size")),
            )
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if "slug" in self.kwargs:
            product = get_object_or_404(Product.objects.published(), slug=self.kwargs["slug"])
            context["related"] = (
                card_queryset()
                .filter(category=product.category_id)
                .exclude(pk=product.pk)
                .order_by("-popularity", "-published_at")[:4]
            )
        return context


@extend_schema_view(
    get=extend_schema(
        operation_id="catalog_filters",
        parameters=FILTER_PARAMETERS,
        responses=FacetsSerializer,
        tags=["catalog"],
    )
)
class FacetsView(PublicAPIView, APIView):
    """Что можно выбрать в фильтрах для текущей категории или поиска: размеры, цвета, диапазон цен."""

    def get(self, request):
        params = ProductFilter(data=request.query_params)
        params.is_valid(raise_exception=True)
        base = {key: params.validated_data.get(key) for key in ("category", "q", "tryon")}
        products = filter_products(card_queryset(), base, with_sort=False)
        ids = list(products.values_list("pk", flat=True))
        prices = [price for price in products.values_list("min_price", flat=True) if price is not None]

        size_values: list[str] = []
        for value in (
            Size.objects.filter(variant__product__in=ids, variant__stock__gt=0)
            .order_by("scale_id", "position")
            .values_list("value", flat=True)
        ):
            if value not in size_values:
                size_values.append(value)

        colors = Color.objects.filter(productcolor__product__in=ids).distinct().order_by("position", "name_ru")
        data = {
            "count": len(ids),
            "sizes": size_values,
            "colors": colors,
            "price": {"min": min(prices, default=None), "max": max(prices, default=None)},
        }
        return Response(FacetsSerializer(data).data)


@extend_schema_view(
    get=extend_schema(
        operation_id="catalog_suggest",
        parameters=[OpenApiParameter("q", str, required=True)],
        responses=SuggestSerializer,
        tags=["catalog"],
    )
)
class SuggestView(PublicAPIView, APIView):
    """Подсказки в строке поиска: до 6 товаров и до 4 категорий."""

    def get(self, request):
        q = (request.query_params.get("q") or "").strip()[:100]
        if len(q) < 2:
            return Response({"products": [], "categories": []})
        products = apply_search(card_queryset(), q).order_by("-relevance", "-popularity")[:6]
        card = ProductCardSerializer(products, many=True, context={"request": request}).data
        categories = Category.objects.filter(is_published=True).filter(
            Q(name_ru__icontains=q) | Q(name_uz__icontains=q) | Q(name_en__icontains=q)
        )[:4]
        data = {
            "products": [
                {
                    "slug": item["slug"],
                    "name": item["name"],
                    "price": item["price"],
                    "image": item["image"],
                }
                for item in card
            ],
            "categories": categories,
        }
        return Response(SuggestSerializer(data).data)


class SitemapEntrySerializer(serializers.Serializer):
    slug = serializers.CharField()
    updated_at = serializers.DateTimeField()


class SitemapSerializer(serializers.Serializer):
    products = SitemapEntrySerializer(many=True)
    categories = SitemapEntrySerializer(many=True)
    pages = SitemapEntrySerializer(many=True)


@extend_schema_view(get=extend_schema(operation_id="catalog_sitemap", responses=SitemapSerializer, tags=["catalog"]))
class SitemapView(PublicAPIView, APIView):
    """Всё, что видно поисковикам: опубликованные товары, категории и страницы с датой изменения."""

    def get(self, request):
        from apps.content.models import Page

        fields = ("slug", "updated_at")
        return Response(
            {
                "products": list(Product.objects.published().values(*fields)),
                "categories": list(Category.objects.filter(is_published=True).values(*fields)),
                "pages": list(Page.objects.filter(is_published=True).values(*fields)),
            }
        )
