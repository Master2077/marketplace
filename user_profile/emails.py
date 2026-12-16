import logging

from django.core.mail import send_mail


def send_welcome_email(email):
    """Сбой приветственного письма не отменяет успешную регистрацию."""
    try:
        sent = send_mail(
            "Добро пожаловать в MarketPlace!",
            "Добро пожаловать! Очень рады что вы с нами!",
            None,
            [email],
            using="default",
            fail_silently=False,
        )
        if not sent:
            raise RuntimeError("Email backend returned zero")
    except Exception as error:
        # Не записываем в журнал адрес получателя и содержимое исключения.
        logging.getLogger(__name__).error(
            "Welcome email failed: %s", type(error).__name__,
        )
