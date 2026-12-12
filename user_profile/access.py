from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied


class AuthorRequiredMixin(LoginRequiredMixin):
    login_url = "login"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.is_author:
            raise PermissionDenied("Доступно только авторам после одобрения заявки.")
        return super().dispatch(request, *args, **kwargs)
