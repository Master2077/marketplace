from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.urls import path, reverse
from django.utils.html import format_html
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone

from .models import CustomUser, AccountBan
from .ban_services import active_ban
from .ban_views import AccountBanView


if not CustomUser._meta.swapped:
    @admin.register(CustomUser)
    class CustomUserAdmin(UserAdmin):
        """Добавляет поля проекта к стандартному управлению пользователями Django."""
        fieldsets = UserAdmin.fieldsets + (
            ("Дополнительные данные", {"fields": ("birth_date", "phone_number", "is_author")}),
        )
        add_fieldsets = UserAdmin.add_fieldsets + (
            ("Дополнительные данные", {"fields": ("birth_date", "phone_number", "is_author")}),
        )

        def get_queryset(self, request):
            """Загружает наличие бана для всего списка одним SQL-запросом."""
            now = timezone.now()
            bans = AccountBan.objects.filter(
                user_id=OuterRef("pk"), starts_at__lte=now, revoked_at__isnull=True,
            ).filter(
                Q(ends_at__isnull=True) | Q(ends_at__gt=now),
            )
            return super().get_queryset(request).annotate(has_active_ban=Exists(bans))

        def get_urls(self):
            """Подключает общую форму блокировки под защитой Django Admin."""
            return [path(
                "<int:pk>/ban/", self.admin_site.admin_view(AccountBanView.as_view(admin_site=self.admin_site)),
                name="users_customuser_ban",
            )] + super().get_urls()

        def get_list_display(self, request):
            """Добавляет ссылку с проверкой прав текущего модератора, без хранения request в ModelAdmin."""
            actor = request.user
            allowed = actor.is_active and actor.has_perm("users.ban_customuser") and not active_ban(actor)

            @admin.display(description="Блокировка")
            def moderation_link(obj):
                """Отображает состояние или разрешённое действие для конкретного пользователя."""
                if allowed and actor.pk != obj.pk and (not obj.is_superuser or actor.is_superuser):
                    return format_html(
                        '<a href="{}">{}</a>', reverse("admin:users_customuser_ban", args=[obj.pk]),
                        "Снять бан" if obj.has_active_ban else "Забанить аккаунт",
                    )
                return "Заблокирован" if obj.has_active_ban else "—"
            return UserAdmin.list_display + (moderation_link,)


@admin.register(AccountBan)
class AccountBanAdmin(admin.ModelAdmin):
    """Показывает неизменяемую историю блокировок и результат почтового уведомления."""

    list_display = ("user", "moderator", "starts_at", "ends_at", "reason", "revoked_at", "revoked_by")
    list_select_related = ("user", "moderator", "revoked_by")
    readonly_fields = (
        "user", "moderator", "starts_at", "ends_at", "duration_label", "reason", "explanation", "notification_sent_at",
        "revoked_at", "revoked_by",
    )

    def has_add_permission(self, request):
        """Блокировки создаются только через подтверждение и общий сервис."""
        return False

    def has_change_permission(self, request, obj=None):
        """Запрещает обход правил через прямое редактирование модели."""
        return False

    def has_delete_permission(self, request, obj=None):
        """Не позволяет удалить блокировку в обход её срока."""
        return False
