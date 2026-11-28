from django.conf import settings
from django.contrib import admin, messages
from django.db.models import Count, Sum
from django.http import HttpResponseRedirect
from django.shortcuts import render
from django.urls import path, reverse
from django.utils.html import format_html

from .importer import ImportFileError, import_rows, read_rows
from .models import (
    Category,
    Color,
    Product,
    ProductColor,
    ProductImage,
    Size,
    SizeChart,
    SizeChartRow,
    SizeScale,
    Variant,
)
from .services import generate_variants


def swatch(hex_value: str):
    return format_html(
        '<span style="display:inline-block;width:14px;height:14px;border-radius:50%;'
        'background:{};border:1px solid #D9D2C7;vertical-align:middle"></span>',
        hex_value,
    )


class SizeInline(admin.TabularInline):
    model = Size
    extra = 0


@admin.register(SizeScale)
class SizeScaleAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "sizes_list")
    inlines = [SizeInline]

    @admin.display(description="размеры")
    def sizes_list(self, obj):
        return ", ".join(size.value for size in obj.sizes.all())


@admin.register(Color)
class ColorAdmin(admin.ModelAdmin):
    list_display = ("sample", "name_ru", "slug", "hex", "position")
    list_display_links = ("name_ru",)
    list_editable = ("position",)
    search_fields = ("name_ru", "name_uz", "name_en", "slug")

    @admin.display(description="")
    def sample(self, obj):
        return swatch(obj.hex)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("__str__", "slug", "size_scale", "position", "is_published", "products_count")
    list_editable = ("position", "is_published")
    list_filter = ("parent", "is_published")
    prepopulated_fields = {"slug": ("name_en",)}
    fields = (
        "parent",
        "name_ru",
        "name_uz",
        "name_en",
        "slug",
        "size_scale",
        "position",
        "is_published",
    )

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("parent").annotate(_products=Count("products"))

    @admin.display(description="товаров", ordering="_products")
    def products_count(self, obj):
        return obj._products


class SizeChartRowInline(admin.TabularInline):
    model = SizeChartRow
    extra = 0

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        chart = getattr(request, "_size_chart", None)
        if db_field.name == "size" and chart is not None:
            kwargs["queryset"] = Size.objects.filter(scale=chart.scale)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(SizeChart)
class SizeChartAdmin(admin.ModelAdmin):
    list_display = ("name", "scale")
    inlines = [SizeChartRowInline]

    def get_form(self, request, obj=None, **kwargs):
        request._size_chart = obj
        return super().get_form(request, obj, **kwargs)


class ProductPartInline(admin.TabularInline):
    """Ограничивает выбор цвета и размера цветами и рядом этого товара."""

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        product = getattr(request, "_product", None)
        if db_field.name == "color" and self.model is not ProductColor:
            kwargs["queryset"] = (
                ProductColor.objects.filter(product=product).select_related("color", "product")
                if product
                else ProductColor.objects.none()
            )
        if db_field.name == "size":
            scale = product.effective_size_scale if product else None
            kwargs["queryset"] = Size.objects.filter(scale=scale) if scale else Size.objects.none()
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class ProductColorInline(ProductPartInline):
    model = ProductColor
    extra = 0
    fields = ("color", "position", "tryon_asset")
    verbose_name_plural = "1. Цвета — сначала добавьте цвета и сохраните"


class ProductImageInline(ProductPartInline):
    model = ProductImage
    extra = 0
    fields = ("preview", "image", "color", "position")
    readonly_fields = ("preview",)
    verbose_name_plural = "2. Фото"

    @admin.display(description="")
    def preview(self, obj):
        if not obj.pk or not obj.image:
            return ""
        return format_html('<img src="{}" style="height:64px;background:#EFE9DF">', obj.image.url)


