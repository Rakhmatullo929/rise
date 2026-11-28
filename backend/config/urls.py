from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

api_v1 = [
    path("", include("apps.core.urls")),
    path("", include("apps.catalog.urls")),
    path("", include("apps.content.urls")),
    path("", include("apps.users.urls")),
    path("", include("apps.cart.urls")),
    path("", include("apps.wishlist.urls")),
    path("", include("apps.orders.urls")),
    path("", include("apps.payments.urls")),
    path("", include("apps.tryon.urls")),
    path("", include("apps.analytics.urls")),
    path("", include("apps.devices.urls")),
    path("schema", SpectacularAPIView.as_view(), name="schema"),
    path("docs", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_v1)),
]

if settings.DEBUG:
    urlpatterns += static("/media/", document_root=settings.MEDIA_ROOT)

if settings.ADMIN_REQUIRE_2FA:
    from django_otp.admin import OTPAdminSite

    # Вход в админку — пароль и код из приложения-аутентификатора (manage.py admin_2fa <телефон>).
    admin.site.__class__ = OTPAdminSite

admin.site.site_header = "Rise — управление магазином"
admin.site.site_title = "Rise"
admin.site.index_title = "Разделы"
