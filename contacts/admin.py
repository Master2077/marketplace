from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum, Subquery, OuterRef, IntegerField
from django.db.models.functions import Coalesce
from django.core.paginator import Paginator

from common.services import ServiceError
from .models import ContactMessage, Mailing, MailingAttempt, MailingMessage, MailingRecipient
from .services import send_mailing
from .models import MailingDashboard, UsersMailing, AuthorsMailing, AdminsMailing, MailingRun
from .admin_views import MailingDashboardView


@admin.register(MailingMessage)
class MailingMessageAdmin(admin.ModelAdmin):
    """Предоставляет стандартное управление темой и телом письма."""

    list_display = ("subject",)
    search_fields = ("subject", "body")
    fields = ("subject", "body")


@admin.register(Mailing)
class MailingAdmin(admin.ModelAdmin):
    """Управляет рассылками, ручным запуском и статистикой писем."""

    list_display = (
        "id",
        "message",
        "audience",
        "first_send_at",
        "ends_at",
        "status",
        "total_attempts",
        "successful_attempts",
        "failed_attempts",
    )
    list_filter = ("status",)
    search_fields = ("message__subject", "recipients__email")
    readonly_fields = (
        "audience", "first_send_at", "ends_at", "status", "total_attempts", "successful_attempts", "failed_attempts",
    )
    autocomplete_fields = ("message",)
    filter_horizontal = ("recipients",)
    list_select_related = ("message",)
    actions = ("send_selected",)
    change_form_template = "admin/contacts/mailing_change.html"

    def change_view(self, request, object_id, form_url="", extra_context=None):
        """Показывает запуски и подробности прямо в карточке обычной или групповой рассылки."""
        obj = self.get_object(request, object_id)
        context = dict(extra_context or {})
        if obj is not None and self.has_view_or_change_permission(request, obj):
            runs = obj.runs.order_by("-started_at", "-pk")
            context["runs_page"] = Paginator(runs, 20).get_page(request.GET.get("runs_page"))
            selected_id = request.GET.get("run", "")
            selected = runs.filter(pk=int(selected_id)).first() if selected_id.isdecimal() else None
            selected = selected or runs.first()
            context["selected_run"] = selected
            if selected is not None:
                context["summary_only"] = selected.audience == Mailing.Audience.USERS
                context["details_query_prefix"] = f"run={selected.pk}&"
                if not context["summary_only"]:
                    context["details_page"] = Paginator(
                        selected.details.order_by("attempted_at", "pk"), 50,
                    ).get_page(request.GET.get("details_page"))
        return super().change_view(request, object_id, form_url, context)

    def get_exclude(self, request, obj=None):
        """Скрывает ручной выбор адресатов у групповой рассылки в общем списке."""
        excluded = super().get_exclude(request, obj)
        if obj is not None and obj.audience != Mailing.Audience.SELECTED:
            return tuple(excluded or ()) + ("recipients",)
        return excluded

    def get_queryset(self, request):
        """Получает статистику без запроса на каждую строку."""
        totals = MailingRun.objects.filter(mailing_id=OuterRef("pk")).order_by().values("mailing_id")
        return super().get_queryset(request).annotate(
            attempt_count=Coalesce(Subquery(
                totals.annotate(value=Sum("succeeded") + Sum("failed")).values("value"),
                output_field=IntegerField(),
            ), 0),
            success_count=Coalesce(Subquery(totals.annotate(value=Sum("succeeded")).values("value")), 0),
            failure_count=Coalesce(Subquery(totals.annotate(value=Sum("failed")).values("value")), 0),
        )

    def has_add_permission(self, request):
        """Создание сразу отправляет письма, поэтому требует обоих разрешений."""
        return super().has_add_permission(request) and self.has_send_permission(request)

    def save_related(self, request, form, formsets, change):
        """Запускает новую рассылку после фиксации записи и выбранных получателей."""
        super().save_related(request, form, formsets, change)
        if not change:
            mailing_id = form.instance.pk
            transaction.on_commit(lambda: self.send_and_report(request, mailing_id))

    def send_and_report(self, request, mailing_id):
        """Отправляет рассылку и показывает итог создания или повторного запуска."""
        try:
            result = send_mailing(user=request.user, mailing_id=mailing_id)
        except (ServiceError, ValidationError) as error:
            self.message_user(request, f"Рассылка №{mailing_id}: {error}", level=messages.ERROR)
        else:
            self.message_user(
                request,
                f"Рассылка №{mailing_id}: успешно — {result['succeeded']}, не успешно — {result['failed']}.",
                level=messages.WARNING if result["failed"] else messages.SUCCESS,
            )

    def get_deleted_objects(self, objs, request):
        """Разрешает каскадное удаление журнала вместе с разрешённым удалением рассылки."""
        deleted_objects, model_count, perms_needed, protected = super().get_deleted_objects(objs, request)
        # Отдельные попытки неизменяемы, но не должны блокировать удаление всей рассылки.
        perms_needed.discard(MailingAttempt._meta.verbose_name)
        perms_needed.discard(MailingRun._meta.verbose_name)
        protected.extend(str(obj) for obj in objs if obj.status == Mailing.Status.STARTED)
        return deleted_objects, model_count, perms_needed, protected

    def has_change_permission(self, request, obj=None):
        """Не позволяет редактировать рассылку во время обработки адресатов."""
        return (obj is None or obj.status != Mailing.Status.STARTED) and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        """Сохраняет активную рассылку до завершения отправки."""
        return (obj is None or obj.status != Mailing.Status.STARTED) and super().has_delete_permission(request, obj)

    def has_send_permission(self, request):
        """Открывает действие отправки только обладателям отдельного права."""
        return request.user.has_perm("contacts.send_mailing")

    @admin.action(
        description="Отправить выбранные рассылки сейчас (повторно — всем получателям)", permissions=["send"]
    )
    def send_selected(self, request, queryset):
        """Вызывает общий сервис отправки и сообщает результат каждого запуска."""
        for mailing_id in queryset.values_list("pk", flat=True):
            self.send_and_report(request, mailing_id)

    @admin.display(description="Всего попыток", ordering="attempt_count")
    def total_attempts(self, obj):
        """Показывает общее число обработанных писем."""
        return getattr(obj, "attempt_count", 0)

    @admin.display(description="Успешно", ordering="success_count")
    def successful_attempts(self, obj):
        """Показывает число принятых почтовым backend писем."""
        return getattr(obj, "success_count", 0)

    @admin.display(description="Не успешно", ordering="failure_count")
    def failed_attempts(self, obj):
        """Показывает число ошибок отправки."""
        return getattr(obj, "failure_count", 0)


