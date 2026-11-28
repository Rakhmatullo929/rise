import pytest
from rest_framework.test import APIClient

from apps.catalog.models import Product, Variant
from apps.catalog.tests import factories as f


@pytest.fixture
def catalog(db):
    tops = f.scale()
    clothing = f.category("clothing", size_scale=tops, name_ru="Одежда", name_en="Clothing")
    jackets = f.category("jackets", parent=clothing, name_ru="Куртки")
    tees = f.category("tees", parent=clothing, name_ru="Футболки")
    bags = f.category("bags", name_ru="Сумки")
    jacket = f.product(
        "denim-jacket",
        jackets,
        890_000,
        colors=("black", "denim"),
        name_ru="Куртка джинсовая",
        name_uz="Jinsi kurtka",
        tryon_enabled=True,
        tryon_category="tops",
        popularity=10,
    )
    tee = f.product("basic-tee", tees, 190_000, colors=("ivory",), name_ru="Футболка базовая", popularity=50)
    bag = f.product("bag", bags, 390_000, name_ru="Сумка через плечо")
    Variant.objects.filter(product=tee, size__value="M").update(stock=0)
    hidden = f.product("hidden", tees, 100_000, name_ru="Черновик")
    Product.objects.filter(pk=hidden.pk).update(is_published=False)
    return {"jacket": jacket, "tee": tee, "bag": bag}


def get(path, lang="ru", **params):
    return APIClient().get(f"/api/v1/{path}", params, HTTP_ACCEPT_LANGUAGE=lang)


def slugs(response):
    assert response.status_code == 200, response.content
    return [item["slug"] for item in response.json()["results"]]


def test_list_shows_only_published(catalog):
    assert set(slugs(get("catalog/products"))) == {"denim-jacket", "basic-tee", "bag"}


def test_category_filter_includes_subcategories(catalog):
    assert set(slugs(get("catalog/products", category="clothing"))) == {"denim-jacket", "basic-tee"}
    assert slugs(get("catalog/products", category="jackets")) == ["denim-jacket"]


def test_size_filter_counts_only_sizes_in_stock(catalog):
    assert set(slugs(get("catalog/products", size="L"))) == {"denim-jacket", "basic-tee"}
    assert slugs(get("catalog/products", size="M")) == ["denim-jacket"]


def test_color_price_and_tryon_filters_combine(catalog):
    assert slugs(get("catalog/products", color="denim,ivory", price_max=500_000)) == ["basic-tee"]
    assert slugs(get("catalog/products", tryon="true")) == ["denim-jacket"]


def test_sorting(catalog):
    assert slugs(get("catalog/products", sort="price_asc")) == ["basic-tee", "bag", "denim-jacket"]
    assert slugs(get("catalog/products", sort="popular"))[0] == "basic-tee"


def test_invalid_filter_returns_validation_error(catalog):
    response = get("catalog/products", sort="cheapest")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"


def test_search_tolerates_typos_and_finds_sku(catalog):
    assert slugs(get("catalog/products", q="кртка")) == ["denim-jacket"]
    assert slugs(get("catalog/products", q="BASIC-TEE-IVORY-S")) == ["basic-tee"]
    assert slugs(get("catalog/products", q="ботинки")) == []


def test_card_fields(catalog):
    card = next(i for i in get("catalog/products").json()["results"] if i["slug"] == "denim-jacket")
    assert card["price"] == 890_000
    assert card["in_stock"] is True
    assert card["is_new"] is True
    assert [c["slug"] for c in card["colors"]] == ["black", "denim"]
    assert card["image"].startswith("http://localhost:8000/media/products/")


def test_detail_uses_request_language_with_russian_fallback(catalog):
    assert get("catalog/products/denim-jacket", lang="uz").json()["name"] == "Jinsi kurtka"
    assert get("catalog/products/basic-tee", lang="uz").json()["name"] == "Футболка базовая"


def test_detail_variants_sizes_and_stock_levels(catalog):
    data = get("catalog/products/basic-tee").json()
    assert data["sizes"] == ["S", "M", "L", "XL", "XXL"]
    levels = {v["size"]: v["stock_level"] for v in data["variants"]}
    assert levels["M"] == "out" and levels["L"] == "in_stock"
    assert [c["name"] for c in data["category"]] == ["Одежда", "Футболки"]
    assert data["colors"][0]["images"]


def test_detail_hides_unpublished_and_lists_related(catalog):
    assert get("catalog/products/hidden").status_code == 404
    related = get("catalog/products/denim-jacket").json()["related"]
    assert related == []
    assert [r["slug"] for r in get("catalog/products/basic-tee").json()["related"]] == []


def test_facets_for_category(catalog):
    data = get("catalog/filters", category="clothing").json()
    assert data["count"] == 2
    assert data["sizes"] == ["S", "M", "L", "XL", "XXL"]
    assert {c["slug"] for c in data["colors"]} == {"black", "denim", "ivory"}
    assert data["price"] == {"min": 190_000, "max": 890_000}


def test_suggest(catalog):
    assert get("catalog/suggest", q="к").json() == {"products": [], "categories": []}
    data = get("catalog/suggest", q="курт").json()
    assert [p["slug"] for p in data["products"]] == ["denim-jacket"]
    assert [c["slug"] for c in data["categories"]] == ["jackets"]


def test_categories_tree(catalog):
    tree = get("catalog/categories").json()
    clothing = next(c for c in tree if c["slug"] == "clothing")
    assert [child["slug"] for child in clothing["children"]] == ["jackets", "tees"]
