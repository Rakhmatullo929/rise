from django.urls import path

from . import views

urlpatterns = [
    path("app/config", views.AppConfigView.as_view(), name="app-config"),
    path("me/devices", views.DevicesView.as_view(), name="me-devices"),
]
