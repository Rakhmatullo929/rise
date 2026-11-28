import uuid

from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Product
from apps.catalog.serializers import ProductCardSerializer
from apps.catalog.views import card_queryset
from apps.core.guest import read_guest_token, remember_guest_token

from .models import WishlistItem
from .services import owner_filter

TAGS = ["wishlist"]


class WishlistAddSerializer(serializers.Serializer):
    product = serializers.SlugField(help_text="Адрес товара")


def wishlist_response(request, guest_token, new_token=None, status=200) -> Response:
    owner = owner_filter(request, guest_token)
    slugs = []
    if request.user.is_authenticated or guest_token:
        slugs = list(WishlistItem.objects.filter(**owner).values_list("product_id", flat=True))
    products = card_queryset().filter(pk__in=slugs) if slugs else Product.objects.none()
    order = {pk: index for index, pk in enumerate(slugs)}
    data = ProductCardSerializer(sorted(products, key=lambda p: order[p.pk]), many=True).data
    response = Response(data, status=status)
    if new_token:
        remember_guest_token(response, new_token)
    return response


class WishlistView(APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(operation_id="wishlist", responses=ProductCardSerializer(many=True), tags=TAGS)
    def get(self, request):
        return wishlist_response(request, read_guest_token(request))

    @extend_schema(
        operation_id="wishlist_add",
        request=WishlistAddSerializer,
        responses={201: ProductCardSerializer(many=True)},
        tags=TAGS,
    )
    def post(self, request):
        data = WishlistAddSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        product = get_object_or_404(Product.objects.published(), slug=data.validated_data["product"])
        guest_token, new_token = read_guest_token(request), None
        if not request.user.is_authenticated and guest_token is None:
            guest_token = new_token = uuid.uuid4()
        WishlistItem.objects.get_or_create(product=product, **owner_filter(request, guest_token))
        return wishlist_response(request, guest_token, new_token, status=201)


class WishlistItemView(APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(operation_id="wishlist_remove", responses=ProductCardSerializer(many=True), tags=TAGS)
    def delete(self, request, slug: str):
        guest_token = read_guest_token(request)
        if request.user.is_authenticated or guest_token:
            WishlistItem.objects.filter(product__slug=slug, **owner_filter(request, guest_token)).delete()
        return wishlist_response(request, guest_token)
