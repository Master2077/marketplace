from django.apps import AppConfig


class SubscriptionsConfig(AppConfig):
    """Регистрирует приложение в Django и задаёт его название."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "subscriptions"
    verbose_name = "Подписки"
