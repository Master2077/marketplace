from django.apps import AppConfig


class BlogConfig(AppConfig):
    """Регистрирует приложение в Django и задаёт его название."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "blog"
    verbose_name = "Блог"
