"""HTTP-граница восстановления доступа из окна входа."""

from django import forms
from django.contrib.auth import login
from django.http import JsonResponse
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters

from common.services import ServiceError
from .services import recovery


@method_decorator(never_cache, name="dispatch")
@method_decorator(sensitive_post_parameters("new_password1", "new_password2", "code"), name="dispatch")
class RecoveryView(View):
    """Принимает защищённые CSRF POST; идентификатор проверки берёт только из сессии."""

    def post(self, request):
        """Обрабатывает отправку, подтверждение и завершение необязательной смены пароля."""
        action = request.POST.get("action")
        identifier = request.session.get(recovery.SESSION_KEY)
        try:
            if action == "send":
                try:
                    email = forms.EmailField().clean(request.POST.get("email", "")).lower()
                except forms.ValidationError:
                    raise ServiceError("Введите корректный email.")
                identifier = recovery.send_code(email, request.META.get("REMOTE_ADDR", ""), identifier)
                request.session[recovery.SESSION_KEY] = identifier
                return JsonResponse({"step": "code", "resend_wait": 60})
            if action == "verify":
                code = request.POST.get("code", "")
                if not recovery.verify_code(identifier, code):
                    raise ServiceError("Код неверен, истёк или исчерпаны 5 попыток. Запросите новый код.")
                return JsonResponse({"step": "password"})
            if action in {"finish", "skip"}:
                user, errors = recovery.complete_recovery(identifier, request.POST, skip=action == "skip")
                if errors:
                    return JsonResponse({"errors": errors}, status=400)
                request.session.pop(recovery.SESSION_KEY, None)
                login(request, user, backend="django.contrib.auth.backends.ModelBackend")
                return JsonResponse({"redirect_url": reverse("user_profile")})
            raise ServiceError("Неизвестное действие.")
        except ServiceError as error:
            return JsonResponse({"error": str(error)}, status=400)
