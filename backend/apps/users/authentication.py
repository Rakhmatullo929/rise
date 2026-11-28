"""Как API узнаёт покупателя.

Приложение передаёт access-токен в заголовке Authorization: Bearer.
Сайт хранит его в httpOnly-cookie rise_access — JavaScript страницы токен не видит.
Для изменяющих запросов по cookie нужен заголовок X-Rise-Client: web: чужой сайт не может
его добавить без CORS, которого у API нет, — это защита от подделки запросов (CSRF).
"""

from rest_framework import exceptions
from rest_framework.permissions import SAFE_METHODS
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken

ACCESS_COOKIE = "rise_access"
REFRESH_COOKIE = "rise_refresh"
WEB_CLIENT_HEADER = "HTTP_X_RISE_CLIENT"


def is_web_client(request) -> bool:
    return request.META.get(WEB_CLIENT_HEADER) == "web"


class HeaderJWTAuthentication(JWTAuthentication):
    """Authorization: Bearer <access>."""


class CookieJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        raw = request.COOKIES.get(ACCESS_COOKIE)
        if not raw:
            return None
        if request.method not in SAFE_METHODS and not is_web_client(request):
            raise exceptions.PermissionDenied("Запрос с cookie без заголовка X-Rise-Client отклонён.")
        try:
            token = self.get_validated_token(raw.encode())
        except InvalidToken:
            # Просроченный токен в cookie не мешает открывать каталог: запрос идёт как от гостя,
            # а сайт заранее обновляет токен по rise_access_exp.
            return None
        return self.get_user(token), token
