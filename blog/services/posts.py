from django.core.exceptions import PermissionDenied
from django.db import transaction
from common.services import require_author
from ..models import BlogPost


@transaction.atomic
def save_post(user, post):
    """Создаёт пост автора или сохраняет его собственный черновик под блокировкой записи."""
    require_author(user)
    if post.pk:
        # Проверяем сохранённое состояние: другой запрос мог уже опубликовать этот черновик.
        original = BlogPost.objects.select_for_update().get(pk=post.pk)
        if original.author_id != user.pk or original.is_published:
            raise PermissionDenied("Изменять можно только свой черновик.")
    post.author = user
    post.save()
    return post


def delete_post(user, post):
    """Удаляет пост только после проверки, что его владелец выполняет действие."""
    require_author(user)
    if post.author_id != user.pk:
        raise PermissionDenied
    post.delete()