class VariantInline(ProductPartInline):
    model = Variant
    extra = 0
    fields = ("color", "size", "sku", "stock", "price", "old_price")
    verbose_name_plural = "3. Варианты: цвет × размер, остаток и цена"


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    change_form_template = "admin/catalog/product/change_form.html"
    change_list_template = "admin/catalog/product/change_list.html"
    list_display = (
        "name_ru",
        "category",
        "price_display",
        "colors_count",
        "stock_total",
        "is_published",
    )
    list_filter = ("is_published", "category", "tryon_enabled", "season")
    search_fields = ("name_ru", "name_uz", "name_en", "slug", "variants__sku")
    list_select_related = ("category",)
    prepopulated_fields = {"slug": ("name_en",)}
    inlines = [ProductColorInline, ProductImageInline, VariantInline]
    actions = ["publish", "unpublish", "create_variants"]
    save_on_top = True
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "category",
                    ("name_ru", "name_uz", "name_en"),
                    "slug",
                    ("price", "old_price"),
                )
            },
        ),
        ("Публикация", {"fields": ("is_published", "published_at", "popularity")}),
        (
            "Описание",
            {
                "fields": (
                    ("description_ru", "description_uz", "description_en"),
                    ("composition_ru", "composition_uz", "composition_en"),
                    ("fit_ru", "fit_uz", "fit_en"),
                    ("care_ru", "care_uz", "care_en"),
                    "season",
                )
            },
        ),
        ("Размеры", {"fields": ("size_scale", "size_chart")}),
        ("Примерочная", {"fields": ("tryon_enabled", "tryon_category")}),
        (
            "Фискальные данные для чека",
            {"classes": ("collapse",), "fields": ("ikpu", "package_code", "vat_percent")},
        ),
    )

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .annotate(_stock=Sum("variants__stock"), _colors=Count("colors", distinct=True))
        )

    def get_form(self, request, obj=None, **kwargs):
        request._product = obj
        return super().get_form(request, obj, **kwargs)

    def view_on_site(self, obj):
        return f"{settings.SITE_URL}/ru/product/{obj.slug}"

    @admin.display(description="цена", ordering="price")
    def price_display(self, obj):
        return f"{obj.price:,} сум".replace(",", " ")

    @admin.display(description="цветов", ordering="_colors")
    def colors_count(self, obj):
        return obj._colors

    @admin.display(description="остаток", ordering="_stock")
    def stock_total(self, obj):
        return obj._stock or 0

    @admin.action(description="Опубликовать")
    def publish(self, request, queryset):
        for product in queryset:
            product.is_published = True
            product.save()
        self.message_user(request, f"Опубликовано: {queryset.count()}.")

    @admin.action(description="Снять с публикации")
    def unpublish(self, request, queryset):
        for product in queryset:
            product.is_published = False
            product.save()
        self.message_user(request, f"Снято с публикации: {queryset.count()}.")

    @admin.action(description="Создать недостающие варианты (все цвета × все размеры)")
    def create_variants(self, request, queryset):
        created = sum(generate_variants(product) for product in queryset)
        self.message_user(request, f"Создано вариантов: {created}.")

    def response_change(self, request, obj):
        if "_generate_variants" in request.POST:
            created = generate_variants(obj)
            if created:
                self.message_user(request, f"Создано вариантов: {created}. Заполните остатки.")
            else:
                self.message_user(
                    request,
                    "Новых вариантов нет: добавьте цвета или проверьте размерный ряд.",
                    level=messages.WARNING,
                )
            return HttpResponseRedirect(request.path)
        return super().response_change(request, obj)

    def get_urls(self):
        return [
            path(
                "import/",
                self.admin_site.admin_view(self.import_view),
                name="catalog_product_import",
            ),
            *super().get_urls(),
        ]

    def import_view(self, request):
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "Импорт товаров",
        }
        if request.method == "POST" and request.FILES.get("file"):
            upload = request.FILES["file"]
            try:
                rows = read_rows(upload.name, upload.read())
            except ImportFileError as exc:
                context["file_error"] = str(exc)
            else:
                report = import_rows(rows)
                context["report"] = report
                if report.ok:
                    self.message_user(
                        request,
                        f"Загружено строк: {report.rows}. Товаров новых: {report.products_created}, "
                        f"обновлено: {report.products_updated}. Вариантов новых: {report.variants_created}, "
                        f"обновлено: {report.variants_updated}.",
                    )
                    return HttpResponseRedirect(reverse("admin:catalog_product_changelist"))
        return render(request, "admin/catalog/product/import.html", context)
