from django.db import transaction
from django.db.models import Q
from common.services import ServiceError, find_object, require_user
from ..models import BlogPost, Comment, CommentLike


def add_comment(user, post_id, content):
    """Создаёт комментарий вошедшего пользователя к опубликованному посту из проверенного текста."""
    require_user(user)
    post = find_object(BlogPost, pk=post_id, is_published=True)
    return Comment.objects.create(user=user, post=post, content=content)


def like_comment(user, pk, action):
    """Добавляет или удаляет лайк доступного комментария и возвращает новое количество."""
    require_user(user)
    if action not in ("add", "remove"):
        raise ServiceError("Некорректное действие.")
    comment = find_object(Comment, pk=pk, post__is_published=True, is_deleted=False)
    if action == "add":
        CommentLike.objects.get_or_create(comment=comment, user=user)
    else:
        CommentLike.objects.filter(comment=comment, user=user).delete()
    count = CommentLike.objects.filter(comment=comment).count()
    return count


def reply_to_comment(user, pk, content):
    """Создаёт ответ в существующей ветке, повторно проверяя адресата после блокировки."""
    require_user(user)
    with transaction.atomic():
        target = find_object(Comment, pk=pk, is_deleted=False, post__is_published=True)
        root_id = target.thread_id or target.pk
        root = find_object(Comment.objects.select_for_update(), pk=root_id)
        # Адресат берётся из URL, а не из редактируемого текста или скрытого поля.
        target.refresh_from_db()
        if target.is_deleted:
            raise ServiceError("Этот комментарий уже удалён.", kind="conflict")
        reply = Comment(content=content)
        reply.user = user
        reply.post_id = root.post_id
        reply.thread = root
        reply.reply_to = target
        reply.save()
    return reply


def delete_comment(user, pk):
    """Скрывает текст и удаляет лайки; разрешает действие автору комментария или владельцу поста."""
    require_user(user)
    with transaction.atomic():
        comment = find_object(
            Comment.objects.filter(Q(user=user) | Q(post__author=user)),
            pk=pk, post__is_published=True, is_deleted=False,
        )
        root_id = comment.thread_id or comment.pk
        Comment.objects.select_for_update().get(pk=root_id)
        # Удаляется выбранный текст; ответы других пользователей сохраняются.
        Comment.objects.filter(pk=comment.pk).update(is_deleted=True, content="")
        CommentLike.objects.filter(comment=comment).delete()
    return root_id
