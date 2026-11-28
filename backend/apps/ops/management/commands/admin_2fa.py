import io

import qrcode
from django.core.management.base import BaseCommand, CommandError
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.users.models import User


class Command(BaseCommand):
    help = "Подключает второй фактор входа в админку: QR-код для Google Authenticator, 1Password и т. п."

    def add_arguments(self, parser):
        parser.add_argument("phone", help="телефон сотрудника, например +998901234567")
        parser.add_argument("--reset", action="store_true", help="удалить старые устройства сотрудника")

    def handle(self, *args, phone: str, reset: bool, **options):
        user = User.objects.filter(phone=phone, is_staff=True).first()
        if user is None:
            raise CommandError("Сотрудник с таким телефоном не найден (нужен доступ в админку).")
        if reset:
            TOTPDevice.objects.filter(user=user).delete()
        device = TOTPDevice.objects.create(user=user, name="Rise admin", confirmed=True)
        url = device.config_url
        qr = qrcode.QRCode(border=1)
        qr.add_data(url)
        buffer = io.StringIO()
        qr.print_ascii(out=buffer, invert=True)
        self.stdout.write(buffer.getvalue())
        self.stdout.write(f"Отсканируйте код в приложении-аутентификаторе или введите вручную:\n{url}")
