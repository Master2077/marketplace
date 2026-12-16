from django.apps import AppConfig


class UserProfileConfig(AppConfig):
    """Регистрирует приложение в Django и задаёт его название."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "user_profile"
    verbose_name = "Профиль"

    def ready(self):
        """Подключает обработчики сигналов после загрузки моделей приложения."""
        from . import signals  # noqa: F401
