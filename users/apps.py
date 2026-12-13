from django.apps import AppConfig


class UsersConfig(AppConfig):
    """Регистрирует приложение в Django и задаёт его название."""
    default_auto_field = "django.db.models.AutoField"
    name = "users"
    verbose_name = "Пользователи"
