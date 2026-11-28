from django.urls import path

from . import views

urlpatterns = [
    path("checkout/quote", views.QuoteView.as_view(), name="checkout-quote"),
    path("orders", views.OrdersView.as_view(), name="orders"),
    path("orders/<str:number>", views.OrderView.as_view(), name="order"),
    path("orders/<str:number>/pay", views.OrderPayView.as_view(), name="order-pay"),
    path("orders/<str:number>/cancel", views.OrderCancelView.as_view(), name="order-cancel"),
    path("orders/<str:number>/repeat", views.OrderRepeatView.as_view(), name="order-repeat"),
]
