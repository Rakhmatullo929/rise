import io

import pytest
from openpyxl import Workbook

from apps.catalog.importer import ImportFileError, import_rows, read_rows
from apps.catalog.models import Product, Variant
from apps.catalog.tests import factories as f

HEADER = "product,category,name_ru,price,color,size,sku,stock\n"


@pytest.fixture
def setup(db):
    f.category("jackets", size_scale=f.scale())
    f.color("black")
    f.color("navy")


def run_csv(text: str):
    return import_rows(read_rows("goods.csv", text.encode("utf-8")))


def test_creates_product_with_colors_and_variants(setup):
    report = run_csv(
        HEADER
        + "denim,jackets,Куртка,890 000,black,M,D-BLACK-M,4\n"
        + "denim,,,,black,L,D-BLACK-L,0\n"
        + "denim,,,,navy,M,D-NAVY-M,2\n"
    )
    assert report.ok, report.errors
    product = Product.objects.get(slug="denim")
    assert product.price == 890_000
    assert product.colors.count() == 2
    assert Variant.objects.get(sku="D-BLACK-M").stock == 4
    assert (report.products_created, report.variants_created) == (1, 3)


def test_updates_stock_of_existing_variant(setup):
    run_csv(HEADER + "denim,jackets,Куртка,890000,black,M,D-BLACK-M,4\n")
    report = run_csv("product,color,size,sku,stock\ndenim,black,M,D-BLACK-M,9\n")
    assert report.ok
    assert Variant.objects.get(sku="D-BLACK-M").stock == 9
    assert report.variants_updated == 1


def test_any_error_rolls_back_whole_file(setup):
    report = run_csv(
        HEADER
        + "denim,jackets,Куртка,890000,black,M,D-BLACK-M,4\n"
        + "denim,,,,red,M,D-RED-M,1\n"
        + "denim,,,,black,XXXL,D-BLACK-XXXL,1\n"
        + "shirt,unknown,Рубашка,100,black,M,S-M,1\n"
    )
    assert [e.row for e in report.errors] == [3, 4, 5]
    assert "red" in report.errors[0].message
    assert not Product.objects.exists()


def test_semicolon_csv_and_xlsx_are_read(setup):
    rows = read_rows("goods.csv", b"product;color;sku\nx;black;X-1\n")
    assert rows == [{"product": "x", "color": "black", "sku": "X-1"}]

    book = Workbook()
    sheet = book.active
    sheet.append(["Product", "Color", "SKU", "Stock"])
    sheet.append(["x", "black", "X-1", 3.0])
    buffer = io.BytesIO()
    book.save(buffer)
    assert read_rows("goods.xlsx", buffer.getvalue()) == [
        {"product": "x", "color": "black", "sku": "X-1", "stock": "3"}
    ]


def test_rejects_unknown_format_and_missing_columns(setup):
    with pytest.raises(ImportFileError):
        read_rows("goods.txt", b"x")
    with pytest.raises(ImportFileError, match="sku"):
        read_rows("goods.csv", b"product,color\nx,black\n")
