from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator


class CartItem(models.Model):
    """Хранит товар, количество и выбор в корзине аккаунта; это ещё не оформленный заказ."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cart_items")
    product = models.ForeignKey("catalog.Product", on_delete=models.CASCADE, related_name="cart_items")
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    selected = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        """Задаёт дополнительные настройки модели для Django и базы данных."""
        ordering = ["created_at", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["user", "product"], name="unique_cart_product"),
            models.CheckConstraint(condition=models.Q(quantity__gte=1), name="cart_quantity_positive"),
        ]
