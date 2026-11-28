"""Описание способов входа в OpenAPI."""

from drf_spectacular.extensions import OpenApiAuthenticationExtension


class HeaderJWTScheme(OpenApiAuthenticationExtension):
    target_class = "apps.users.authentication.HeaderJWTAuthentication"
    name = "bearerAuth"

    def get_security_definition(self, auto_schema):
        return {"type": "http", "scheme": "bearer", "bearerFormat": "JWT", "description": "Приложение"}


class CookieJWTScheme(OpenApiAuthenticationExtension):
    target_class = "apps.users.authentication.CookieJWTAuthentication"
    name = "cookieAuth"

    def get_security_definition(self, auto_schema):
        return {
            "type": "apiKey",
            "in": "cookie",
            "name": "rise_access",
            "description": "Сайт. Изменяющие запросы — с заголовком X-Rise-Client: web",
        }
