"""Страницы административной сводки рассылок."""

from django.core.exceptions import PermissionDenied
from django.views.generic import TemplateView

from .queries import mailing_statistics


class MailingDashboardView(TemplateView):
    """Показывает общую статистику только сотрудникам с правом просмотра."""

    template_name = "admin/contacts/mailing_dashboard.html"
    model_admin = None

    def dispatch(self, request, *args, **kwargs):
        """Проверяет права до выполнения запросов статистики."""
        if not self.model_admin.has_view_permission(request):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        """Добавляет оформление админки и показатели без персональных адресов."""
        context = super().get_context_data(**kwargs)
        context.update(self.model_admin.admin_site.each_context(self.request))
        context.update(title="Главная страница рассылок", stats=mailing_statistics())
        return context
