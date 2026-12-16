"""Ручная отправка рассылок и учёт результатов без зависимости от HTTP."""

import smtplib

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import validate_email
from django.db.models import Q
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from common.services import ServiceError, find_object
from .models import Mailing, MailingAttempt, MailingRun, MailingReachedRecipient


def mail_error_description(error):
    """Возвращает безопасный текст ошибки без SMTP-реквизитов и содержимого письма."""
    if isinstance(error, smtplib.SMTPResponseException):
        return f"Ошибка SMTP, код {error.smtp_code} ({type(error).__name__}). Сервер отклонил отправку."
    if isinstance(error, smtplib.SMTPRecipientsRefused):
        return "SMTPRecipientsRefused: сервер отклонил адрес получателя."
    if isinstance(error, (TimeoutError, ConnectionError, OSError)):
        return f"{type(error).__name__}: не удалось установить или сохранить соединение с почтовым сервером."
    return f"{type(error).__name__}: отправка письма завершилась ошибкой."


def mailing_addresses(mailing):
    """Выбирает актуальную аудиторию и исключает пустые, неверные и повторные email."""
    if mailing.audience == Mailing.Audience.SELECTED:
        addresses = mailing.recipients.values_list("email", flat=True)
    else:
        users = get_user_model().objects.filter(is_active=True)
        if mailing.audience == Mailing.Audience.AUTHORS:
            users = users.filter(is_author=True)
        elif mailing.audience == Mailing.Audience.ADMINS:
            users = users.filter(Q(is_staff=True) | Q(is_superuser=True))
        elif mailing.audience != Mailing.Audience.USERS:
            raise ServiceError("Неизвестная аудитория рассылки.")
        addresses = users.order_by("pk").values_list("email", flat=True)
    unique = {}
    for address in addresses:
        address = address.strip()
        try:
            validate_email(address)
        except ValidationError:
            continue
        unique.setdefault(address.lower(), address)
    return list(unique.values())


def send_mailing(*, user, mailing_id):
    """Отправляет письмо каждому адресату и возвращает числа успехов и ошибок.

    Требует отдельного права отправки. Блокировка рассылки защищает начало запуска;
    повторный одновременный запуск отклоняется. Завершённую можно отправить снова.
    Начало фиксируется отдельной транзакцией, результаты писем сохраняются по мере
    обработки. При аварии процесса статус останется «Запущена»: автоматический
    повтор опасен дубликатами. SMTP не транзакционен, однократная доставка не гарантируется.
    """
    if not user.is_authenticated or not user.is_active or not user.has_perm("contacts.send_mailing"):
        raise PermissionDenied("Недостаточно прав для отправки рассылки.")
    with transaction.atomic():
        mailing = find_object(Mailing.objects.select_for_update(), pk=mailing_id)
        if mailing.status == Mailing.Status.STARTED:
            raise ServiceError("Рассылка уже отправляется.")
        recipients = mailing_addresses(mailing)
        if not recipients:
            raise ServiceError("У рассылки нет получателей.")
        message = mailing.message
        message.full_clean()
        if mailing.first_send_at is None:
            mailing.first_send_at = timezone.now()
        mailing.ends_at = None
        mailing.status = Mailing.Status.STARTED
        mailing.save(update_fields=["first_send_at", "ends_at", "status"])
        run = MailingRun.objects.create(mailing=mailing, audience=mailing.audience, total=len(recipients))

    succeeded = failed = 0
    for email in recipients:
        attempted_at = timezone.now()
        try:
            sent = send_mail(
                message.subject, message.body, None, [email], using="default", fail_silently=False
            )
        except Exception as error:
            status = MailingAttempt.Status.FAILURE
            response = mail_error_description(error)
        else:
            status = MailingAttempt.Status.SUCCESS if sent == 1 else MailingAttempt.Status.FAILURE
            response = (
                "Почтовый backend принял письмо (send_mail вернул 1). Доставка в ящик не подтверждена."
                if sent == 1
                else "Почтовый backend не принял письмо (send_mail вернул 0)."
            )
        with transaction.atomic():
            if mailing.audience != Mailing.Audience.USERS:
                MailingAttempt.objects.create(
                    mailing=mailing, run=run, recipient_email=email, attempted_at=attempted_at,
                    status=status, server_response=response,
                )
            if status == MailingAttempt.Status.SUCCESS:
                MailingReachedRecipient.objects.get_or_create(email=email.strip().lower())
                succeeded += 1
            else:
                failed += 1
            MailingRun.objects.filter(pk=run.pk).update(succeeded=succeeded, failed=failed)
    mailing.ends_at = timezone.now()
    mailing.status = Mailing.Status.FINISHED
    with transaction.atomic():
        Mailing.objects.filter(pk=mailing.pk).update(ends_at=mailing.ends_at, status=mailing.status)
        MailingRun.objects.filter(pk=run.pk).update(finished_at=mailing.ends_at)
    return {"succeeded": succeeded, "failed": failed}
