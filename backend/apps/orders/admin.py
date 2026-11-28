from django.contrib import admin, messages
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, render
from django.urls import path, reverse
from django.utils.html import format_html
from rest_framework.exceptions import APIException, ValidationError

from apps.payments.models import Payment
from apps.payments.providers import PaymentError

from . import services
from .models import Order, OrderItem, OrderStatusLog, Refund


class ReadOnlyInline(admin.TabularInline):
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


class OrderItemInline(ReadOnlyInline):
    model = OrderItem
    fields = ("name", "sku", "color", "size", "price", "quantity", "refunded_quantity")
    readonly_fields = fields


class StatusLogInline(ReadOnlyInline):
    model = OrderStatusLog
    fields = ("created_at", "from_status", "to_status", "actor", "comment")
    readonly_fields = fields
    verbose_name_plural = "история"


class PaymentInline(ReadOnlyInline):
    model = Payment
    fields = ("created_at", "provider", "external_id", "amount", "status", "paid_at")
    readonly_fields = fields


class RefundInline(ReadOnlyInline):
    model = Refund
    fields = ("created_at", "amount", "reason", "provider_reference", "created_by")
    readonly_fields = fields


def error_text(error: Exception) -> str:
    if isinstance(error, ValidationError):
        return "; ".join(str(m) for messages_ in error.detail.values() for m in messages_)
    if isinstance(error, APIException):
        return str(error.detail)
    return str(error)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    change_form_template = "admin/orders/order/change_form.html"
    list_display = ("number", "created_at", "status_badge", "payment_method", "contact_name", "phone", "total_sum")
    list_filter = ("status", "payment_method", "delivery_method", "created_at")
    search_fields = ("number", "phone", "contact_name", "items__sku")
    date_hierarchy = "created_at"
    list_per_page = 50
    inlines = [OrderItemInline, PaymentInline, RefundInline, StatusLogInline]
    fieldsets = (
        (None, {"fields": ("number", "status", "payment_method", "created_at", "user")}),
        ("Покупатель", {"fields": ("contact_name", "phone", "comment")}),
        (
            "Доставка",
            {"fields": ("delivery_method", "delivery_zone", "city", "street", "house", "apartment", "landmark")},
        ),
        (
            "Суммы, сум",
            {"fields": ("subtotal", "promo", "discount", "delivery_price", "total", "paid_amount", "refunded_amount")},
        ),
    )
    readonly_fields = (
        "number",
        "status",
        "payment_method",
        "created_at",
        "user",
        "subtotal",
        "promo",
        "discount",
        "delivery_price",
        "total",
        "paid_amount",
        "refunded_amount",
        "delivery_method",
        "delivery_zone",
        "phone",
    )

    def has_add_permission(self, request):
        return False  # заказ создаёт только покупатель через сайт или приложение

    def has_delete_permission(self, request, obj=None):
        return False  # вместо удаления — отмена: так остаток вернётся на склад

    @admin.display(description="статус", ordering="status")
    def status_badge(self, obj):
        colors = {"awaiting_payment": "#a36b00", "paid": "#1b6e3a", "cancelled": "#888", "returned": "#888"}
        return format_html('<b style="color:{}">{}</b>', colors.get(obj.status, "#111"), obj.get_status_display())

    @admin.display(description="итого", ordering="total")
    def total_sum(self, obj):
        return f"{obj.total:,}".replace(",", " ")

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        extra_context = extra_context or {}
        if object_id:
            order = get_object_or_404(Order, pk=object_id)
            extra_context["next_statuses"] = [
                (status, Order.Status(status).label)
                for status in Order.Status.values
                if status in services.TRANSITIONS[order.status] and status != Order.Status.PAID
            ]
        return super().changeform_view(request, object_id, form_url, extra_context)

    def get_urls(self):
        view = self.admin_site.admin_view
        return [
            path("<int:pk>/status/", view(self.status_view), name="orders_order_status"),
            path("<int:pk>/refund/", view(self.refund_view), name="orders_order_refund"),
            path("<int:pk>/picking/", view(self.picking_view), name="orders_order_picking"),
            *super().get_urls(),
        ]

    def _back(self, order):
        return HttpResponseRedirect(reverse("admin:orders_order_change", args=[order.pk]))

    def status_view(self, request, pk):
        order = get_object_or_404(Order, pk=pk)
        if request.method == "POST" and self.has_change_permission(request, order):
            to = request.POST.get("status", "")
            try:
                services.change_status(order, to, actor=request.user, comment=request.POST.get("comment", ""))
                self.message_user(request, f"Заказ {order.number}: «{Order.Status(to).label}».")
            except (APIException, PaymentError, ValueError) as error:
                self.message_user(request, error_text(error), level=messages.ERROR)
        return self._back(order)

    def refund_view(self, request, pk):
        order = get_object_or_404(Order, pk=pk)
        items = list(order.items.all())
        if request.method == "POST" and self.has_change_permission(request, order):
            quantities = {}
            for item in items:
                raw = request.POST.get(f"qty_{item.pk}", "0") or "0"
                if raw.isdigit() and int(raw) > 0:
                    quantities[item.pk] = int(raw)
            try:
                refund = services.refund_items(
                    order, quantities, actor=request.user, reason=request.POST.get("reason", "")
                )
                self.message_user(request, f"Возврат оформлен: {refund.amount:,} сум.".replace(",", " "))
                return self._back(order)
            except (APIException, PaymentError) as error:
                self.message_user(request, error_text(error), level=messages.ERROR)
        rows = [
            {
                "item": item,
                "left": item.quantity - item.refunded_quantity,
                "amount": services.item_refund_amount(order, item, 1),
            }
            for item in items
        ]
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": f"Возврат по заказу {order.number}",
            "order": order,
            "rows": rows,
        }
        return render(request, "admin/orders/order/refund.html", context)

    def picking_view(self, request, pk):
        order = get_object_or_404(Order.objects.select_related("delivery_method", "delivery_zone"), pk=pk)
        return render(request, "admin/orders/order/picking.html", {"order": order, "items": order.items.all()})
