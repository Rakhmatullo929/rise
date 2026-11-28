import itertools

from django.core.files.uploadedfile import SimpleUploadedFile

from apps.catalog.models import (
    Category,
    Color,
    Product,
    ProductColor,
    ProductImage,
    Size,
    SizeScale,
    Variant,
)

_seq = itertools.count()

# Минимальный валидный GIF 1×1.
PIXEL = (
    b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff!\xf9\x04\x00\x00\x00\x00\x00"
    b",\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"
)


def scale(values=("S", "M", "L", "XL", "XXL"), kind=SizeScale.Kind.CLOTHING) -> SizeScale:
    obj = SizeScale.objects.create(name=f"Ряд {next(_seq)}", kind=kind)
    for position, value in enumerate(values):
        Size.objects.create(scale=obj, value=value, position=position)
    return obj


def color(slug: str, **kwargs) -> Color:
    obj, _ = Color.objects.get_or_create(
        slug=slug, defaults={"name_ru": kwargs.get("name_ru", slug), "hex": "#000000", **kwargs}
    )
    return obj


def category(slug: str, parent: Category | None = None, size_scale: SizeScale | None = None, **kwargs) -> Category:
    return Category.objects.create(
        slug=slug,
        parent=parent,
        name_ru=kwargs.pop("name_ru", slug),
        size_scale=size_scale,
        **kwargs,
    )


def product(slug: str, cat: Category, price: int = 100_000, *, colors=("black",), stock=5, **kwargs) -> Product:
    obj = Product.objects.create(
        slug=slug,
        category=cat,
        name_ru=kwargs.pop("name_ru", slug),
        price=price,
        is_published=True,
        **kwargs,
    )
    sizes = list(obj.effective_size_scale.sizes.all()) if obj.effective_size_scale else [None]
    for position, color_slug in enumerate(colors):
        product_color = ProductColor.objects.create(product=obj, color=color(color_slug), position=position)
        ProductImage.objects.create(
            product=obj,
            color=product_color,
            image=SimpleUploadedFile(f"{slug}-{color_slug}.gif", PIXEL, content_type="image/gif"),
        )
        for size in sizes:
            Variant.objects.create(
                product=obj,
                color=product_color,
                size=size,
                sku=f"{slug}-{color_slug}-{size.value if size else 'one'}".upper(),
                stock=stock,
            )
    return obj
