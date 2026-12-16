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
        permissions = [("ban_customuser", "Может блокировать аккаунты")]
        constraints = [
            models.UniqueConstraint(
                Lower(Trim("email")), condition=~models.Q(email=""),
                name="unique_user_email_ci",
                violation_error_message="Аккаунт с этой электронной почтой уже существует.",
            ),
        ]


class AccountBan(models.Model):
    """Хранит срок, причину и инициатора блокировки без отключения самого аккаунта."""

    class Reason(models.TextChoices):
        """Предлагает согласованные причины блокировки."""
        CASINO = "casino", "Реклама казино"
        DRUGS = "drugs", "Реклама наркотиков"
        PORNOGRAPHY = "pornography", "Порнография"
        COPYRIGHT = "copyright", "Нарушение авторских прав"
        FRAUD = "fraud", "Мошенничество"
        HATRED = "hatred", "Разжигание чувств ненависти"
        UNSPORTING = "unsporting", "Неспортивное поведение"
        OTHER = "other", "Другое"

    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="account_bans", verbose_name="Аккаунт")
    moderator = models.ForeignKey(
        CustomUser, on_delete=models.SET_NULL, null=True, related_name="issued_bans", verbose_name="Заблокировал",
    )
    starts_at = models.DateTimeField("Начало")
    ends_at = models.DateTimeField("Окончание", null=True, blank=True)
    duration_label = models.CharField("Срок", max_length=100)
    reason = models.CharField("Причина", max_length=20, choices=Reason.choices)
    explanation = models.TextField("Уточнение причины", blank=True, max_length=1000)
    notification_sent_at = models.DateTimeField("Письмо принято почтовым backend", null=True, blank=True)
    revoked_at = models.DateTimeField("Блокировка снята", null=True, blank=True)
    revoked_by = models.ForeignKey(
        CustomUser, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="revoked_bans", verbose_name="Снял блокировку",
    )

    class Meta:
        """Упорядочивает историю и ускоряет проверку срока аккаунта."""
        ordering = ["-starts_at", "-pk"]
        verbose_name = "Блокировка аккаунта"
        verbose_name_plural = "Блокировки аккаунтов"
        indexes = [models.Index(fields=["user", "ends_at"])]
        constraints = [models.CheckConstraint(
            condition=models.Q(ends_at__isnull=True) | models.Q(ends_at__gt=models.F("starts_at")),
            name="account_ban_valid_period",
        )]

    @property
    def reason_text(self):
        """Возвращает понятную причину с уточнением для варианта «Другое»."""
        return f"{self.get_reason_display()}: {self.explanation}" if self.explanation else self.get_reason_display()
