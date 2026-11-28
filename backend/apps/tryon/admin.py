from django.contrib import admin
from django.db.models import Avg, Count, Q, Sum
from django.db.models.functions import TruncDate
from django.shortcuts import render
from django.urls import path, reverse
from django.utils import timezone

from .models import TryOnJob, TryOnSettings


@admin.register(TryOnSettings)
class TryOnSettingsAdmin(admin.ModelAdmin):
    list_display = ("__str__", "enabled", "guest_limit", "user_daily_limit", "daily_budget_usd")

    def has_add_permission(self, request):
        return not TryOnSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        TryOnSettings.load()
        return super().changelist_view(request, extra_context)


@admin.register(TryOnJob)
class TryOnJobAdmin(admin.ModelAdmin):
    """Только учёт: сами фото покупателей в админке не показываются."""

    change_list_template = "admin/tryon/tryonjob/change_list.html"
    list_display = ("created_at", "status", "provider", "model", "from_cache", "seconds_display", "cost_usd", "error")
    list_filter = ("status", "provider", "from_cache", "created_at")
    date_hierarchy = "created_at"
    fields = ("id", "status", "variant", "provider", "model", "from_cache", "attempts", "cost_usd", "seconds", "error")
    readonly_fields = fields

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    @admin.display(description="время, с", ordering="seconds")
    def seconds_display(self, obj):
        return f"{obj.seconds:.1f}" if obj.seconds is not None else "—"

    def get_urls(self):
        return [
            path("stats/", self.admin_site.admin_view(self.stats_view), name="tryon_tryonjob_stats"),
            *super().get_urls(),
        ]

    def stats_view(self, request):
        since = timezone.now() - timezone.timedelta(days=30)
        rows = (
            TryOnJob.objects.filter(created_at__gte=since, from_cache=False)
            .annotate(day=TruncDate("created_at"))
            .values("day", "provider")
            .annotate(
                total=Count("id"),
                failed=Count("id", filter=Q(status=TryOnJob.Status.FAILED)),
                cost=Sum("cost_usd"),
                avg_seconds=Avg("seconds", filter=Q(status=TryOnJob.Status.DONE)),
            )
            .order_by("-day", "provider")
        )
        cached = TryOnJob.objects.filter(created_at__gte=since, from_cache=True).count()
        for row in rows:
            row["error_rate"] = round(100 * row["failed"] / row["total"]) if row["total"] else 0
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "Примерочная: статистика за 30 дней",
            "rows": rows,
            "cached": cached,
            "total_cost": sum((row["cost"] or 0) for row in rows),
        }
        return render(request, "admin/tryon/tryonjob/stats.html", context)

    def changelist_view(self, request, extra_context=None):
        extra_context = {**(extra_context or {}), "stats_url": reverse("admin:tryon_tryonjob_stats")}
        return super().changelist_view(request, extra_context)
