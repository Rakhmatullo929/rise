import pytest
from rest_framework.test import APIClient

from apps.analytics.models import Event
from apps.orders.models import Order
from apps.orders.tests.test_orders import buyer, client_for, fill_cart, order_body, shop  # noqa: F401
from apps.payments.models import Payment
from apps.payments.services import sync_order_payments


def test_client_events_are_accepted_but_purchase_is_not(db):
    client = APIClient()
    ok = client.post("/api/v1/analytics/events", {"name": "product_view", "product_slug": "tee", "session_id": "s1"})
    assert ok.status_code == 202 and Event.objects.get().product_slug == "tee"
    fake = client.post("/api/v1/analytics/events", {"name": "purchase", "value": 1})
    assert fake.status_code == 400


def test_purchase_event_has_sum_and_items(shop, buyer, django_capture_on_commit_callbacks):  # noqa: F811
    fill_cart(buyer, (shop["tee"], 2))
    with django_capture_on_commit_callbacks(execute=True):
        client_for(buyer).post("/api/v1/orders", order_body())
    event = Event.objects.get(name="purchase")
    assert event.value == Order.objects.get().total
    assert event.items == [{"sku": shop["tee"].sku, "product": "tee", "name": "tee", "price": 200_000, "quantity": 2}]


def test_online_purchase_counted_when_paid(shop, buyer, django_capture_on_commit_callbacks):  # noqa: F811
    fill_cart(buyer, (shop["tee"], 1))
    with django_capture_on_commit_callbacks(execute=True):
        client_for(buyer).post("/api/v1/orders", order_body(payment_method="online"))
    assert not Event.objects.filter(name="purchase").exists()
    Payment.objects.update(raw={"result": "paid"})
    with django_capture_on_commit_callbacks(execute=True):
        sync_order_payments(Order.objects.get())
    assert Event.objects.filter(name="purchase").count() == 1


@pytest.mark.django_db
def test_funnel_report(admin_client):
    Event.objects.create(name="product_view")
    Event.objects.create(name="add_to_cart")
    page = admin_client.get("/admin/analytics/event/report/?days=30")
    assert page.status_code == 200 and "Воронка" in page.content.decode()


def test_sitemap_lists_published_items(shop):  # noqa: F811
    data = APIClient().get("/api/v1/catalog/sitemap").json()
    assert {p["slug"] for p in data["products"]} == {"jacket", "tee"}
    assert "jackets" in {c["slug"] for c in data["categories"]}


def test_purchase_after_tryon(shop, buyer, django_capture_on_commit_callbacks):  # noqa: F811
    from django.core.files.uploadedfile import SimpleUploadedFile
    from django.utils import timezone

    from apps.tryon.models import TryOnJob, TryOnPhoto

    photo = TryOnPhoto.objects.create(
        user=buyer, sha256="x", consent_at=timezone.now(), image=SimpleUploadedFile("p.jpg", b"x")
    )
    TryOnJob.objects.create(user=buyer, photo=photo, variant=shop["tee"], cache_key="k", status="done")
    fill_cart(buyer, (shop["tee"], 1), (shop["jacket"], 1))
    with django_capture_on_commit_callbacks(execute=True):
        client_for(buyer).post("/api/v1/orders", order_body())
    event = Event.objects.get(name="purchase_after_tryon")
    assert event.value == 200_000 and [item["product"] for item in event.items] == ["tee"]
