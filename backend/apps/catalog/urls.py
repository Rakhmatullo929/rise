from django.urls import path

from . import views

urlpatterns = [
    path("catalog/categories", views.CategoryListView.as_view(), name="catalog-categories"),
    path("catalog/products", views.ProductListView.as_view(), name="catalog-products"),
    path("catalog/products/<slug:slug>", views.ProductDetailView.as_view(), name="catalog-product"),
    path("catalog/filters", views.FacetsView.as_view(), name="catalog-filters"),
    path("catalog/suggest", views.SuggestView.as_view(), name="catalog-suggest"),
    path("catalog/sitemap", views.SitemapView.as_view(), name="catalog-sitemap"),
]
