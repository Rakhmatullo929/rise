from django.contrib import admin
from django.utils.html import format_html

from .models import Banner, Collection, CollectionItem, Page


@admin.register(Banner)
class BannerAdmin(admin.ModelAdmin):
    list_display = ("title_ru", "position", "is_active", "preview")
    list_editable = ("position", "is_active")
    autocomplete_fields = ("product",)

    @admin.display(description="")
    def preview(self, obj):
        image = obj.image or (obj.product and obj.product.images.first() and obj.product.images.first().image)
        return format_html('<img src="{}" style="height:48px">', image.url) if image else ""


class CollectionItemInline(admin.TabularInline):
    model = CollectionItem
    extra = 0
    autocomplete_fields = ("product",)


@admin.register(Collection)
class CollectionAdmin(admin.ModelAdmin):
    list_display = ("name_ru", "slug", "show_on_home", "position")
    list_editable = ("show_on_home", "position")
    prepopulated_fields = {"slug": ("name_en",)}
    exclude = ("products",)
    inlines = [CollectionItemInline]


@admin.register(Page)
class PageAdmin(admin.ModelAdmin):
    list_display = ("title_ru", "slug", "is_published", "updated_at")
    list_editable = ("is_published",)
