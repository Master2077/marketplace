"""Ошибки сценариев приложения, не зависящие от HTTP."""
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied


class ServiceError(Exception):
    """Ошибка бизнес-сценария с причиной, которую контроллер преобразует в HTTP-ответ."""
    def __init__(self, message, *, kind="invalid"):
        """Сохраняет понятный текст ошибки и её тип отдельно от HTTP-кода."""
        super().__init__(message)
        self.kind = kind


def find_object(model_or_queryset, **lookup):
    """Находит одну запись или сообщает сервису, что объект не существует."""
    query = getattr(model_or_queryset, "objects", model_or_queryset)
    try:
        return query.get(**lookup)
    except ObjectDoesNotExist as error:
        raise ServiceError("Объект не найден.", kind="not_found") from error


def require_user(user):
    """Запрещает выполнение действия без входа в аккаунт."""
    if not user.is_authenticated:
        raise PermissionDenied("Войдите в аккаунт.")


def require_author(user):
    """Дополнительно требует статус автора; права администратора его не заменяют."""
    require_user(user)
    if not user.is_author:
        raise PermissionDenied("Доступно только авторам.")
