import pytest
from rest_framework.test import APIClient

from apps.catalog.models import Variant
from apps.catalog.tests import factories as f
from apps.users.tests.test_auth import register


@pytest.fixture
def stock(db):
    cat = f.category("jackets", size_scale=f.scale())
    jacket = f.product("jacket", cat, 890_000, stock=3)
    tee = f.product("tee", cat, 190_000, stock=10)
    return {
        "jacket_m": Variant.objects.get(product=jacket, size__value="M"),
        "jacket_l": Variant.objects.get(product=jacket, size__value="L"),
        "tee_m": Variant.objects.get(product=tee, size__value="M"),
    }


def guest_client(token: str | None = None) -> APIClient:
    client = APIClient()
    if token:
        client.credentials(HTTP_X_GUEST_TOKEN=token)
    return client


def test_guest_cart_gets_token_and_persists(stock):
    client = APIClient()
    response = client.post("/api/v1/cart/items", {"variant_id": stock["tee_m"].pk, "quantity": 2})
    assert response.status_code == 201
    token = response["X-Guest-Token"]
    cart = guest_client(token).get("/api/v1/cart").json()
    assert cart["count"] == 2 and cart["subtotal"] == 380_000


def test_quantity_cannot_exceed_stock(stock):
    client = APIClient()
    response = client.post("/api/v1/cart/items", {"variant_id": stock["jacket_m"].pk, "quantity": 4})
    assert response.status_code == 400
    assert "3" in response.json()["error"]["fields"]["quantity"][0]


def test_cart_reports_price_and_stock_changes_once(stock):
    client = APIClient()
    token = client.post("/api/v1/cart/items", {"variant_id": stock["jacket_m"].pk, "quantity": 3})["X-Guest-Token"]
    product = stock["jacket_m"].product
    product.price = 950_000
    product.save()
    Variant.objects.filter(pk=stock["jacket_m"].pk).update(stock=1)
    item = guest_client(token).get("/api/v1/cart").json()["items"][0]
    assert set(item["notices"]) == {"price_up", "quantity_reduced"}
    assert (item["quantity"], item["price"], item["previous_price"]) == (1, 950_000, 890_000)
    assert guest_client(token).get("/api/v1/cart").json()["items"][0]["notices"] == []


def test_unavailable_items_are_not_counted(stock):
    client = APIClient()
    token = client.post("/api/v1/cart/items", {"variant_id": stock["tee_m"].pk})["X-Guest-Token"]
    Variant.objects.filter(pk=stock["tee_m"].pk).update(stock=0)
    cart = guest_client(token).get("/api/v1/cart").json()
    assert cart["items"][0]["notices"] == ["unavailable"] and cart["count"] == 0


def test_guest_cart_and_wishlist_merge_on_login(stock):
    owner = APIClient()
    tokens = register(owner).json()
    member = APIClient()
    member.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    member.post("/api/v1/cart/items", {"variant_id": stock["jacket_m"].pk, "quantity": 2})
    member.post("/api/v1/wishlist", {"product": "tee"})

    guest = APIClient()
    token = guest.post("/api/v1/cart/items", {"variant_id": stock["jacket_m"].pk, "quantity": 2})["X-Guest-Token"]
    guest = guest_client(token)
    guest.post("/api/v1/cart/items", {"variant_id": stock["tee_m"].pk, "quantity": 1})
    guest.post("/api/v1/wishlist", {"product": "jacket"})
    guest.post("/api/v1/wishlist", {"product": "tee"})

    login = guest.post("/api/v1/auth/login", {"phone": "+998901234567", "password": "Rise-strong-2026"})
    member.credentials(HTTP_AUTHORIZATION=f"Bearer {login.json()['access']}")
    cart = member.get("/api/v1/cart").json()
    quantities = {item["sku"]: item["quantity"] for item in cart["items"]}
    assert quantities == {stock["jacket_m"].sku: 3, stock["tee_m"].sku: 1}
    assert {p["slug"] for p in member.get("/api/v1/wishlist").json()} == {"jacket", "tee"}
    assert guest_client(token).get("/api/v1/cart").json()["items"] == []


def test_change_and_remove_items(stock):
    client = APIClient()
    response = client.post("/api/v1/cart/items", {"variant_id": stock["tee_m"].pk})
    client = guest_client(response["X-Guest-Token"])
    item_id = response.json()["items"][0]["id"]
    assert client.patch(f"/api/v1/cart/items/{item_id}", {"quantity": 5}).json()["count"] == 5
    assert client.delete(f"/api/v1/cart/items/{item_id}").json()["items"] == []
    assert APIClient().delete(f"/api/v1/cart/items/{item_id}").status_code == 404
