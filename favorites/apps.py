from django.apps import AppConfig


class FavoritesConfig(AppConfig):
    """Регистрирует приложение в Django и задаёт его название."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "favorites"
    verbose_name = "Избранное"
