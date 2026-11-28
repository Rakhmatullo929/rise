from django.contrib import admin

from .models import DeliveryMethod, DeliveryZone


class ZoneInline(admin.TabularInline):
    model = DeliveryZone
    extra = 0
    fields = ("name_ru", "name_uz", "name_en", "price", "position", "is_active")


@admin.register(DeliveryMethod)
class DeliveryMethodAdmin(admin.ModelAdmin):
    list_display = ("name_ru", "kind", "price", "free_from", "position", "is_active")
    list_editable = ("position", "is_active")
    prepopulated_fields = {"code": ("name_ru",)}
    inlines = [ZoneInline]
