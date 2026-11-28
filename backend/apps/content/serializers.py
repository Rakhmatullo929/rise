from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.catalog.serializers import CategorySerializer, ProductCardSerializer, image_url
from apps.core.i18n import TranslatedField

from .models import Banner, Collection, Page


class BannerSerializer(serializers.ModelSerializer):
    title = TranslatedField()
    subtitle = TranslatedField()
    eyebrow = TranslatedField()
    image = serializers.SerializerMethodField()
    product = serializers.SerializerMethodField()

    class Meta:
        model = Banner
        fields = ("id", "title", "subtitle", "eyebrow", "image", "link", "product")

    def get_image(self, obj) -> str | None:
        return image_url(obj.image)

    @extend_schema_field(ProductCardSerializer(allow_null=True))
    def get_product(self, obj):
        card = self.context["banner_products"].get(obj.product_id)
        return ProductCardSerializer(card, context=self.context).data if card else None


class CollectionSerializer(serializers.ModelSerializer):
    name = TranslatedField()
    products = serializers.SerializerMethodField()

    class Meta:
        model = Collection
        fields = ("slug", "name", "products")

    @extend_schema_field(ProductCardSerializer(many=True))
    def get_products(self, obj):
        return ProductCardSerializer(self.context["collection_products"][obj.pk], many=True, context=self.context).data


class HomeSerializer(serializers.Serializer):
    banners = BannerSerializer(many=True)
    categories = CategorySerializer(many=True)
    new_arrivals = ProductCardSerializer(many=True)
    collections = CollectionSerializer(many=True)


class PageSerializer(serializers.ModelSerializer):
    title = TranslatedField()
    body = TranslatedField()

    class Meta:
        model = Page
        fields = ("slug", "title", "body", "updated_at")
