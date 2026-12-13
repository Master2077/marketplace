from django.contrib.auth import get_user_model
from .models import AuthorSubscription
from common.services import ServiceError, find_object, require_user


def update_subscription(user, pk, action):
    """Подписывает на доступного автора или отписывает; возвращает состояние и число подписчиков."""
    require_user(user)
    if action not in ("subscribe", "unsubscribe"):
        raise ServiceError("Некорректное действие.")
    if pk == user.pk:
        raise ServiceError("Нельзя подписаться на самого себя.")
    if action == "subscribe":
        author = find_object(get_user_model(), pk=pk, is_active=True, is_author=True)
        AuthorSubscription.objects.get_or_create(user=user, author=author)
    else:
        AuthorSubscription.objects.filter(user=user, author_id=pk).delete()
    count = AuthorSubscription.objects.filter(author_id=pk, user__is_active=True).count()
    return {"subscribed": action == "subscribe", "subscribers_count": count}
