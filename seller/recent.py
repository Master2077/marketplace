from django.contrib.auth import get_user_model

from .services import RECENT_SELLERS_LIMIT, account_recent_sellers, remember_account_seller


def get_recent_sellers(request):
    """Возвращает историю аккаунта из БД, а для гостя — авторов из его сессии."""
    if request.user.is_authenticated:
        return account_recent_sellers(request.user)
    ids = request.session.get("recent_seller_ids", [])
    authors = get_user_model().objects.filter(pk__in=ids, is_active=True, is_author=True).select_related("seller_profile", "profile")
    by_id = {author.pk: author for author in authors}
    return [by_id[pk] for pk in ids if pk in by_id][:RECENT_SELLERS_LIMIT]


def remember_seller(request, author_id):
    """Хранит историю аккаунта в БД, а историю гостя — в сессии."""
    if request.user.is_authenticated:
        remember_account_seller(request.user, author_id)
        return
    recent = request.session.get("recent_seller_ids", [])
    request.session["recent_seller_ids"] = [author_id] + [
        pk for pk in recent if pk != author_id
    ][:RECENT_SELLERS_LIMIT - 1]
