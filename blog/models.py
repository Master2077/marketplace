from pathlib import PurePosixPath
from uuid import uuid4

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxLengthValidator
from django.db import models, router
from django.utils import timezone


def post_preview_path(instance, filename):
    """Создаёт уникальное имя превью в папке блога конкретного автора."""
    if not instance.author_id:
        raise ValueError("Перед загрузкой превью укажите автора записи.")
    extension = PurePosixPath(filename.replace("\\", "/")).suffix.lower()
    return f"authors/{instance.author_id}/blog/previews/{uuid4().hex}{extension}"


class BlogPost(models.Model):
    """Хранит содержание поста, автора, публикацию, дату и число просмотров."""
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="blog_posts", verbose_name="Автор",
    )
    title = models.CharField("Заголовок", max_length=255)
    content = models.TextField("Содержимое", max_length=5000, validators=[MaxLengthValidator(5000)], blank=True)
    preview = models.ImageField("Превью", upload_to=post_preview_path, max_length=500, blank=True)
    created_at = models.DateTimeField("Дата создания", auto_now_add=True)
    is_published = models.BooleanField("Опубликовано", default=False)
    views_count = models.PositiveBigIntegerField("Количество просмотров", default=0)

    class Meta:
        """Задаёт дополнительные настройки модели для Django и базы данных."""
        ordering = ["-created_at", "-pk"]
        verbose_name = "Запись блога"
        verbose_name_plural = "Записи блога"

    def save(self, *args, **kwargs):
        """При публикации бывшего черновика обновляет дату, чтобы пост появился в начале ленты."""
        update_fields = kwargs.get("update_fields")
        publishing = self.is_published and (update_fields is None or "is_published" in update_fields)
        if not self._state.adding and publishing:
            database = kwargs.get("using") or router.db_for_write(type(self), instance=self)
            was_draft = type(self).objects.using(database).filter(pk=self.pk, is_published=False).exists()
            if was_draft:
                # В ленте показываем дату публикации бывшего черновика.
                self.created_at = timezone.now()
                if update_fields is not None:
                    kwargs["update_fields"] = set(update_fields) | {"created_at"}
        return super().save(*args, **kwargs)

    def clean(self):
        """Запрещает публикацию записи без заголовка, текста и изображения одновременно."""
        super().clean()
        if self.is_published and not (self.title.strip() or self.content.strip() or self.preview):
            raise ValidationError("Для публикации добавьте хотя бы заголовок, текст или изображение.")

    def __str__(self):
        """Возвращает читаемое обозначение записи для админки и списков."""
        return self.title or "Пост без заголовка"


class PostView(models.Model):
    """Запоминает последний засчитанный просмотр поста конкретным посетителем."""
    post = models.ForeignKey(BlogPost, on_delete=models.CASCADE, related_name="visitor_views")
    viewer_key = models.CharField(max_length=80)
    last_viewed_at = models.DateTimeField()

    class Meta:
        """Задаёт дополнительные настройки модели для Django и базы данных."""
        constraints = [
            models.UniqueConstraint(fields=["post", "viewer_key"], name="unique_post_viewer"),
        ]


class PostMilestoneNotification(models.Model):
    """Хранит факт отправки письма для отдельного поста и порога просмотров."""
    post = models.ForeignKey(BlogPost, on_delete=models.CASCADE, related_name="milestone_notifications")
    milestone = models.PositiveBigIntegerField()
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        """Задаёт дополнительные настройки модели для Django и базы данных."""
        constraints = [
            models.UniqueConstraint(fields=["post", "milestone"], name="unique_post_milestone"),
        ]


class Comment(models.Model):
    """Хранит комментарий или ответ, адресата, корневую ветку и признак удаления."""
    post = models.ForeignKey(BlogPost, on_delete=models.CASCADE, related_name="comments")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blog_comments")
    content = models.TextField("Комментарий", max_length=1000, validators=[MaxLengthValidator(1000)])
    thread = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE, related_name="replies")
    reply_to = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="addressed_replies")
    is_deleted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        """Задаёт дополнительные настройки модели для Django и базы данных."""
        ordering = ["-created_at", "-pk"]
        verbose_name = "Комментарий"
        verbose_name_plural = "Комментарии"


class CommentLike(models.Model):
    """Связывает пользователя с понравившимся комментарием без повторных лайков."""
    comment = models.ForeignKey(Comment, on_delete=models.CASCADE, related_name="likes")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    class Meta:
        """Задаёт дополнительные настройки модели для Django и базы данных."""
        constraints = [models.UniqueConstraint(fields=["comment", "user"], name="unique_comment_like")]
