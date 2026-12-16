from django.apps import AppConfig


class CatalogConfig(AppConfig):
    """Регистрирует приложение в Django и задаёт его название."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "catalog"
    verbose_name = "Каталог"

    def ready(self):
        """Подключает обработчики сигналов после загрузки моделей приложения."""
        from . import cache_signals  # noqa: F401
