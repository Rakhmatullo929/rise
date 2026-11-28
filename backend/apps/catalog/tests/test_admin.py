import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.catalog.models import Product
from apps.catalog.tests import factories as f


@pytest.mark.django_db
def test_manager_builds_product_with_three_colors_and_five_sizes(admin_client):
    """Критерий этапа 1: товар с 3 цветами и 5 размерами создаётся в админке без разработчика."""
    jackets = f.category("jackets", size_scale=f.scale())
    colors = [f.color(slug) for slug in ("black", "navy", "olive")]

    def inline_management(prefix, total=0):
        return {
            f"{prefix}-TOTAL_FORMS": str(total),
            f"{prefix}-INITIAL_FORMS": "0",
            f"{prefix}-MIN_NUM_FORMS": "0",
            f"{prefix}-MAX_NUM_FORMS": "1000",
        }

    base = {
        "category": jackets.pk,
        "name_ru": "Куртка",
        "slug": "jacket",
        "price": "890000",
        "season": "all",
        "popularity": "0",
        "vat_percent": "12",
        "is_published": "on",
        **inline_management("images"),
        **inline_management("variants"),
    }
    data = {**base, **inline_management("colors", total=3)}
    for index, color in enumerate(colors):
        data[f"colors-{index}-color"] = color.pk
        data[f"colors-{index}-position"] = index
    response = admin_client.post("/admin/catalog/product/add/", data)
    assert response.status_code == 302, response.context["adminform"].form.errors
    product = Product.objects.get(slug="jacket")

    change = admin_client.get(f"/admin/catalog/product/{product.pk}/change/")
    assert "Создать варианты" in change.content.decode()

    edit = {**base, "_generate_variants": "1", **inline_management("colors")}
    edit["colors-INITIAL_FORMS"] = "3"
    edit["colors-TOTAL_FORMS"] = "3"
    for index, product_color in enumerate(product.colors.all()):
        edit[f"colors-{index}-id"] = product_color.pk
        edit[f"colors-{index}-product"] = product.pk
        edit[f"colors-{index}-color"] = product_color.color_id
        edit[f"colors-{index}-position"] = index
    response = admin_client.post(f"/admin/catalog/product/{product.pk}/change/", edit)
    assert response.status_code == 302
    assert product.variants.count() == 15


@pytest.mark.django_db
def test_import_page_reports_row_errors(admin_client):
    f.category("jackets", size_scale=f.scale())
    upload = SimpleUploadedFile("goods.csv", b"product,color,sku\nx,red,X-1\n", content_type="text/csv")
    response = admin_client.post("/admin/catalog/product/import/", {"file": upload})
    assert response.status_code == 200
    assert "Ничего не загружено" in response.content.decode()


@pytest.mark.django_db
def test_admin_lists_render(admin_client):
    cat = f.category("jackets", size_scale=f.scale())
    f.product("p", cat, colors=("black", "navy"))
    for url in (
        "/admin/catalog/product/",
        "/admin/catalog/category/",
        "/admin/catalog/color/",
        "/admin/catalog/sizescale/",
        "/admin/content/banner/",
        "/admin/catalog/product/import/",
    ):
        assert admin_client.get(url).status_code == 200, url
