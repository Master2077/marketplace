from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q


class Command(BaseCommand):
    """Настраивает «Админов» для модерации товаров и блокировки аккаунтов без прав рассылок."""
    help = "Настроить группу «Админы»: модерация товаров и блокировка аккаунтов, без рассылок."

    @transaction.atomic
    def handle(self, *args, **options):
        """Сохраняет группу и её участников; не выдаёт is_staff, is_superuser или статус автора."""
        permissions = list(Permission.objects.filter(
            Q(content_type__app_label="catalog", content_type__model="product",
              codename__in=["can_unpublish_product", "delete_product"])
            | Q(content_type__app_label="users", content_type__model="customuser",
                codename__in=["ban_customuser", "view_customuser"])
            | Q(content_type__app_label="users", content_type__model="accountban", codename="view_accountban")
        ))
        if len(permissions) != 5:
            raise CommandError("Сначала выполните python manage.py migrate: права модели ещё не созданы.")
        old_group = Group.objects.select_for_update().filter(name="Модератор продуктов").first()
        group = Group.objects.select_for_update().filter(name="Админы").first()
        if old_group and group:
            raise CommandError(
                "Уже существуют обе группы: «Админы» и «Модератор продуктов». "
                "Изменения отменены: сначала определите, какую группу сохранить."
            )
        if old_group:
            group = old_group
            group.name = "Админы"
            group.save(update_fields=["name"])
        elif group is None:
            group = Group.objects.create(name="Админы")
        # add сохраняет дополнительные права, выданные пользователем через админку.
        group.permissions.add(*permissions)
        mailing_permissions = Permission.objects.filter(
            content_type__app_label="contacts", content_type__model="mailing",
            codename__in=["view_mailing", "send_mailing"],
        )
        group.permissions.remove(*mailing_permissions)
        self.stdout.write(self.style.SUCCESS(
            "Группа «Админы» настроена: модерация товаров и блокировка аккаунтов; права рассылок убраны."
        ))
