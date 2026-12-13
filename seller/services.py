"""Общий профиль автора и история посещений аккаунта."""
from django.contrib.auth import get_user_model
from django.db import transaction
from common.services import require_author, require_user
from django.core.exceptions import PermissionDenied
from user_profile.models import RecentSeller
from user_profile.services.profiles import PROFILE_FIELDS, save_profile

RECENT_SELLERS_LIMIT = 10


@transaction.atomic
def save_seller_profile(user, profile, common_profile, data):
    """Сохраняет профиль автора и общие поля пользователя одной транзакцией с проверкой владельца."""
    require_author(user)
    if profile.user_id != user.pk or common_profile.user_id != user.pk:
        raise PermissionDenied
    profile.save()
    for name in PROFILE_FIELDS:
        setattr(common_profile, name, data[name])
    save_profile(user, common_profile)
    return profile


@transaction.atomic
def remember_account_seller(user, author_id):
    """Добавляет посещение в историю аккаунта и оставляет последние десять авторов."""
    require_user(user)
    # Сериализуем одновременные посещения одного пользователя.
    get_user_model().objects.select_for_update().get(pk=user.pk)
    RecentSeller.objects.update_or_create(user=user, seller_id=author_id)
    keep = list(RecentSeller.objects.filter(user=user).values_list("pk", flat=True)[:RECENT_SELLERS_LIMIT])
    RecentSeller.objects.filter(user=user).exclude(pk__in=keep).delete()


def account_recent_sellers(user):
    """Возвращает последние десять доступных авторов из истории вошедшего пользователя."""
    require_user(user)
    visits = RecentSeller.objects.filter(
        user=user, seller__is_active=True, seller__is_author=True,
    ).select_related("seller__seller_profile", "seller__profile")[:RECENT_SELLERS_LIMIT]
    return [visit.seller for visit in visits]
