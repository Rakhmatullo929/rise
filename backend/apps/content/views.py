from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Category
from apps.catalog.views import PublicAPIView, card_queryset

from .models import Banner, Collection, Page
from .serializers import HomeSerializer, PageSerializer

NEW_ARRIVALS = 8
COLLECTION_SIZE = 8


@extend_schema_view(get=extend_schema(operation_id="content_home", responses=HomeSerializer, tags=["content"]))
class HomeView(PublicAPIView, APIView):
    """Всё для главной одним запросом: баннеры, категории, новинки, подборки."""

    def get(self, request):
        banners = list(Banner.objects.filter(is_active=True))
        collections = list(Collection.objects.filter(show_on_home=True).prefetch_related("items"))

        product_ids = {b.product_id for b in banners if b.product_id}
        for collection in collections:
            product_ids |= {item.product_id for item in collection.items.all()}
        cards = {product.pk: product for product in card_queryset().filter(pk__in=product_ids)}

        collection_products = {
            collection.pk: [cards[item.product_id] for item in collection.items.all() if item.product_id in cards][
                :COLLECTION_SIZE
            ]
            for collection in collections
        }
        context = {
            "request": request,
            "banner_products": cards,
            "collection_products": collection_products,
        }
        data = {
            "banners": banners,
            "categories": Category.objects.filter(parent__isnull=True, is_published=True).prefetch_related("children"),
            "new_arrivals": card_queryset().order_by("-published_at", "-id")[:NEW_ARRIVALS],
            "collections": [c for c in collections if collection_products[c.pk]],
        }
        return Response(HomeSerializer(data, context=context).data)


@extend_schema_view(get=extend_schema(operation_id="content_page", responses=PageSerializer, tags=["content"]))
class PageView(PublicAPIView, APIView):
    def get(self, request, slug: str):
        page = get_object_or_404(Page, slug=slug, is_published=True)
        return Response(PageSerializer(page).data)
