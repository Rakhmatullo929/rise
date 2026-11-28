from django.urls import path

from . import views

urlpatterns = [path("analytics/events", views.EventView.as_view(), name="analytics-events")]
