"""Публичный просмотр общей информации профиля."""

from django.contrib.auth import get_user_model
from django.views.generic import DetailView


class PublicProfileView(DetailView):
    """Показывает публичные поля активного аккаунта без доступа к его кабинету."""

    template_name = "user_profile/public_profile.html"
    context_object_name = "profile_user"
    http_method_names = ["get", "head", "options"]

    def get_queryset(self):
        """Исключает отключённые аккаунты и загружает общий профиль одним запросом."""
        return get_user_model().objects.filter(is_active=True).select_related("profile")
