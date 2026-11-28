from django.contrib import admin

from .models import AppSettings, Device


@admin.register(AppSettings)
class AppSettingsAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return not AppSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        AppSettings.load()
        return super().changelist_view(request, extra_context)


@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin):
    list_display = ("user", "platform", "app_version", "marketing", "updated_at")
    list_filter = ("platform", "marketing")
    readonly_fields = ("user", "token", "platform", "app_version", "marketing", "updated_at")

    def has_add_permission(self, request):
        return False
