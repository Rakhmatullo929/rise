from django.urls import path

from . import views

urlpatterns = [
    path("wishlist", views.WishlistView.as_view(), name="wishlist"),
    path("wishlist/<slug:slug>", views.WishlistItemView.as_view(), name="wishlist-item"),
]
