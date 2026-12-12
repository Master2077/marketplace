from django.contrib.auth import get_user_model
from django.db import transaction
from user_profile.models import RecentSeller

RECENT_SELLERS_LIMIT = 10


def get_recent_sellers(request):
    if request.user.is_authenticated:
        visits = RecentSeller.objects.filter(
            user=request.user, seller__is_active=True, seller__is_author=True,
        ).select_related("seller__seller_profile", "seller__profile")[:RECENT_SELLERS_LIMIT]
        return [visit.seller for visit in visits]
    ids = request.session.get("recent_seller_ids", [])
    authors = get_user_model().objects.filter(pk__in=ids, is_active=True, is_author=True).select_related("seller_profile", "profile")
    by_id = {author.pk: author for author in authors}
    return [by_id[pk] for pk in ids if pk in by_id][:RECENT_SELLERS_LIMIT]


def remember_seller(request, author_id):
    """Хранит историю аккаунта в БД, а историю гостя — в сессии."""
    if request.user.is_authenticated:
        with transaction.atomic():
            # Сериализуем одновременные посещения одного пользователя.
            get_user_model().objects.select_for_update().get(pk=request.user.pk)
            RecentSeller.objects.update_or_create(user=request.user, seller_id=author_id)
            keep = list(RecentSeller.objects.filter(user=request.user).values_list("pk", flat=True)[:RECENT_SELLERS_LIMIT])
            RecentSeller.objects.filter(user=request.user).exclude(pk__in=keep).delete()
        return
    recent = request.session.get("recent_seller_ids", [])
    request.session["recent_seller_ids"] = [author_id] + [
        pk for pk in recent if pk != author_id
    ][:RECENT_SELLERS_LIMIT - 1]
