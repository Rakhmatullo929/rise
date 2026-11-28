from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


class ClientRateThrottle(AnonRateThrottle):
    """Лимит для гостей по адресу клиента.

    Снаружи все запросы приходят через Caddy и несут X-Forwarded-For. Запросы без него —
    это сайт изнутри Docker (отрисовка страниц) или проверки здоровья: их не ограничиваем,
    иначе все посетители сайта делили бы один лимит.
    """

    scope = "client"

    def allow_request(self, request, view):
        if not request.META.get("HTTP_X_FORWARDED_FOR"):
            return True
        return super().allow_request(request, view)


class UserThrottle(UserRateThrottle):
    scope = "user"

    def allow_request(self, request, view):
        if not request.META.get("HTTP_X_FORWARDED_FOR") and not request.user.is_authenticated:
            return True
        return super().allow_request(request, view)
