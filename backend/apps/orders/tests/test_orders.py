import hashlib
import uuid

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.cart.models import Cart, CartItem
from apps.catalog.models import Variant
from apps.catalog.tests import factories as f
from apps.core.sms import ConsoleSms
from apps.delivery.models import DeliveryMethod, DeliveryZone
from apps.orders import services
from apps.orders.models import Order
from apps.orders.tasks import expire_unpaid_orders
from apps.payments.models import Payment
from apps.payments.providers import AtmosProvider, Checked
from apps.promo.models import PromoCode
from apps.users.models import User

PHONE = "+998901234567"
ADDRESS = {"city": "Бухара", "street": "Накшбанди", "house": "12", "contact_name": "Азиз"}


@pytest.fixture
def shop(db):
    cat = f.category("jackets", size_scale=f.scale())
    jacket = f.product("jacket", cat, 900_000, stock=3)
    tee = f.product("tee", cat, 200_000, stock=10)
    bukhara = DeliveryMethod.objects.create(
        code="bukhara", name_ru="Курьером по Бухаре", price=25_000, free_from=1_000_000
    )
    regions = DeliveryMethod.objects.create(code="uzbekistan", name_ru="По Узбекистану", position=1)
    tashkent = DeliveryZone.objects.create(method=regions, name_ru="Ташкент", price=40_000)
    DeliveryMethod.objects.create(code="pickup", kind="pickup", name_ru="Самовывоз", position=2)
    return {
        "jacket": Variant.objects.get(product=jacket, size__value="M"),
        "tee": Variant.objects.get(product=tee, size__value="M"),
        "bukhara": bukhara,
        "tashkent": tashkent,
    }


@pytest.fixture
def buyer(db):
    return User.objects.create_user(phone=PHONE, password="Rise-strong-2026", phone_verified_at=timezone.now())


def client_for(user) -> APIClient:
    client = APIClient()
    client.force_authenticate(user)
    return client


def fill_cart(user, *lines):
    cart, _ = Cart.objects.get_or_create(user=user)
    for variant, quantity in lines:
        CartItem.objects.create(cart=cart, variant=variant, quantity=quantity, seen_price=variant.effective_price)


def order_body(**extra):
    return {"delivery_method": "bukhara", "payment_method": "cash", **ADDRESS, **extra}


def stock(variant) -> int:
    return Variant.objects.get(pk=variant.pk).stock


# ── Расчёт ─────────────────────────────────────────────────────────────────


def test_quote_counts_promo_and_free_delivery(shop, buyer):
    fill_cart(buyer, (shop["tee"], 2))
    PromoCode.objects.create(code="rise10", value=10, min_subtotal=300_000)
    client = client_for(buyer)

    quote = client.post("/api/v1/checkout/quote", {"delivery_method": "bukhara", "promo_code": "Rise10"}).json()
    assert (quote["subtotal"], quote["discount"], quote["delivery_price"], quote["total"]) == (
        400_000,
        40_000,
        25_000,
        385_000,
    )
    assert quote["promo"] == {"code": "RISE10", "applied": True, "error": None, "message": ""}

    fill_cart(buyer, (shop["jacket"], 1))
    quote = client.post("/api/v1/checkout/quote", {"delivery_method": "bukhara"}).json()
    assert quote["subtotal"] == 1_300_000 and quote["delivery_price"] == 0
    bukhara = next(m for m in quote["delivery_methods"] if m["code"] == "bukhara")
    assert bukhara["price"] == 0 and bukhara["free_from"] == 1_000_000


def test_quote_uses_zone_price(shop, buyer):
    fill_cart(buyer, (shop["tee"], 1))
    body = {"delivery_method": "uzbekistan", "delivery_zone": shop["tashkent"].pk}
    quote = client_for(buyer).post("/api/v1/checkout/quote", body, format="json").json()
    assert quote["delivery_price"] == 40_000 and quote["total"] == 240_000


def test_promo_rules(shop, buyer):
    fill_cart(buyer, (shop["tee"], 1))
    PromoCode.objects.create(code="BIG", value=50_000, kind="amount", min_subtotal=500_000)
    PromoCode.objects.create(code="OLD", value=10, valid_to=timezone.now() - timezone.timedelta(days=1))
    client = client_for(buyer)
    assert client.post("/api/v1/checkout/quote", {"promo_code": "big"}).json()["promo"]["error"] == "min_subtotal"
    assert client.post("/api/v1/checkout/quote", {"promo_code": "old"}).json()["promo"]["error"] == "expired"
    assert client.post("/api/v1/checkout/quote", {"promo_code": "nope"}).json()["promo"]["error"] == "not_found"


