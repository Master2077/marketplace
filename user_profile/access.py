from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied


class AuthorRequiredMixin(LoginRequiredMixin):
    """Требует входа и статуса автора, не приравнивая его к правам администратора."""
    login_url = "login"

    def dispatch(self, request, *args, **kwargs):
        """Отклоняет вошедшего пользователя без статуса автора; гостя направляет на вход."""
        if request.user.is_authenticated and not request.user.is_author:
            raise PermissionDenied("Доступно только авторам после одобрения заявки.")
        return super().dispatch(request, *args, **kwargs)
