"""Права, сроки и сохранение блокировки аккаунта."""

import calendar
import logging
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from common.services import ServiceError
from .models import AccountBan


def active_ban(user):
    """Находит действующую блокировку; истёкшая не ограничивает доступ без фоновых задач."""
    if not user.is_authenticated:
        return None
    now = timezone.now()
    return AccountBan.objects.filter(user_id=user.pk, starts_at__lte=now, revoked_at__isnull=True).filter(
        Q(ends_at__isnull=True) | Q(ends_at__gt=now),
    ).first()


def can_ban(actor, target):
    """Проверяет отдельное право, запрет самоблокировки и защиту суперпользователя."""
    return bool(
        actor.is_authenticated and actor.is_active and actor.pk != target.pk
        and actor.has_perm("users.ban_customuser")
        and (not target.is_superuser or actor.is_superuser)
        and not active_ban(actor)
    )


def ban_period(unit, amount, now):
    """Вычисляет срок; месяцы календарные, с последним допустимым днём месяца."""
    if unit == "indefinite":
        return None, "на неопределённый срок"
    if unit == "hours":
        return now + timedelta(hours=amount), f"на {amount} ч."
    if unit == "days":
        return now + timedelta(days=amount), f"на {amount} дн."
    local = timezone.localtime(now)
    index = local.year * 12 + local.month - 1 + amount
    year, month = divmod(index, 12)
    month += 1
    end = local.replace(year=year, month=month, day=min(local.day, calendar.monthrange(year, month)[1]))
    return end, f"на {amount} мес."


def notify_ban(ban_id):
    """Отправляет уведомление после фиксации; ошибка почты не отменяет блокировку."""
    ban = AccountBan.objects.select_related("user").get(pk=ban_id)
    until = (
        f", до {timezone.localtime(ban.ends_at):%d.%m.%Y %H:%M %Z}"
        if ban.ends_at else "; дата автоматической разблокировки не установлена"
    )
    body = (
        f"К сожалению, ваш аккаунт забанен {ban.duration_label}{until} "
        f"по причине: {ban.reason_text}.\n\n"
        "Если вы не согласны с решением администраторов, то вы можете обратиться к нам "
        "на нашем сайте или в приложении на странице «Контакты»."
    )
    try:
        if not ban.user.email or send_mail(
            "Блокировка аккаунта — MarketPlace", body, None, [ban.user.email], using="default", fail_silently=False,
        ) != 1:
            raise RuntimeError("Notification not accepted")
    except Exception as error:
        logging.getLogger(__name__).error("Ban notification failed: %s", type(error).__name__)
    else:
        AccountBan.objects.filter(pk=ban_id).update(notification_sent_at=timezone.now())


@transaction.atomic
def ban_account(actor, target_id, data):
    """Блокирует аккаунт под блокировками строк; повторяет проверки прав на сервере."""
    from .ban_forms import AccountBanForm

    if not actor.is_authenticated:
        raise PermissionDenied
    # Единый порядок блокировок исключает взаимную блокировку двух модераторов.
    users = {u.pk: u for u in get_user_model().objects.select_for_update().filter(
        pk__in=[actor.pk, target_id],
    ).order_by("pk")}
    current_actor, target = users.get(actor.pk), users.get(target_id)
    if not current_actor or not target or not can_ban(current_actor, target):
        raise PermissionDenied("Недостаточно прав для блокировки этого аккаунта.")
    form = AccountBanForm(data)
    if not form.is_valid():
        raise ServiceError("Проверьте срок и причину блокировки.")
    if active_ban(target):
        raise ServiceError("Аккаунт уже заблокирован.")
    now = timezone.now()
    values = form.cleaned_data
    ends_at, duration = ban_period(values["unit"], values["amount"], now)
    ban = AccountBan.objects.create(
        user=target, moderator=current_actor, starts_at=now, ends_at=ends_at, duration_label=duration,
        reason=values["reason"], explanation=values["explanation"],
    )
    transaction.on_commit(lambda: notify_ban(ban.pk))
    return ban


@transaction.atomic
def unban_account(actor, target_id, ban_id):
    """Снимает конкретный бан, сохраняя первоначальный срок и автора снятия в истории."""
    if not actor.is_authenticated:
        raise PermissionDenied
    users = {user.pk: user for user in get_user_model().objects.select_for_update().filter(
        pk__in=[actor.pk, target_id],
    ).order_by("pk")}
    current_actor, target = users.get(actor.pk), users.get(target_id)
    if not current_actor or not target or not can_ban(current_actor, target):
        raise PermissionDenied
    ban = active_ban(target)
    if not ban or ban.pk != ban_id:
        raise ServiceError("Эта блокировка уже завершена или заменена. Откройте форму снова.")
    ban.revoked_at = timezone.now()
    ban.revoked_by = current_actor
    ban.save(update_fields=["revoked_at", "revoked_by"])
    return ban
