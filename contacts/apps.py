from django.apps import AppConfig


class ContactsConfig(AppConfig):
    """Регистрирует приложение в Django и задаёт его название."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "contacts"
    verbose_name = "Контакты"