def test_promo_once_per_customer(shop, buyer):
    PromoCode.objects.create(code="ONCE", value=10)
    client = client_for(buyer)
    fill_cart(buyer, (shop["tee"], 1))
    assert client.post("/api/v1/orders", order_body(promo_code="ONCE")).status_code == 201
    fill_cart(buyer, (shop["tee"], 1))
    response = client.post("/api/v1/orders", order_body(promo_code="ONCE"))
    assert response.status_code == 400 and "promo_code" in response.json()["error"]["fields"]


# ── Оформление ─────────────────────────────────────────────────────────────


def test_cash_order_reserves_stock_and_clears_cart(shop, buyer, django_capture_on_commit_callbacks):
    fill_cart(buyer, (shop["jacket"], 2), (shop["tee"], 1))
    with django_capture_on_commit_callbacks(execute=True):
        response = client_for(buyer).post("/api/v1/orders", order_body(expected_total=2_000_000))
    assert response.status_code == 201
    body = response.json()
    order = body["order"]
    assert order["number"].startswith("R") and order["status"] == "created" and body["payment_url"] is None
    assert (order["subtotal"], order["delivery_price"], order["total"]) == (2_000_000, 0, 2_000_000)
    assert (stock(shop["jacket"]), stock(shop["tee"])) == (1, 9)
    assert not CartItem.objects.filter(cart__user=buyer).exists()
    assert [log["status"] for log in order["history"]] == ["created"]
    assert ConsoleSms.outbox[-1].phone == PHONE and order["number"] in ConsoleSms.outbox[-1].text


def test_same_idempotency_key_creates_one_order(shop, buyer):
    fill_cart(buyer, (shop["tee"], 2))
    client = client_for(buyer)
    key = str(uuid.uuid4())
    first = client.post("/api/v1/orders", order_body(), HTTP_IDEMPOTENCY_KEY=key)
    fill_cart(buyer, (shop["tee"], 1))
    second = client.post("/api/v1/orders", order_body(), HTTP_IDEMPOTENCY_KEY=key)
    assert (first.status_code, second.status_code) == (201, 200)
    assert first.json()["order"]["number"] == second.json()["order"]["number"]
    assert Order.objects.count() == 1 and stock(shop["tee"]) == 8


def test_order_needs_verified_phone(shop):
    user = User.objects.create_user(email="g@example.com")
    fill_cart(user, (shop["tee"], 1))
    response = client_for(user).post("/api/v1/orders", order_body())
    assert response.status_code == 403 and response.json()["error"]["code"] == "phone_required"


def test_changed_total_is_rejected(shop, buyer):
    fill_cart(buyer, (shop["tee"], 1))
    response = client_for(buyer).post("/api/v1/orders", order_body(expected_total=199_000))
    assert response.status_code == 409 and response.json()["error"]["code"] == "total_changed"
    assert Order.objects.count() == 0 and stock(shop["tee"]) == 10


def test_stock_sold_out_meanwhile(shop, buyer):
    fill_cart(buyer, (shop["jacket"], 3))
    Variant.objects.filter(pk=shop["jacket"].pk).update(stock=2)
    response = client_for(buyer).post("/api/v1/orders", order_body())
    assert response.status_code == 409 and response.json()["error"]["code"] == "out_of_stock"
    assert stock(shop["jacket"]) == 2


def test_courier_needs_address_and_regions_need_zone(shop, buyer):
    fill_cart(buyer, (shop["tee"], 1))
    client = client_for(buyer)
    response = client.post(
        "/api/v1/orders", {"delivery_method": "bukhara", "payment_method": "cash", "contact_name": "A"}
    )
    assert set(response.json()["error"]["fields"]) == {"city", "street", "house"}
    response = client.post("/api/v1/orders", order_body(delivery_method="uzbekistan"))
    assert "delivery_zone" in response.json()["error"]["fields"]
    pickup = client.post("/api/v1/orders", {"delivery_method": "pickup", "payment_method": "cash", "contact_name": "A"})
    assert pickup.status_code == 201 and pickup.json()["order"]["delivery"]["address"] == ""


# ── Оплата ─────────────────────────────────────────────────────────────────


