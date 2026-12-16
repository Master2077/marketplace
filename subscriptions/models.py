from django.conf import settings
from django.db import models


class AuthorSubscription(models.Model):
    """Хранит бесплатную подписку аккаунта на ленту автора без дублей и подписки на себя."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="author_subscriptions")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="subscribers")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        """Задаёт дополнительные настройки модели для Django и базы данных."""
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.UniqueConstraint(fields=["user", "author"], name="unique_author_subscription"),
            models.CheckConstraint(condition=~models.Q(user=models.F("author")), name="subscription_not_self"),
        ]
        verbose_name = "Подписка на автора"
        verbose_name_plural = "Подписки на авторов"
