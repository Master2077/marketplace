from django.apps import AppConfig


class HomeConfig(AppConfig):
    """Регистрирует приложение в Django и задаёт его название."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "home"
    verbose_name = "Главная"