@admin.register(MailingAttempt)
class MailingAttemptAdmin(admin.ModelAdmin):
    """Предоставляет журнал результатов без ручного изменения статистики."""

    list_display = ("attempted_at", "mailing", "recipient_email", "status", "server_response")
    list_filter = ("status", "attempted_at", "mailing")
    search_fields = ("recipient_email", "mailing__message__subject", "server_response")
    list_select_related = ("mailing__message",)
    readonly_fields = ("attempted_at", "mailing", "recipient_email", "status", "server_response")

    def has_module_permission(self, request):
        """Скрывает отдельные письма из меню: они доступны внутри истории запуска."""
        return False

    def has_add_permission(self, request):
        """Попытки создаются только сервисом отправки."""
        return False

    def has_change_permission(self, request, obj=None):
        """Не позволяет переписать результат отправленного письма."""
        return False

    def has_delete_permission(self, request, obj=None):
        """Сохраняет журнал до удаления самой рассылки."""
        return False


@admin.register(MailingRecipient)
class MailingRecipientAdmin(admin.ModelAdmin):
    """Позволяет управлять получателями рассылки с обычными правами Django Admin."""

    list_display = ("full_name", "email", "comment")
    list_display_links = ("full_name", "email")
    search_fields = ("full_name", "email", "comment")
    fields = ("email", "full_name", "comment")


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    """Настраивает просмотр полученных обращений в админке."""

    list_display = ("name", "email", "created_at")
    search_fields = ("name", "email", "message")


