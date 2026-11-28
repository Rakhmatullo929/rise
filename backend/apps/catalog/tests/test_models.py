import pytest
from django.core.exceptions import ValidationError

from apps.catalog.services import generate_variants
from apps.catalog.tests import factories as f


@pytest.mark.django_db
def test_category_depth_is_limited_to_two_levels():
    top = f.category("top")
    middle = f.category("middle", parent=top)
    child = type(middle)(slug="deep", parent=middle, name_ru="Глубоко")
    with pytest.raises(ValidationError):
        child.full_clean()


@pytest.mark.django_db
def test_old_price_must_exceed_price():
    cat = f.category("c", size_scale=f.scale())
    product = f.product("p", cat, 100_000)
    product.old_price = 90_000
    with pytest.raises(ValidationError):
        product.full_clean()


@pytest.mark.django_db
def test_publishing_sets_date():
    cat = f.category("c")
    product = f.product("p", cat)
    assert product.published_at is not None


@pytest.mark.django_db
def test_generate_variants_fills_missing_cells_once():
    cat = f.category("c", size_scale=f.scale())
    product = f.product("p", cat, colors=("black",))
    product.variants.filter(size__value="XL").delete()
    assert generate_variants(product) == 1
    assert generate_variants(product) == 0
    assert product.variants.get(size__value="XL").sku == "P-BLACK-XL"
