import hashlib
import hmac
import ipaddress
import logging

from django.conf import settings
from django.http import Http404, HttpResponseRedirect
from django.shortcuts import get_object_or_404, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import permissions, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.net import client_ip

from .models import Payment
from .providers import PaymentError, return_url
from .services import sync_payment

logger = logging.getLogger(__name__)


def atmos_sign_ok(data: dict) -> bool:
    """Подпись Atmos — хеш строки store_id+transaction_id+invoice+amount+api_key.

    Алгоритм в документации не назван: принимаем md5 и sha256. Обе подписи требуют знать api_key.
    """
    if not settings.ATMOS_API_KEY:
        return False
    raw = "".join(str(data.get(key, "")) for key in ("store_id", "transaction_id", "invoice", "amount"))
    raw = (raw + settings.ATMOS_API_KEY).encode()
    sign = str(data.get("sign", "")).lower()
    return any(hmac.compare_digest(sign, algo(raw).hexdigest()) for algo in (hashlib.md5, hashlib.sha256))


def ip_allowed(request) -> bool:
    networks = settings.ATMOS_CALLBACK_NETWORKS
    if not networks:
        return True
    try:
        address = ipaddress.ip_address(client_ip(request) or "")
    except ValueError:
        return False
    return any(address in ipaddress.ip_network(net, strict=False) for net in networks)


CallbackAnswer = inline_serializer(
    "PaymentCallbackAnswer", {"status": serializers.IntegerField(), "message": serializers.CharField()}
)


class AtmosCallbackView(APIView):
    """Уведомление Atmos об оплате. Это только сигнал: статус проверяется запросом к Atmos."""

    authentication_classes: list = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(operation_id="payments_atmos_callback", request=None, responses=CallbackAnswer, tags=["payments"])
    def post(self, request):
        data = request.data
        if not ip_allowed(request):
            logger.warning("Atmos callback с чужого адреса %s", client_ip(request))
            return Response({"status": 0, "message": "Доступ запрещён"}, status=403)
        if not atmos_sign_ok(data):
            return Response({"status": 0, "message": "Неверная подпись"}, status=400)
        payment = Payment.objects.filter(
            provider=Payment.Provider.ATMOS, external_id=str(data.get("transaction_id"))
        ).first()
        if payment is None:
            return Response({"status": 0, "message": "Транзакция не найдена"})
        try:
            sync_payment(payment)
        except PaymentError:
            logger.exception("Atmos callback: не удалось проверить %s", payment.external_id)
            return Response({"status": 0, "message": "Повторите позже"}, status=503)
        return Response({"status": 1, "message": "Успешно"})


@csrf_exempt
@require_http_methods(["GET", "POST"])
def fake_checkout(request, external_id: str):
    """Тестовая страница оплаты. Работает только при PAYMENT_PROVIDER=fake."""
    if settings.PAYMENT_PROVIDER != Payment.Provider.FAKE:
        raise Http404
    payment = get_object_or_404(Payment.objects.select_related("order"), provider="fake", external_id=external_id)
    if request.method == "POST":
        if payment.status == Payment.Status.PENDING:
            payment.raw = {"result": "paid" if request.POST.get("action") == "pay" else "declined"}
            payment.save(update_fields=["raw"])
            sync_payment(payment)
        return HttpResponseRedirect(return_url(payment.order))
    return render(
        request,
        "payments/fake_checkout.html",
        {"payment": payment, "order": payment.order, "amount": f"{payment.amount:,}".replace(",", " ")},
    )