def create_online(shop, buyer, quantity=1):
    fill_cart(buyer, (shop["tee"], quantity))
    response = client_for(buyer).post("/api/v1/orders", order_body(payment_method="online"))
    assert response.status_code == 201
    return response.json()


def test_online_order_is_paid_only_after_provider_check(shop, buyer, django_capture_on_commit_callbacks):
    body = create_online(shop, buyer)
    number = body["order"]["number"]
    assert body["order"]["status"] == "awaiting_payment" and "/payments/fake/" in body["payment_url"]

    # Возврат на сайт без оплаты ничего не меняет.
    assert client_for(buyer).get(f"/api/v1/orders/{number}").json()["status"] == "awaiting_payment"

    path = body["payment_url"].split("://", 1)[1].split("/", 1)[1]
    with django_capture_on_commit_callbacks(execute=True):
        response = APIClient().post(f"/{path}", {"action": "pay"})
    assert response.status_code == 302 and f"/orders/{number}" in response["Location"]
    order = Order.objects.get(number=number)
    assert order.status == "paid" and order.paid_amount == order.total
    assert "оплачен" in ConsoleSms.outbox[-1].text

    # Повторная отправка формы не оплачивает второй раз.
    APIClient().post(f"/{path}", {"action": "pay"})
    assert order.history.filter(to_status="paid").count() == 1


def test_pay_link_is_reused(shop, buyer):
    body = create_online(shop, buyer)
    again = client_for(buyer).post(f"/api/v1/orders/{body['order']['number']}/pay").json()
    assert again["payment_url"] == body["payment_url"] and Payment.objects.count() == 1


def test_unpaid_order_expires_and_returns_stock(shop, buyer):
    body = create_online(shop, buyer, quantity=2)
    assert stock(shop["tee"]) == 8
    Order.objects.update(created_at=timezone.now() - timezone.timedelta(minutes=31))
    assert expire_unpaid_orders() == 1
    order = Order.objects.get(number=body["order"]["number"])
    assert order.status == "cancelled" and stock(shop["tee"]) == 10


def test_expiry_checks_provider_first(shop, buyer):
    create_online(shop, buyer)
    Payment.objects.update(raw={"result": "paid"})
    Order.objects.update(created_at=timezone.now() - timezone.timedelta(minutes=31))
    assert expire_unpaid_orders() == 0
    assert Order.objects.get().status == "paid"


def test_late_payment_after_cancel_is_refunded(shop, buyer):
    create_online(shop, buyer)
    order = Order.objects.get()
    services.change_status(order, "cancelled", comment="test")
    payment = Payment.objects.get()
    payment.raw = {"result": "paid"}
    payment.save()
    from apps.payments.services import sync_payment

    sync_payment(payment)
    order.refresh_from_db()
    assert order.status == "cancelled"
    assert order.history.filter(comment__contains="после отмены").exists()


def test_cancel_paid_order_refunds_and_restocks(shop, buyer):
    create_online(shop, buyer, quantity=2)
    Payment.objects.update(raw={"result": "paid"})
    order = Order.objects.get()
    client_for(buyer).get(f"/api/v1/orders/{order.number}")
    response = client_for(buyer).post(f"/api/v1/orders/{order.number}/cancel")
    assert response.json()["status"] == "cancelled"
    order.refresh_from_db()
    assert order.refunded_amount == order.paid_amount == order.total
    assert stock(shop["tee"]) == 10 and order.refunds.count() == 1


def test_customer_cannot_cancel_shipped(shop, buyer):
    fill_cart(buyer, (shop["tee"], 1))
    number = client_for(buyer).post("/api/v1/orders", order_body()).json()["order"]["number"]
    order = Order.objects.get(number=number)
    services.change_status(order, "assembling")
    services.change_status(order, "shipped")
    response = client_for(buyer).post(f"/api/v1/orders/{number}/cancel")
    assert response.status_code == 409


def test_status_paid_cannot_be_set_by_hand(shop, buyer):
    create_online(shop, buyer)
    with pytest.raises(services.StatusNotAllowed):
        services.change_status(Order.objects.get(), "paid")


