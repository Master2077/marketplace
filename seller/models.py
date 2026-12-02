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
    if not instance.user_id:
        raise ValueError("Перед загрузкой аватара укажите пользователя.")
    filename = PurePosixPath(filename.replace("\\", "/")).name
    return f"authors/{instance.user_id}/profile/{filename}"


def cover_upload_path(instance, filename):
    if not instance.user_id:
        raise ValueError("Перед загрузкой обложки укажите пользователя.")
    filename = PurePosixPath(filename.replace("\\", "/")).name
    return f"authors/{instance.user_id}/profile/cover/{filename}"


class SellerProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="seller_profile")
    display_name = models.CharField("Имя", max_length=150)
    nickname = models.CharField("Никнейм", max_length=150)
    description = models.TextField("О себе", blank=True)
    avatar = models.ImageField("Аватар", upload_to=avatar_upload_path, max_length=500, blank=True)
    cover = models.FileField("Обложка", upload_to=cover_upload_path, max_length=500, blank=True)
    cover_kind = models.CharField(max_length=5, choices=[("image", "Изображение"), ("video", "Видео")], blank=True, editable=False)
    avatar_x = models.FloatField("По горизонтали", default=50, validators=[MinValueValidator(0), MaxValueValidator(100)])
    avatar_y = models.FloatField("По вертикали", default=50, validators=[MinValueValidator(0), MaxValueValidator(100)])
    avatar_zoom = models.FloatField("Масштаб", default=1, validators=[MinValueValidator(1), MaxValueValidator(3)])
    youtube = models.URLField("YouTube", blank=True)
    telegram = models.URLField("Telegram", blank=True)
    twitch = models.URLField("Twitch", blank=True)
    vk = models.URLField("VK", blank=True)

    @property
    def avatar_url(self):
        if self.avatar:
            return self.avatar.url
        return "https://images.unsplash.com/photo-1500648767791-00dcc994a43e?auto=format&fit=crop&w=400&q=85"

    @property
    def social_links(self):
        return [
            {"label": label, "symbol": symbol, "url": getattr(self, field)}
            for field, label, symbol, _ in SOCIAL_NETWORKS if getattr(self, field)
        ]

    def __str__(self):
        return self.nickname
