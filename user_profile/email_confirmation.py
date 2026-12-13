"""Адаптер сессии и адреса HTTP к сервису регистрации."""
from .services import registration
from .services.registration import SESSION_KEY, MAX_ATTEMPTS, code_digest, report_confirmation_error


def current_code(request, email, *, lock=False):
    """Находит неистёкшую проверку почты из сессии; lock=True блокирует её внутри транзакции."""
    return registration.current_code(request.session, email, lock=lock)


def resend_limit_keys(request, email):
    """Создаёт отдельные ключи ограничения для IP и email, не раскрывая их в именах ключей."""
    return registration.resend_limit_keys(request.META.get("REMOTE_ADDR", ""), email)


def resend_wait_seconds(request, email):
    """Возвращает число секунд до разрешённой повторной отправки кода."""
    return registration.resend_wait_seconds(request.META.get("REMOTE_ADDR", ""), email)


def send_registration_code(request, email, *, resend=False):
    """Отправляет код с лимитом повторов; возвращает None при успехе или текст ошибки."""
    return registration.send_registration_code(request.session, request.META.get("REMOTE_ADDR", ""), email, resend=resend)


def verify_registration_code(request, email, code):
    """Проверяет срок и лимит попыток под блокировкой; возвращает None при успехе или ошибку."""
    return registration.verify_registration_code(request.session, email, code)
