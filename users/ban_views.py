"""Общая форма блокировки для профилей и Django Admin."""

from uuid import uuid4

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core import signing
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.generic import TemplateView, View

from common.services import ServiceError
from .ban_forms import AccountBanForm
from .ban_services import active_ban, can_ban, ban_account, unban_account


@method_decorator(never_cache, name="dispatch")
class AccountBanView(LoginRequiredMixin, TemplateView):
    """Валидирует форму и требует отдельное подписанное подтверждение перед блокировкой."""

    template_name = "users/ban_page.html"
    admin_site = None

    def dispatch(self, request, *args, **kwargs):
        """Проверяет доступ к выбранному аккаунту до показа формы."""
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        self.target = get_object_or_404(get_user_model().objects.select_related("profile"), pk=kwargs["pk"])
        if not can_ban(request.user, self.target):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        """Подготавливает одну форму для страницы админки и модального окна профиля."""
        context = super().get_context_data(**kwargs)
        if self.admin_site:
            context.update(self.admin_site.each_context(self.request))
        context.update(
            target=self.target, action_url=self.request.path, title="Блокировка аккаунта",
            base_template="admin/base_site.html" if self.admin_site else "base.html",
            return_url=self.return_url(),
        )
        context.setdefault("form", AccountBanForm())
        return context

    def return_url(self):
        """Возвращает безопасный адрес списка или профиля без перехода назад к POST."""
        if self.admin_site:
            return reverse("admin:users_customuser_changelist")
        return reverse("author_detail" if self.target.is_author else "public_profile", args=[self.target.pk])

    def load_confirmation(self, token):
        """Проверяет срок подписи и привязку действия к текущему модератору и цели."""
        payload = signing.loads(token, salt="account-ban", max_age=300)
        if payload["actor"] != self.request.user.pk or payload["target"] != self.target.pk:
            raise signing.BadSignature
        return payload

    def get(self, request, *args, **kwargs):
        """Показывает форму или сохранённое подтверждение после перенаправления POST → GET."""
        step = request.GET.get("step")
        if step:
            token = request.session.get("account_ban_confirmation", {}).get(step, "")
            try:
                payload = self.load_confirmation(token)
            except (signing.BadSignature, KeyError, TypeError):
                return self.render_to_response(self.get_context_data(
                    error="Подтверждение истекло. Заполните форму снова.",
                ), status=400)
            return self.render_to_response(self.get_context_data(
                form=AccountBanForm(payload["data"]), confirmation=token,
            ))
        ban = active_ban(self.target)
        if ban:
            token = signing.dumps({
                "actor": request.user.pk, "target": self.target.pk, "action": "unban", "ban_id": ban.pk,
            }, salt="account-ban")
            return self.render_to_response(self.get_context_data(unban=True, confirmation=token, ban=ban))
        return super().get(request, *args, **kwargs)

    def completed(self, unbanned=False):
        """AJAX получает результат в окне; обычная форма всегда завершается перенаправлением."""
        if self.request.headers.get("Accept") == "application/json":
            return self.render_to_response(self.get_context_data(done=True, unbanned=unbanned))
        messages.success(self.request, "Бан снят." if unbanned else "Аккаунт заблокирован.")
        return redirect(self.return_url())

    def render_to_response(self, context, **response_kwargs):
        """Возвращает фрагмент для окна или полноценную страницу без JavaScript."""
        if self.request.headers.get("Accept") == "application/json":
            html = render_to_string("users/includes/ban_form.html", context, request=self.request)
            return JsonResponse({"html": html}, **response_kwargs)
        return super().render_to_response(context, **response_kwargs)

    def post(self, request, *args, **kwargs):
        """Подтверждение связывает срок, причину, модератора и цель на пять минут."""
        if request.POST.get("confirm_ban") == "yes":
            try:
                payload = self.load_confirmation(request.POST.get("confirmation", ""))
            except (signing.BadSignature, KeyError, TypeError):
                return self.render_to_response(
                    self.get_context_data(error="Подтверждение истекло. Заполните форму снова."), status=400,
                )
            try:
                if payload.get("action") == "unban":
                    unban_account(request.user, self.target.pk, payload["ban_id"])
                    return self.completed(unbanned=True)
                # Только пояснение редактируется на втором шаге; срок и категория подписаны.
                data = {**payload["data"], "explanation": request.POST.get(
                    "explanation", payload["data"].get("explanation", ""),
                )}
                form = AccountBanForm(data)
                if not form.is_valid():
                    return self.render_to_response(self.get_context_data(
                        form=form, confirmation=request.POST["confirmation"],
                    ), status=400)
                ban_account(request.user, self.target.pk, form.cleaned_data)
            except ServiceError as error:
                return self.render_to_response(self.get_context_data(error=str(error)), status=400)
            return self.completed()
        form = AccountBanForm(request.POST)
        if not form.is_valid():
            return self.render_to_response(self.get_context_data(form=form), status=400)
        token = signing.dumps(
            {"actor": request.user.pk, "target": self.target.pk, "data": form.cleaned_data}, salt="account-ban",
        )
        if request.headers.get("Accept") != "application/json":
            step = uuid4().hex
            # Данные причины остаются в серверной сессии, а не в URL или истории браузера.
            request.session["account_ban_confirmation"] = {step: token}
            return redirect(f"{request.path}?step={step}")
        return self.render_to_response(self.get_context_data(form=form, confirmation=token))


@method_decorator(never_cache, name="dispatch")
class BanStatusView(View):
    """Сообщает браузеру только о блокировке текущего аккаунта."""

    def get(self, request):
        """Позволяет открытой странице заметить бан и автоматическое истечение срока."""
        ban = getattr(request, "active_account_ban", None)
        return JsonResponse({"blocked": ban is not None, "home": reverse("home")})
