"""Оповещения команде в Telegram: недоступность, диск, платежи, расход примерочной, резервные копии.

Одно и то же оповещение повторяется не чаще раза в час, чтобы не заваливать чат.
"""

import logging
import shutil
from pathlib import Path

import httpx
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

logger = logging.getLogger(__name__)
REPEAT_SECONDS = 60 * 60
DISK_LIMIT = 0.85
BACKUP_MAX_AGE_HOURS = 26


def send(key: str, text: str, force: bool = False) -> bool:
    if not force and not cache.add(f"alert:{key}", 1, timeout=REPEAT_SECONDS):
        return False
    chat = settings.TELEGRAM_OPS_CHAT_ID or settings.TELEGRAM_ORDERS_CHAT_ID
    logger.error("Оповещение: %s", text)
    if not (settings.TELEGRAM_BOT_TOKEN and chat):
        return False
    response = httpx.post(
        f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage",
        json={"chat_id": chat, "text": f"⚠️ Rise: {text}"},
        timeout=10,
    )
    return response.status_code < 400


def check_disk() -> list[tuple[str, str]]:
    problems = []
    for path in {Path(settings.MEDIA_ROOT), Path(settings.PRIVATE_MEDIA_ROOT)}:
        if not path.exists():
            continue
        usage = shutil.disk_usage(path)
        share = usage.used / usage.total
        if share > DISK_LIMIT:
            free_gb = usage.free / 1024**3
            problems.append((f"disk:{path}", f"диск заполнен на {share:.0%}, свободно {free_gb:.1f} ГБ ({path})"))
    return problems


def check_payments() -> list[tuple[str, str]]:
    from apps.orders.models import Order
    from apps.payments.models import Payment

    problems = []
    hour_ago = timezone.now() - timezone.timedelta(hours=1)
    failed = Payment.objects.filter(status=Payment.Status.FAILED, created_at__gte=hour_ago).count()
    if failed >= 3:
        problems.append(("payments:failed", f"за час не прошло {failed} оплат — проверьте Atmos"))
    stuck_after = timezone.now() - timezone.timedelta(minutes=settings.ORDER_PAYMENT_TIMEOUT_MINUTES + 15)
    stuck = Order.objects.filter(status=Order.Status.AWAITING_PAYMENT, created_at__lt=stuck_after).count()
    if stuck:
        problems.append(
            ("payments:stuck", f"{stuck} заказ(ов) ждут оплату дольше срока — не работает автоотмена или Celery")
        )
    return problems


def check_tryon() -> list[tuple[str, str]]:
    from apps.tryon.models import TryOnJob, TryOnSettings
    from apps.tryon.services import spent_today

    problems = []
    budget = TryOnSettings.load().daily_budget_usd
    spent = spent_today()
    if budget and spent >= budget * 8 / 10:
        problems.append(("tryon:budget", f"примерочная потратила ${spent:.2f} из ${budget:.2f} дневного потолка"))
    hour_ago = timezone.now() - timezone.timedelta(hours=1)
    recent = TryOnJob.objects.filter(created_at__gte=hour_ago, from_cache=False)
    total = recent.count()
    failed = recent.filter(status=TryOnJob.Status.FAILED).count()
    if total >= 5 and failed / total > 0.3:
        problems.append(("tryon:errors", f"за час {failed} из {total} примерок с ошибкой — проверьте FASHN"))
    return problems


def check_backup() -> list[tuple[str, str]]:
    """Скрипт резервного копирования пишет время последней удачной копии в media/.backup-ok."""
    if not settings.BACKUP_EXPECTED:
        return []
    marker = Path(settings.MEDIA_ROOT) / ".backup-ok"
    if not marker.exists():
        return [("backup:missing", "резервных копий ещё не было")]
    age = timezone.now().timestamp() - marker.stat().st_mtime
    if age > BACKUP_MAX_AGE_HOURS * 3600:
        return [("backup:old", f"последней резервной копии {age / 3600:.0f} ч — проверьте backup.sh")]
    return []


def run_checks() -> list[str]:
    sent = []
    for check in (check_disk, check_payments, check_tryon, check_backup):
        try:
            problems = check()
        except Exception:
            logger.exception("Проверка %s упала", check.__name__)
            problems = [(f"check:{check.__name__}", f"проверка {check.__name__} упала — смотрите Sentry")]
        for key, text in problems:
            send(key, text)
            sent.append(text)
    return sent
