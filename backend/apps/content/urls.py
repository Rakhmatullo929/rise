from django.urls import path

from . import views

urlpatterns = [
    path("content/home", views.HomeView.as_view(), name="content-home"),
    path("content/pages/<slug:slug>", views.PageView.as_view(), name="content-page"),
]
