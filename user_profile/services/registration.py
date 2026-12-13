import hashlib
import logging
import math
import time
import secrets
import smtplib
import ssl
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from ..models import RegistrationCode

MAX_ATTEMPTS = 5
SESSION_KEY = "registration_code_id"


def code_digest(state, code):
    """Создаёт HMAC кода, связанный с проверкой и email; сам код в БД не хранится."""
    return salted_hmac("registration-code", f"{state.pk}:{state.email}:{code}", algorithm="sha256").hexdigest()


def current_code(session, email, *, lock=False):
    """Находит неистёкшую проверку почты из сессии; lock=True блокирует её внутри транзакции."""
    identifier = session.get(SESSION_KEY)
    if not identifier:
        return None
    query = RegistrationCode.objects
    if lock:
        query = query.select_for_update()
    return query.filter(pk=identifier, email=email, expires_at__gt=timezone.now()).first()


def resend_limit_keys(address, email):
    """Создаёт отдельные ключи ограничения для IP и email, не раскрывая их в именах ключей."""
    return ["registration-send:" + hashlib.sha256(value.encode()).hexdigest()
            for value in ("ip:" + address, "email:" + email)]


def resend_wait_seconds(address, email):
    """Возвращает число секунд до разрешённой повторной отправки кода."""
    deadlines = [cache.get(key) for key in resend_limit_keys(address, email)]
    # Совместимость с минутными ограничениями, созданными до обновления кода.
    if any(value is True for value in deadlines):
        return 60
    return max(0, math.ceil(max((value for value in deadlines if value), default=0) - time.time()))


def send_registration_code(session, address, email, *, resend=False):
    """Отправляет код с лимитом повторов; возвращает None при успехе или текст ошибки."""
    state = current_code(session, email)
    if state and not resend and (state.verified or state.attempts < MAX_ATTEMPTS):
        return None
    # Общий cache в production нужен для лимита между процессами и сессиями.
    if resend_wait_seconds(address, email):
        return "Повторно отправить код можно через минуту."
    for key in resend_limit_keys(address, email):
        if not cache.add(key, time.time() + 60, timeout=60):
            return "Повторно отправить код можно через минуту."
    RegistrationCode.objects.filter(expires_at__lte=timezone.now()).delete()
    code = f"{secrets.randbelow(1000000):06d}"
    now = timezone.now()
    state = RegistrationCode(email=email, sent_at=now, expires_at=now + timedelta(seconds=getattr(settings, "EMAIL_CONFIRMATION_MAX_AGE", 1800)))
    state.code_hash = code_digest(state, code)
    state.save()
    # Заменяем предыдущий код этой регистрации, в том числе уже подтверждённый.
    previous_id = session.get(SESSION_KEY)
    if previous_id:
        RegistrationCode.objects.filter(pk=previous_id).delete()
    session.pop(SESSION_KEY, None)
    try:
        sent = send_mail(
            "Код подтверждения — MarketPlace",
            f"Ваш код подтверждения: {code}\n\nКод действует 30 минут. "
            "Если вы не регистрировались, проигнорируйте письмо.",
            None, [email], using="default", fail_silently=False,
        )
        if not sent:
            raise RuntimeError("Email backend returned zero")
    except Exception as error:
        state.delete()
        report_confirmation_error(error)
        return "Не удалось отправить код. Попробуйте через минуту или свяжитесь с нами на странице «Контакты»."
    session[SESSION_KEY] = str(state.pk)
    return None


def verify_registration_code(session, email, code):
    """Проверяет срок и лимит попыток под блокировкой; возвращает None при успехе или ошибку."""
    with transaction.atomic():
        state = current_code(session, email, lock=True)
        if state is None:
            return "Код истёк или не был отправлен. Запросите новый код."
        if state.attempts >= MAX_ATTEMPTS:
            return "Превышено число попыток. Запросите новый код."
        if state.verified:
            return None
        state.attempts += 1
        valid = constant_time_compare(state.code_hash, code_digest(state, code))
        state.verified = valid
        state.save(update_fields=["attempts", "verified"])
        if not valid:
            return "Неверный код. Проверьте шесть цифр из письма."
    return None


def report_confirmation_error(error):
    """Логируем тип ошибки и код SMTP, без адресов, паролей и текста письма."""
    hint = "Проверьте почтовые настройки и доступность SMTP-сервера."
    if isinstance(error, smtplib.SMTPAuthenticationError):
        hint = "SMTP отклонил авторизацию. Проверьте логин и пароль приложения почтового сервиса."
    elif isinstance(error, smtplib.SMTPSenderRefused):
        hint = "SMTP отклонил отправителя. Проверьте DEFAULT_FROM_EMAIL и разрешение отправлять от этого адреса."
    elif isinstance(error, smtplib.SMTPRecipientsRefused):
        hint = "SMTP отклонил получателя. Проверьте адрес и ограничения почтового сервиса."
    elif isinstance(error, ssl.SSLError):
        hint = "Ошибка TLS. Проверьте порт и режим TLS/SSL."
    elif isinstance(error, (TimeoutError, ConnectionError, OSError)):
        hint = "Не удалось подключиться к SMTP. Проверьте адрес сервера, порт и соединение."
    code = getattr(error, "smtp_code", None)
    code = code if isinstance(code, int) else "нет"
    logging.getLogger(__name__).error("Email confirmation failed: %s; SMTP code=%s. %s", type(error).__name__, code, hint)


@transaction.atomic
def complete_registration(session, user, display_name):
    """Завершает регистрацию с уже подтверждённой почтой.

    Получает сессию, несохранённого пользователя с хешированным паролем и имя.
    Под блокировкой проверяет код, сохраняет аккаунт и общий профиль, затем
    удаляет использованное подтверждение. При ошибке изменения откатываются.
    Приветственное письмо отправляется только после успешной фиксации в БД.
    Возвращает созданного пользователя; без подтверждения вызывает ServiceError.
    """
    from common.services import ServiceError
    from ..emails import send_welcome_email

    state = current_code(session, user.email, lock=True)
    if state is None or not state.verified:
        raise ServiceError("Подтвердите почту: введите действующий код из письма.")
    if user.pk:
        raise ValueError("Регистрация создаёт только новый аккаунт.")
    user.email_confirmed = True
    user.is_active = True
    user.save()
    profile = user.profile
    profile.display_name = display_name
    profile.nickname = user.username
    profile.save()
    # Подтверждение расходуется вместе с созданием аккаунта; при откате оно останется в БД.
    state.delete()
    transaction.on_commit(lambda: send_welcome_email(user.email))
    return user
