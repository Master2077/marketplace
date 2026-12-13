from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower, Trim


class CustomUser(AbstractUser):
    """Расширяет стандартного пользователя датой рождения, телефоном и отдельным статусом автора."""
    email_confirmed = models.BooleanField("Почта подтверждена", default=True)
    is_author = models.BooleanField("Автор", default=False)
    birth_date = models.DateField("Дата рождения", blank=True, null=True)
    phone_number = models.CharField("Номер телефона", max_length=20, blank=True)

    class Meta(AbstractUser.Meta):
        """Задаёт дополнительные настройки модели для Django и базы данных."""
        db_table = "auth_user"
        swappable = "AUTH_USER_MODEL"
        constraints = [
            models.UniqueConstraint(
                Lower(Trim("email")), condition=~models.Q(email=""),
                name="unique_user_email_ci",
                violation_error_message="Аккаунт с этой электронной почтой уже существует.",
            ),
        ]
