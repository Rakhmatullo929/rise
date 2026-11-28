from unittest import mock

import pytest
from rest_framework.test import APIClient

from apps.catalog.tests import factories as f
from apps.content.models import Banner, Collection, CollectionItem, Page


@pytest.fixture
def home(db):
    cat = f.category("jackets", size_scale=f.scale())
    jacket = f.product("jacket", cat, name_ru="Куртка")
    tee = f.product("tee", cat, name_ru="Футболка")
    Banner.objects.create(title_ru="Гардероб", title_en="Wardrobe", product=jacket, link="/catalog/jackets")
    look = Collection.objects.create(slug="look", name_ru="Образ 01")
    CollectionItem.objects.create(collection=look, product=tee, position=0)
    Collection.objects.create(slug="empty", name_ru="Пустая")
    Page.objects.create(slug="delivery", title_ru="Доставка", body_ru="Курьер по Бухаре")
    Page.objects.create(slug="draft", title_ru="Черновик", body_ru="-", is_published=False)


def test_home_returns_everything_for_main_page(home):
    data = APIClient().get("/api/v1/content/home", HTTP_ACCEPT_LANGUAGE="en").json()
    assert data["banners"][0]["title"] == "Wardrobe"
    assert data["banners"][0]["product"]["slug"] == "jacket"
    assert [c["slug"] for c in data["collections"]] == ["look"]
    assert data["collections"][0]["products"][0]["slug"] == "tee"
    assert {p["slug"] for p in data["new_arrivals"]} == {"jacket", "tee"}
    assert data["categories"][0]["slug"] == "jackets"


def test_pages(home):
    assert APIClient().get("/api/v1/content/pages/delivery").json()["body"] == "Курьер по Бухаре"
    assert APIClient().get("/api/v1/content/pages/draft").status_code == 404


@pytest.mark.django_db
def test_changes_ask_site_to_refresh_cache(django_capture_on_commit_callbacks, settings):
    settings.WEB_REVALIDATE_URL = "http://web:3000/revalidate"
    settings.WEB_REVALIDATE_SECRET = "secret"
    cat = f.category("jackets", size_scale=f.scale())
    with mock.patch("httpx.post") as post, django_capture_on_commit_callbacks(execute=True):
        product = f.product("jacket", cat)
        product.variants.update(stock=1)
        product.save()
    sent = [call.kwargs["json"]["tags"] for call in post.call_args_list]
    assert ["catalog", "home", "product:jacket"] in sent
    assert all(call.kwargs["headers"]["Authorization"] == "Bearer secret" for call in post.call_args_list)
