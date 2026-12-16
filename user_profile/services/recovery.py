"""Подтверждение почты для одноразового восстановления доступа."""

import secrets
import time
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.forms import SetPasswordForm
from django.core.cache import cache
from django.core.mail import send_mail
from django.db import transaction
from django.db.models.functions import Lower, Trim
from django.utils import timezone
from django.utils.crypto import salted_hmac, constant_time_compare

from common.services import ServiceError
from ..models import RecoveryCode
from .registration import resend_limit_keys, report_confirmation_error

SESSION_KEY = "recovery_code_id"


def password_stamp(user):
    """Связывает проверку с текущим паролем, не сохраняя его повторно."""
    return salted_hmac("recovery-password", user.password, algorithm="sha256").hexdigest()


def digest(state, code):
    """Хеширует код с отдельным назначением, ID проверки и email."""
    return salted_hmac("recovery-code", f"{state.pk}:{state.email}:{code}", algorithm="sha256").hexdigest()


def send_code(email, address, previous_id=None):
    """Создаёт проверку с минутным лимитом; сообщает, если email отсутствует в базе."""
    for key in resend_limit_keys(address, email):
        key = key.replace("registration-send:", "recovery-send:", 1)
        if not cache.add(key, time.time() + 60, timeout=60):
            raise ServiceError("Повторно отправить код можно через минуту.")
    RecoveryCode.objects.filter(expires_at__lte=timezone.now()).delete()
    users = list(get_user_model().objects.annotate(normalized_email=Lower(Trim("email"))).filter(
        normalized_email=email,
    )[:2])
    if not users:
        raise ServiceError("Аккаунт с такой электронной почтой не найден.")
    user = users[0] if len(users) == 1 and users[0].is_active and users[0].has_usable_password() else None
    code = f"{secrets.randbelow(1000000):06d}"
    state = RecoveryCode(
        user=user, email=email, password_stamp=password_stamp(user) if user else "",
        expires_at=timezone.now() + timedelta(minutes=30),
    )
    state.code_hash = digest(state, code)
    state.save()
    if previous_id:
        RecoveryCode.objects.filter(pk=previous_id).delete()
    if user:
        try:
            sent = send_mail(
                "Восстановление доступа — MarketPlace",
                f"Ваш код восстановления: {code}\nКод действует 30 минут. "
                "Он позволяет войти в аккаунт. Никому его не сообщайте. "
                "Если вы не запрашивали восстановление, проигнорируйте письмо.",
                None, [email], using="default", fail_silently=False,
            )
            if not sent:
                raise RuntimeError("Email backend returned zero")
        except Exception as error:
            # Не раскрываем реквизиты SMTP; неуспешная доставка не должна давать доступ к аккаунту.
            report_confirmation_error(error)
            state.user = None
            state.save(update_fields=["user"])
    return str(state.pk)


def valid_user(state, *, lock=False):
    """Проверяет активность, прежнюю почту и неизменность пароля аккаунта."""
    if state is None or state.expires_at <= timezone.now() or not state.user_id:
        return None
    query = get_user_model().objects
    if lock:
        query = query.select_for_update()
    user = query.filter(pk=state.user_id, is_active=True).first()
    if user and user.email.strip().lower() == state.email and user.has_usable_password():
        if constant_time_compare(password_stamp(user), state.password_stamp):
            return user
    return None


def verify_code(identifier, code):
    """Проверяет код под блокировкой; не откатывает счётчик пяти неверных попыток."""
    with transaction.atomic():
        state = RecoveryCode.objects.select_for_update().filter(pk=identifier).first() if identifier else None
        if not valid_user(state) or state.attempts >= 5:
            return False
        if state.verified:
            return True
        state.attempts += 1
        state.verified = constant_time_compare(state.code_hash, digest(state, code))
        state.save(update_fields=["attempts", "verified"])
        return state.verified


@transaction.atomic
def complete_recovery(identifier, data, *, skip=False):
    """Однократно завершает восстановление; необязательный пароль проверяет стандартной формой Django."""
    state = RecoveryCode.objects.select_for_update().filter(pk=identifier).first() if identifier else None
    user = valid_user(state, lock=True)
    if not user or not state.verified:
        raise ServiceError("Подтверждение истекло. Запросите новый код.")
    if not skip:
        form = SetPasswordForm(user, data)
        if not form.is_valid():
            return None, form.errors.get_json_data()
        user = form.save()
    # Расходуем только эту проверку: другие проверки с прежним паролем становятся недействительны.
    state.delete()
    return user, None
