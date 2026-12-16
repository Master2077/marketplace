from django.apps import AppConfig


class SellerConfig(AppConfig):
    """Регистрирует приложение в Django и задаёт его название."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "seller"
    verbose_name = "Страница автора"
