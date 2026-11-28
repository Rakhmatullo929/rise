from django.contrib import admin
from django.db.models import Count, Sum
from django.shortcuts import render
from django.urls import path, reverse
from django.utils import timezone

from .models import Event

FUNNEL = [
    Event.Name.PRODUCT_VIEW,
    Event.Name.ADD_TO_CART,
    Event.Name.BEGIN_CHECKOUT,
    Event.Name.PURCHASE,
]
TRYON = [Event.Name.TRYON_START, Event.Name.TRYON_DONE, Event.Name.PURCHASE_AFTER_TRYON]


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    change_list_template = "admin/analytics/event/change_list.html"
    list_display = ("created_at", "name", "platform", "product_slug", "order_number", "value", "user")
    list_filter = ("name", "platform", "created_at")
    search_fields = ("product_slug", "order_number")
    date_hierarchy = "created_at"
    readonly_fields = [f.name for f in Event._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def get_urls(self):
        return [
            path("report/", self.admin_site.admin_view(self.report_view), name="analytics_event_report"),
            *super().get_urls(),
        ]

    def report_view(self, request):
        days = int(request.GET.get("days", 7)) if request.GET.get("days", "7").isdigit() else 7
        since = timezone.now() - timezone.timedelta(days=days)
        stats = {
            row["name"]: row
            for row in Event.objects.filter(created_at__gte=since)
            .values("name")
            .annotate(count=Count("id"), sessions=Count("session_id", distinct=True), value=Sum("value"))
        }

        def rows(names):
            result, previous = [], None
            for name in names:
                row = stats.get(name, {"count": 0, "value": 0})
                count = row["count"]
                rate = round(100 * count / previous) if previous else None
                result.append(
                    {"label": Event.Name(name).label, "count": count, "rate": rate, "value": row["value"] or 0}
                )
                previous = count or None
            return result

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": f"Воронка продаж за {days} дн.",
            "funnel": rows(FUNNEL),
            "tryon": rows(TRYON),
            "days": days,
        }
        return render(request, "admin/analytics/event/report.html", context)

    def changelist_view(self, request, extra_context=None):
        extra_context = {**(extra_context or {}), "report_url": reverse("admin:analytics_event_report")}
        return super().changelist_view(request, extra_context)
