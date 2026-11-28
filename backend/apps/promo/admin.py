from django.contrib import admin

from apps.orders.models import Order

from .models import PromoCode


@admin.register(PromoCode)
class PromoCodeAdmin(admin.ModelAdmin):
    list_display = ("code", "kind", "value", "min_subtotal", "valid_from", "valid_to", "uses", "max_uses", "is_active")
    list_filter = ("is_active", "kind")
    search_fields = ("code",)

    @admin.display(description="использован")
    def uses(self, obj):
        return Order.objects.filter(promo=obj).exclude(status=Order.Status.CANCELLED).count()
