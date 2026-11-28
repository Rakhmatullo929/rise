from django.apps import AppConfig


class UsersConfig(AppConfig):
    name = "apps.users"
    verbose_name = "Покупатели и сотрудники"

    def ready(self):
        from . import schema  # noqa: F401
