from pathlib import PurePosixPath

from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator


SOCIAL_NETWORKS = (
    ("youtube", "YouTube", "▶", ("youtube.com", "youtu.be")),
    ("telegram", "Telegram", "➤", ("t.me", "telegram.me")),
    ("twitch", "Twitch", "T", ("twitch.tv",)),
    ("vk", "VK", "ᴠ", ("vk.com", "vk.ru")),
)


def avatar_upload_path(instance, filename):
    """Возвращает путь аватара по ID пользователя, независимый от его логина."""
    if not instance.user_id:
        raise ValueError("Перед загрузкой аватара укажите пользователя.")
    filename = PurePosixPath(filename.replace("\\", "/")).name
    return f"authors/{instance.user_id}/profile/{filename}"


def cover_upload_path(instance, filename):
    """Возвращает путь обложки по ID пользователя, удаляя каталоги из имени файла."""
    if not instance.user_id:
        raise ValueError("Перед загрузкой обложки укажите пользователя.")
    filename = PurePosixPath(filename.replace("\\", "/")).name
    return f"authors/{instance.user_id}/profile/cover/{filename}"


class SellerProfile(models.Model):
    """Хранит обложку и соцсети автора; общие данные читает из UserProfile."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="seller_profile")
    cover = models.FileField("Обложка", upload_to=cover_upload_path, max_length=500, blank=True)
    cover_kind = models.CharField(max_length=5, choices=[("image", "Изображение"), ("video", "Видео")], blank=True, editable=False)
    youtube = models.URLField("YouTube", blank=True)
    telegram = models.URLField("Telegram", blank=True)
    twitch = models.URLField("Twitch", blank=True)
    vk = models.URLField("VK", blank=True)

    @property
    def description(self):
        """Возвращает описание из общего профиля без дублирования в модели автора."""
        return self.user.profile.description

    @property
    def display_name(self):
        """Возвращает имя из общего профиля пользователя."""
        return self.user.profile.display_name

    @property
    def nickname(self):
        """Возвращает никнейм из общего профиля пользователя."""
        return self.user.profile.nickname

    @property
    def avatar(self):
        """Возвращает общий файл аватара пользователя."""
        return self.user.profile.avatar

    @property
    def avatar_x(self):
        """Возвращает горизонтальное положение общего аватара."""
        return self.user.profile.avatar_x

    @property
    def avatar_y(self):
        """Возвращает вертикальное положение общего аватара."""
        return self.user.profile.avatar_y

    @property
    def avatar_zoom(self):
        """Возвращает масштаб общего аватара."""
        return self.user.profile.avatar_zoom

    @property
    def avatar_url(self):
        """Возвращает ссылку на аватар или изображение по умолчанию."""
        return self.user.profile.avatar_url

    @property
    def social_links(self):
        """Готовит кнопки только для тех социальных сетей, ссылки на которые заполнены."""
        return [
            {"label": label, "symbol": symbol, "url": getattr(self, field)}
            for field, label, symbol, _ in SOCIAL_NETWORKS if getattr(self, field)
        ]

    def __str__(self):
        """Возвращает читаемое обозначение записи для админки и списков."""
        return self.nickname
