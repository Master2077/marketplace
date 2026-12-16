from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from seller.models import avatar_upload_path
import uuid


class UserProfile(models.Model):
    """Хранит общие имя, никнейм, описание и аватар для обычной и авторской страниц."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    display_name = models.CharField("Имя", max_length=150)
    nickname = models.CharField("Никнейм", max_length=150)
    description = models.TextField("О себе", blank=True)
    avatar = models.ImageField("Аватар", upload_to=avatar_upload_path, max_length=500, blank=True)
    avatar_x = models.FloatField("По горизонтали", default=50, validators=[MinValueValidator(0), MaxValueValidator(100)])
    avatar_y = models.FloatField("По вертикали", default=50, validators=[MinValueValidator(0), MaxValueValidator(100)])
    avatar_zoom = models.FloatField("Масштаб", default=1, validators=[MinValueValidator(1), MaxValueValidator(3)])

    @property
    def avatar_url(self):
        """Возвращает ссылку на аватар или изображение по умолчанию."""
        return self.avatar.url if self.avatar else "/static/images/default_avatar.svg"

    def __str__(self):
        """Возвращает читаемое обозначение записи для админки и списков."""
        return self.nickname


class RecentSeller(models.Model):
    """Хранит последнее посещение автора отдельно для каждого аккаунта."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="recent_seller_visits")
    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="recent_visitors")
    visited_at = models.DateTimeField(auto_now=True)

    class Meta:
        """Задаёт дополнительные настройки модели для Django и базы данных."""
        ordering = ["-visited_at", "-pk"]
        constraints = [models.UniqueConstraint(fields=["user", "seller"], name="unique_recent_seller")]


class EmailConfirmation(models.Model):
    """Сохраняет данные прежнего подтверждения по ссылке для совместимости со старой базой."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    nonce = models.CharField(max_length=64)
    last_sent_at = models.DateTimeField(null=True, blank=True)


class RegistrationCode(models.Model):
    """Временное подтверждение почты, не создающее аккаунт пользователя."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField()
    code_hash = models.CharField(max_length=64)
    sent_at = models.DateTimeField()
    expires_at = models.DateTimeField(db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    verified = models.BooleanField(default=False)


class RecoveryCode(models.Model):
    """Одноразовое подтверждение восстановления, привязанное к сессии и паролю аккаунта."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.CASCADE)
    email = models.EmailField()
    code_hash = models.CharField(max_length=64)
    password_stamp = models.CharField(max_length=64)
    expires_at = models.DateTimeField(db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    verified = models.BooleanField(default=False)