def test_partial_refund_shares_discount_and_full_refund_closes_order(shop, buyer):
    PromoCode.objects.create(code="TEN", value=10)
    fill_cart(buyer, (shop["tee"], 2), (shop["jacket"], 1))
    client_for(buyer).post("/api/v1/orders", order_body(payment_method="online", promo_code="TEN"))
    Payment.objects.update(raw={"result": "paid"})
    order = Order.objects.get()
    from apps.payments.services import sync_order_payments

    sync_order_payments(order)
    order.refresh_from_db()
    assert order.status == "paid" and order.total == 1_170_000  # 1 300 000 − 10 %, доставка бесплатная

    tee_item = order.items.get(sku=shop["tee"].sku)
    refund = services.refund_items(order, {tee_item.pk: 1})
    assert refund.amount == 180_000  # 200 000 − 10 %
    assert stock(shop["tee"]) == 9
    order.refresh_from_db()
    assert order.status == "paid"

    jacket_item = order.items.get(sku=shop["jacket"].sku)
    services.refund_items(order, {tee_item.pk: 1, jacket_item.pk: 1})
    order.refresh_from_db()
    assert order.status == "cancelled" and order.refunded_amount == order.paid_amount


def test_my_orders_list_and_repeat(shop, buyer):
    fill_cart(buyer, (shop["tee"], 2))
    client = client_for(buyer)
    number = client.post("/api/v1/orders", order_body()).json()["order"]["number"]
    listing = client.get("/api/v1/orders").json()
    assert listing["count"] == 1 and listing["results"][0]["items_count"] == 2
    other = User.objects.create_user(phone="+998907654321", phone_verified_at=timezone.now())
    assert client_for(other).get(f"/api/v1/orders/{number}").status_code == 404
    assert client.post(f"/api/v1/orders/{number}/repeat").json() == {"added": 1, "skipped": 0}
    assert CartItem.objects.get(cart__user=buyer).quantity == 2


# ── Atmos ──────────────────────────────────────────────────────────────────


@pytest.fixture
def atmos(settings):
    settings.PAYMENT_PROVIDER = "atmos"
    settings.ATMOS_API_KEY = "secret-key"
    settings.ATMOS_STORE_ID = "1111"
    settings.ATMOS_CALLBACK_NETWORKS = ["92.63.207.0/24"]
    return settings


def callback_body(transaction_id="555", amount=20_000_000):
    body = {"store_id": "1111", "transaction_id": transaction_id, "invoice": "R000001", "amount": amount}
    raw = "".join(str(body[k]) for k in ("store_id", "transaction_id", "invoice", "amount")) + "secret-key"
    return {**body, "sign": hashlib.md5(raw.encode()).hexdigest(), "transaction_time": "2026-11-28 12:00:00"}  # noqa: S324


def atmos_order(shop, buyer, monkeypatch):
    monkeypatch.setattr(
        AtmosProvider,
        "_post",
        lambda self, path, body: {"result": {"code": "OK"}, "transaction_id": 555, "store_transaction": {}},
    )
    return create_online(shop, buyer)


def test_atmos_creates_hosted_payment(shop, buyer, atmos, monkeypatch):
    calls = []

    def fake_post(self, path, body):
        calls.append((path, body))
        return {"result": {"code": "OK"}, "transaction_id": 555}

    monkeypatch.setattr(AtmosProvider, "_post", fake_post)
    body = create_online(shop, buyer)
    assert calls[0][0] == "/merchant/pay/create" and calls[0][1]["amount"] == body["order"]["total"] * 100
    assert body["payment_url"].startswith("https://checkout.pays.uz/invoice/get?storeId=1111&transactionId=555")


def test_atmos_callback_checks_ip_sign_and_status(shop, buyer, atmos, monkeypatch):
    atmos_order(shop, buyer, monkeypatch)
    url = "/api/v1/payments/atmos/callback"
    good_ip = {"REMOTE_ADDR": "92.63.207.10"}
    assert APIClient().post(url, callback_body(), format="json", REMOTE_ADDR="10.0.0.1").status_code == 403
    bad = {**callback_body(), "sign": "0" * 32}
    assert APIClient().post(url, bad, format="json", **good_ip).status_code == 400

    # Подпись верна, но Atmos говорит «ещё не оплачен» — заказ не меняется.
    monkeypatch.setattr(AtmosProvider, "check", lambda self, p: Checked(Payment.Status.PENDING, {}))
    assert APIClient().post(url, callback_body(), format="json", **good_ip).json()["status"] == 1
    assert Order.objects.get().status == "awaiting_payment"

    monkeypatch.setattr(
        AtmosProvider, "check", lambda self, p: Checked(Payment.Status.SUCCEEDED, {"ok": 1}, refund_id="777")
    )
    for _ in range(2):  # повторное уведомление ничего не ломает
        assert APIClient().post(url, callback_body(), format="json", **good_ip).json() == {
            "status": 1,
            "message": "Успешно",
        }
    order = Order.objects.get()
    assert order.status == "paid" and order.history.filter(to_status="paid").count() == 1
    assert Payment.objects.get().refund_id == "777"


