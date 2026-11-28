from django.urls import path

from . import views

urlpatterns = [
    path("payments/atmos/callback", views.AtmosCallbackView.as_view(), name="payments-atmos-callback"),
    path("payments/fake/<str:external_id>", views.fake_checkout, name="payments-fake"),
]
