"""Преобразование ошибок сервисов на границе HTTP."""
from functools import wraps
from django.http import Http404, JsonResponse
from .services import ServiceError


def service_errors(view):
    """Переводит ошибки сервисов в понятные HTTP-ответы контроллера."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        """Выполняет контроллер и преобразует ошибку сценария в JSON или ошибку 404."""
        try:
            return view(*args, **kwargs)
        except ServiceError as error:
            if error.kind == "not_found":
                raise Http404(str(error)) from error
            status = {"conflict": 409, "unknown_kind": 404}.get(error.kind, 400)
            return JsonResponse({"error": str(error)}, status=status)
    return wrapped
