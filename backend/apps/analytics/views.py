from django.core.cache import cache
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.net import client_ip

from .models import Event
from .services import track

CLIENT_EVENTS = [Event.Name.PRODUCT_VIEW, Event.Name.ADD_TO_CART, Event.Name.BEGIN_CHECKOUT]
PER_MINUTE = 120


class EventSerializer(serializers.Serializer):
    name = serializers.ChoiceField(choices=[(n.value, n.label) for n in CLIENT_EVENTS])
    session_id = serializers.CharField(max_length=64, required=False, allow_blank=True)
    platform = serializers.ChoiceField(choices=["web", "ios", "android"], default="web")
    product_slug = serializers.CharField(max_length=50, required=False, allow_blank=True)
    value = serializers.IntegerField(min_value=0, required=False, default=0)


class EventView(APIView):
    """События с сайта и из приложения. Покупка и примерка пишутся сервером — их отсюда не принимаем."""

    permission_classes = [permissions.AllowAny]

    @extend_schema(operation_id="analytics_event", request=EventSerializer, responses={202: None}, tags=["analytics"])
    def post(self, request):
        key = f"analytics:{client_ip(request)}"
        cache.add(key, 0, timeout=60)
        if cache.incr(key) > PER_MINUTE:
            return Response(status=status.HTTP_429_TOO_MANY_REQUESTS)
        data = EventSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        track(user=request.user, **data.validated_data)
        return Response(status=status.HTTP_202_ACCEPTED)