def test_atmos_status_parsing(atmos, monkeypatch, shop, buyer):
    atmos_order(shop, buyer, monkeypatch)
    payment = Payment.objects.get()
    responses = {
        4: Payment.Status.SUCCEEDED,
        5: Payment.Status.FAILED,
        1: Payment.Status.PENDING,
    }
    for code, expected in responses.items():
        tx = {"status_code": code, "amount": payment.amount * 100, "success_trans_id": 9}
        monkeypatch.setattr(AtmosProvider, "_post", lambda self, path, body, tx=tx: {"store_transaction": tx})
        assert AtmosProvider().check(payment).status == expected
    wrong_amount = {"status_code": 4, "amount": 1}
    monkeypatch.setattr(AtmosProvider, "_post", lambda self, path, body: {"store_transaction": wrong_amount})
    assert AtmosProvider().check(payment).status == Payment.Status.FAILED


# ── Админка ────────────────────────────────────────────────────────────────


def test_admin_status_refund_and_picking(shop, buyer, admin_client):
    fill_cart(buyer, (shop["tee"], 2))
    client_for(buyer).post("/api/v1/orders", order_body())
    order = Order.objects.get()
    base = f"/admin/orders/order/{order.pk}"
    assert admin_client.get(f"{base}/change/").status_code == 200
    admin_client.post(f"{base}/status/", {"status": "assembling", "comment": "собираем"})
    order.refresh_from_db()
    assert order.status == "assembling" and order.history.last().actor.is_staff
    admin_client.post(f"{base}/status/", {"status": "delivered"})  # нельзя: сначала «Отправлен»
    order.refresh_from_db()
    assert order.status == "assembling"
    picking = admin_client.get(f"{base}/picking/")
    assert shop["tee"].sku in picking.content.decode()
    item = order.items.get()
    admin_client.post(f"{base}/refund/", {f"qty_{item.pk}": "1", "reason": "не подошёл"})
    assert stock(shop["tee"]) == 9 and order.refunds.count() == 1


def test_account_deletion_waits_for_active_orders_and_erases_contacts(shop, buyer):
    fill_cart(buyer, (shop["tee"], 1))
    client = client_for(buyer)
    number = client.post("/api/v1/orders", order_body()).json()["order"]["number"]
    response = client.delete("/api/v1/me")
    assert response.status_code == 409 and response.json()["error"]["code"] == "active_orders"
    services.change_status(Order.objects.get(number=number), "cancelled")
    assert client.delete("/api/v1/me").status_code == 204
    order = Order.objects.get(number=number)
    assert (order.phone, order.contact_name, order.street, order.total) == ("", "", "", 200_000 + 25_000)


@pytest.mark.django_db(transaction=True)
def test_two_buyers_race_for_last_item():
    import threading

    from django.db import connection

    from apps.orders.exceptions import OutOfStock

    cat = f.category("last", size_scale=f.scale())
    variant = Variant.objects.filter(product=f.product("last-one", cat, 100_000, stock=1), size__value="M").get()
    Variant.objects.filter(product=variant.product).exclude(pk=variant.pk).update(stock=0)
    DeliveryMethod.objects.create(code="pickup", kind="pickup", name_ru="Самовывоз")
    buyers = [User.objects.create_user(phone=f"+99890111000{i}", phone_verified_at=timezone.now()) for i in range(2)]
    for user in buyers:
        fill_cart(user, (variant, 1))

    barrier = threading.Barrier(2)
    results: list[str] = []

    def buy(user):
        barrier.wait()
        data = {"delivery_method": "pickup", "payment_method": "cash", "contact_name": "A"}
        try:
            services.place_order(user, data, None)
            results.append("ok")
        except OutOfStock:
            results.append("out_of_stock")
        finally:
            connection.close()

    threads = [threading.Thread(target=buy, args=(user,)) for user in buyers]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(results) == ["ok", "out_of_stock"]
    assert stock(variant) == 0 and Order.objects.count() == 1