class GroupMailingAdmin(MailingAdmin):
    """Переиспользует управление рассылкой с фиксированной сервером аудиторией."""

    audience_value = None
    fields = ("message", "audience", "first_send_at", "ends_at", "status",
              "total_attempts", "successful_attempts", "failed_attempts")
    filter_horizontal = ()

    def has_module_permission(self, request):
        """Использует права основной модели вместо отдельных прав прокси."""
        return request.user.has_perm("contacts.view_mailing") or request.user.has_perm("contacts.change_mailing")

    def has_view_permission(self, request, obj=None):
        """Разрешает просмотр обладателям обычных прав рассылки."""
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        """Создание сразу отправляет письма выбранной группе."""
        return request.user.has_perm("contacts.add_mailing") and self.has_send_permission(request)

    def has_change_permission(self, request, obj=None):
        """Проверяет право изменения основной модели."""
        return (obj is None or obj.status != Mailing.Status.STARTED) and request.user.has_perm(
            "contacts.change_mailing"
        )

    def has_delete_permission(self, request, obj=None):
        """Проверяет право удаления основной модели."""
        return (obj is None or obj.status != Mailing.Status.STARTED) and request.user.has_perm(
            "contacts.delete_mailing"
        )

    def get_queryset(self, request):
        """Не позволяет открыть чужую аудиторию подменой ID в адресе."""
        return super().get_queryset(request).filter(audience=self.audience_value)

    def save_model(self, request, obj, form, change):
        """Фиксирует аудиторию на сервере независимо от присланных полей."""
        obj.audience = self.audience_value
        super().save_model(request, obj, form, change)


@admin.register(UsersMailing)
class UsersMailingAdmin(GroupMailingAdmin):
    """Раздел рассылок всем активным пользователям."""
    audience_value = Mailing.Audience.USERS


@admin.register(AuthorsMailing)
class AuthorsMailingAdmin(GroupMailingAdmin):
    """Раздел рассылок активным авторам."""
    audience_value = Mailing.Audience.AUTHORS


@admin.register(AdminsMailing)
class AdminsMailingAdmin(GroupMailingAdmin):
    """Раздел рассылок активным администраторам."""
    audience_value = Mailing.Audience.ADMINS


@admin.register(MailingDashboard)
class MailingDashboardAdmin(admin.ModelAdmin):
    """Добавляет защищённую сводку в меню приложения «Контакты»."""

    def has_module_permission(self, request):
        """Проверяет доступ к статистике рассылок."""
        return request.user.has_perm("contacts.view_mailing") or request.user.has_perm("contacts.change_mailing")

    def has_view_permission(self, request, obj=None):
        """Разрешает просмотр сводки по правам основной модели."""
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        """Сводка не создаёт записей."""
        return False

    def has_change_permission(self, request, obj=None):
        """Сводка не редактирует записи."""
        return False

    def has_delete_permission(self, request, obj=None):
        """Сводка не удаляет записи."""
        return False

    def changelist_view(self, request, extra_context=None):
        """Передаёт отображение сводки общему CBV."""
        return MailingDashboardView.as_view(model_admin=self)(request)


@admin.register(MailingRun)
class MailingRunAdmin(admin.ModelAdmin):
    """Показывает одну строку на запуск и подробности внутри записи."""

    list_display = ("id", "mailing", "audience", "started_at", "finished_at", "total", "succeeded", "failed")
    list_filter = ("audience", "started_at")
    list_select_related = ("mailing__message",)
    search_fields = ("mailing__message__subject",)
    readonly_fields = ("mailing", "audience", "started_at", "finished_at", "total", "succeeded", "failed", "legacy")
    change_form_template = "admin/contacts/mailing_run.html"

    def has_module_permission(self, request):
        """Сохраняет доступ к истории по существующим правам."""
        return self.has_view_permission(request)

    def has_view_permission(self, request, obj=None):
        """Разрешает просмотр обладателям прав рассылок или журнала попыток."""
        return any(request.user.has_perm("contacts." + permission) for permission in (
            "view_mailing", "change_mailing", "view_mailingattempt", "view_mailingrun",
        ))

    def has_add_permission(self, request):
        """История создаётся только сервисом отправки."""
        return False

    def has_change_permission(self, request, obj=None):
        """Запрещает редактирование результатов."""
        return False

    def has_delete_permission(self, request, obj=None):
        """История удаляется только вместе с рассылкой."""
        return False

    def change_view(self, request, object_id, form_url="", extra_context=None):
        """Добавляет страницу подробностей без загрузки всего журнала в память."""
        obj = self.get_object(request, object_id)
        context = dict(extra_context or {})
        if obj is not None and self.has_view_permission(request, obj):
            context["selected_run"] = obj
            context["summary_only"] = obj.audience == Mailing.Audience.USERS
            if not context["summary_only"]:
                context["details_page"] = Paginator(obj.details.order_by("attempted_at", "pk"), 50).get_page(
                    request.GET.get("details_page")
                )
        return super().change_view(request, object_id, form_url, context)
