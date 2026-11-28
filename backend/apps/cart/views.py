from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Variant
from apps.core.guest import remember_guest_token

from . import services
from .models import CartItem
from .serializers import CartAddSerializer, CartQuantitySerializer, CartSerializer, cart_data

TAGS = ["cart"]


def respond(cart, new_guest_token=None, status=200) -> Response:
    items, notices = services.refresh(cart)
    response = Response(CartSerializer(cart_data(items, notices)).data, status=status)
    if new_guest_token:
        remember_guest_token(response, new_guest_token)
    return response


class CartView(APIView):
    """Корзина гостя (по токену гостя) или покупателя. При каждом показе сверяется с каталогом."""

    permission_classes = [permissions.AllowAny]

    @extend_schema(operation_id="cart", responses=CartSerializer, tags=TAGS)
    def get(self, request):
        return respond(services.find_cart(request))


class CartItemsView(APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(operation_id="cart_add", request=CartAddSerializer, responses={201: CartSerializer}, tags=TAGS)
    def post(self, request):
        data = CartAddSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        variant = get_object_or_404(
            Variant.objects.select_related("product__category"), pk=data.validated_data["variant_id"]
        )
        cart, new_token = services.get_or_create_cart(request)
        services.add_item(cart, variant, data.validated_data["quantity"])
        return respond(cart, new_token, status=201)


class CartItemView(APIView):
    permission_classes = [permissions.AllowAny]

    def _item(self, request, pk) -> CartItem:
        cart = services.find_cart(request)
        return get_object_or_404(CartItem.objects.select_related("variant", "cart"), pk=pk, cart=cart)

    @extend_schema(operation_id="cart_update", request=CartQuantitySerializer, responses=CartSerializer, tags=TAGS)
    def patch(self, request, pk: int):
        item = self._item(request, pk)
        data = CartQuantitySerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.set_quantity(item.cart, item.variant, data.validated_data["quantity"], item=item)
        return respond(item.cart)

    @extend_schema(operation_id="cart_remove", responses=CartSerializer, tags=TAGS)
    def delete(self, request, pk: int):
        item = self._item(request, pk)
        cart = item.cart
        item.delete()
        return respond(cart)
