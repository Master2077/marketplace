from django.conf import settings
from django.db import models


class FavoriteProduct(models.Model):
    """Хранит добавление конкретного товара в избранное конкретного аккаунта."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    product = models.ForeignKey("catalog.Product", on_delete=models.CASCADE, related_name="favorites")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        """Задаёт дополнительные настройки модели для Django и базы данных."""
        ordering = ["-created_at", "-pk"]
        constraints = [models.UniqueConstraint(fields=["user", "product"], name="unique_favorite_product")]


class FavoritePost(models.Model):
    """Хранит понравившийся пост; эта же запись служит лайком поста."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    post = models.ForeignKey("blog.BlogPost", on_delete=models.CASCADE, related_name="favorites")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        """Задаёт дополнительные настройки модели для Django и базы данных."""
        ordering = ["-created_at", "-pk"]
        constraints = [models.UniqueConstraint(fields=["user", "post"], name="unique_favorite_post")]
