from django import template
from favorites.models import FavoriteProduct, FavoritePost

register = template.Library()


@register.inclusion_tag("favorites/includes/heart.html", takes_context=True)
def favorite_heart(context, item, kind):
    """Рисует сердце и один раз за запрос загружает ID избранного текущего аккаунта."""
    request = context["request"]
    cache = getattr(request, "_favorite_ids", None)
    if cache is None:
        cache = {"product": set(), "post": set()}
        if request.user.is_authenticated:
            cache["product"] = set(FavoriteProduct.objects.filter(user=request.user).values_list("product_id", flat=True))
            cache["post"] = set(FavoritePost.objects.filter(user=request.user).values_list("post_id", flat=True))
        request._favorite_ids = cache
    return {"item": item, "kind": kind, "saved": item.pk in cache[kind],
            "favorites_page": context.get("favorites_page", False), "request": request,
            "csrf_token": context.get("csrf_token")}
