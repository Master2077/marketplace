from catalog.models import Product
from blog.models import BlogPost
from .models import FavoriteProduct, FavoritePost
from common.services import ServiceError, find_object, require_user


def update_favorite(user, kind, pk, action):
    """Добавляет доступный объект или удаляет избранное аккаунта; для поста возвращает число лайков."""
    require_user(user)
    if action not in ("add", "remove"):
        raise ServiceError("Некорректное действие.")
    if kind == "product":
        model, target, field, visible = FavoriteProduct, Product, "product", {"is_active": True}
    elif kind == "post":
        model, target, field, visible = FavoritePost, BlogPost, "post", {"is_published": True}
    else:
        raise ServiceError("Неизвестный тип избранного.", kind="unknown_kind")
    lookup = {"user": user, field + "_id": pk}
    if action == "add":
        find_object(target, pk=pk, **visible)
        model.objects.get_or_create(**lookup)
    else:
        model.objects.filter(**lookup).delete()
    result = {"saved": action == "add"}
    if kind == "post":
        count = FavoritePost.objects.filter(post_id=pk).count()
        result["likes_count"] = count
    return result
