from django.core.management.base import BaseCommand, CommandError

from apps.ops.alerts import send


class Command(BaseCommand):
    help = "Отправляет тестовое оповещение в Telegram — проверка, что оповещения доходят до команды."

    def handle(self, *args, **options):
        if not send("test", "тестовое оповещение — всё в порядке, канал работает", force=True):
            raise CommandError("Не отправлено: проверьте TELEGRAM_BOT_TOKEN и TELEGRAM_OPS_CHAT_ID.")
        self.stdout.write(self.style.SUCCESS("Отправлено."))
