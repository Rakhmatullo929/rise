from django.apps import AppConfig


class TryonConfig(AppConfig):
    name = "apps.tryon"
    verbose_name = "Примерочная"

    def ready(self):
        from . import signals  # noqa: F401
