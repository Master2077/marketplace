from django.core.exceptions import PermissionDenied
from common.services import require_user

PROFILE_FIELDS = ("display_name", "nickname", "description", "avatar", "avatar_x", "avatar_y", "avatar_zoom")


def save_profile(user, profile):
    """Сохраняет общий профиль только для вошедшего пользователя, которому он принадлежит."""
    require_user(user)
    if profile.user_id != user.pk:
        raise PermissionDenied
    profile.save()
    return profile
