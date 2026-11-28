from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter(trailing_slash=False)
router.register("me/addresses", views.AddressViewSet, basename="address")

urlpatterns = [
    path("auth/providers", views.ProvidersView.as_view()),
    path("auth/register/request-code", views.RegisterRequestCodeView.as_view()),
    path("auth/register/verify-code", views.RegisterVerifyCodeView.as_view()),
    path("auth/register/confirm", views.RegisterConfirmView.as_view()),
    path("auth/login", views.LoginView.as_view()),
    path("auth/refresh", views.RefreshView.as_view()),
    path("auth/logout", views.LogoutView.as_view()),
    path("auth/password/request-code", views.PasswordRequestCodeView.as_view()),
    path("auth/password/verify-code", views.PasswordVerifyCodeView.as_view()),
    path("auth/password/confirm", views.PasswordConfirmView.as_view()),
    path("auth/google", views.GoogleLoginView.as_view()),
    path("auth/telegram", views.TelegramLoginView.as_view()),
    path("auth/apple", views.AppleLoginView.as_view()),
    path("me", views.MeView.as_view()),
    path("me/phone/request-code", views.MePhoneRequestCodeView.as_view()),
    path("me/phone/confirm", views.MePhoneConfirmView.as_view()),
    *router.urls,
]
