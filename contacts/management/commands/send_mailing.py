"""Команда ручной отправки одной рассылки через общий сервис."""

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError

from common.services import ServiceError
from contacts.services import send_mailing


class Command(BaseCommand):
    """Отправляет рассылку от имени пользователя с правом contacts.send_mailing."""

    help = (
        "Отправить рассылку: send_mailing <ID рассылки> --user <ID пользователя>. "
        "Повторный запуск отправляет письма снова."
    )

    def add_arguments(self, parser):
        """Принимает номер рассылки и аккаунт, чьи права нужно проверить."""
        parser.add_argument("mailing_id", type=int)
        parser.add_argument("--user", type=int, required=True, dest="user_id")

    def handle(self, *args, **options):
        """Запускает отправку и выводит итог без адресов и содержимого писем."""
        try:
            user = get_user_model().objects.get(pk=options["user_id"])
        except get_user_model().DoesNotExist as error:
            raise CommandError("Пользователь не найден.") from error
        try:
            result = send_mailing(user=user, mailing_id=options["mailing_id"])
        except (ServiceError, PermissionDenied, ValidationError) as error:
            raise CommandError(str(error)) from error
        summary = f"Успешно: {result['succeeded']}; не успешно: {result['failed']}."
        if result["failed"]:
            raise CommandError(summary + " Подробности — в журнале попыток рассылок.")
        self.stdout.write(self.style.SUCCESS(summary))
