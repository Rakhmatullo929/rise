from .models import Product, Variant


def build_sku(product: Product, color_slug: str, size_value: str | None) -> str:
    parts = [product.slug, color_slug] + ([size_value] if size_value else [])
    return "-".join(parts).upper()


def generate_variants(product: Product) -> int:
    """Создаёт недостающие варианты для всех цветов товара × всех размеров его ряда."""
    scale = product.effective_size_scale
    sizes = list(scale.sizes.all()) if scale and scale.kind != scale.Kind.ONE_SIZE else [None]
    existing = set(product.variants.values_list("color_id", "size_id"))
    created = 0
    for product_color in product.colors.select_related("color"):
        for size in sizes:
            key = (product_color.pk, size.pk if size else None)
            if key in existing:
                continue
            Variant.objects.create(
                product=product,
                color=product_color,
                size=size,
                sku=build_sku(product, product_color.color.slug, size.value if size else None),
            )
            created += 1
    return created
