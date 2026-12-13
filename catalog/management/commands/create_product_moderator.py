from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction


class Command(BaseCommand):
    """Создаёт или обновляет группу модераторов продуктов с двумя заданными правами."""
    help = "Создать группу «Модератор продуктов» с правами снятия с публикации и удаления товаров."

    @transaction.atomic
    def handle(self, *args, **options):
        """Назначает группе снятие публикации и удаление товаров без автоматического добавления пользователей."""
        permissions = list(Permission.objects.filter(
            content_type__app_label="catalog", content_type__model="product",
            codename__in=["can_unpublish_product", "delete_product"],
        ))
        if len(permissions) != 2:
            raise CommandError("Сначала выполните python manage.py migrate: права модели ещё не созданы.")
        group, _ = Group.objects.get_or_create(name="Модератор продуктов")
        group.permissions.set(permissions)
        self.stdout.write(self.style.SUCCESS("Группа «Модератор продуктов» настроена (2 права)."))
