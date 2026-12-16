"""Ограничение всех страниц и изменяющих запросов заблокированного аккаунта."""

from django.http import JsonResponse, HttpResponseRedirect
from django.urls import reverse
from django.utils.cache import add_never_cache_headers
from django.utils.deprecation import MiddlewareMixin

from .ban_services import active_ban


class AccountBanMiddleware(MiddlewareMixin):
    """Сохраняет вход для уведомления, разрешая только главную, обращение и выход."""

    def process_view(self, request, view_func, view_args, view_kwargs):
        """Проверяет актуальный срок до выполнения контроллера, включая Django Admin и AJAX."""
        ban = active_ban(request.user)
        request.active_account_ban = ban
        if not ban:
            return None
        name = request.resolver_match.view_name
        if name in {"contacts", "logout", "admin:logout", "account_ban_status"}:
            return None
        if name == "home" and request.method in {"GET", "HEAD"}:
            request.show_account_ban = True
            return None
        if request.method not in {"GET", "HEAD"} or request.headers.get("Accept") == "application/json":
            return JsonResponse({"error": "Аккаунт заблокирован.", "redirect_url": reverse("home")}, status=403)
        return HttpResponseRedirect(reverse("home"))

    def process_response(self, request, response):
        """Не позволяет кэшировать страницы и перенаправления заблокированного аккаунта."""
        if getattr(request, "active_account_ban", None):
            add_never_cache_headers(response)
        return response
