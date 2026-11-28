from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.users.models import User


class Command(BaseCommand):
    help = "Покупатель с подтверждённым телефоном для сквозных тестов. Только для разработки и CI."

    def add_arguments(self, parser):
        parser.add_argument("--phone", default="+998900000099")
        parser.add_argument("--password", default="Rise-e2e-2026")

    def handle(self, *args, phone: str, password: str, **options):
        if not settings.DEBUG:
            raise CommandError("Тестовый покупатель создаётся только при DEBUG=True.")
        user, _ = User.objects.get_or_create(phone=phone, defaults={"first_name": "Тест"})
        user.phone_verified_at = user.phone_verified_at or timezone.now()
        user.set_password(password)
        user.is_active = True
        user.save()
        self.stdout.write(self.style.SUCCESS(f"Покупатель {phone} готов."))
