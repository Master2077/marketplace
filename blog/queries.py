from django.db.models import Count, Exists, OuterRef, Prefetch, Subquery, IntegerField, Value, Q
from django.db.models.functions import Coalesce
from favorites.models import FavoritePost
from .models import Comment, CommentLike


def comments_with_likes(user):
    """Добавляет к комментариям счётчики ответов, лайков и признак лайка текущего пользователя."""
    liked = CommentLike.objects.filter(comment_id=OuterRef("pk"), user_id=user.pk) if user.is_authenticated else CommentLike.objects.none()
    return Comment.objects.select_related("user__profile", "reply_to__user__profile").annotate(
        likes_count=Count("likes", distinct=True), is_liked=Exists(liked),
        replies_count=Count("replies", filter=Q(replies__is_deleted=False), distinct=True),
    )


def posts_with_activity(queryset, user):
    """Загружает счётчики и лучший комментарий для ленты без отдельного запроса на каждый пост."""
    # Отдельные подзапросы не дают лайкам и комментариям умножать друг друга при объединении таблиц.
    likes = FavoritePost.objects.filter(post_id=OuterRef("pk")).order_by().values("post_id").annotate(total=Count("pk")).values("total")
    comments = Comment.objects.filter(post_id=OuterRef("pk"), is_deleted=False).order_by().values("post_id").annotate(total=Count("pk")).values("total")
    featured = comments_with_likes(user).filter(thread__isnull=True, is_deleted=False).order_by("-likes_count", "-created_at", "-pk")[:1]
    return queryset.annotate(
        total_likes=Coalesce(Subquery(likes, output_field=IntegerField()), Value(0)),
        total_comments=Coalesce(Subquery(comments, output_field=IntegerField()), Value(0)),
    ).prefetch_related(Prefetch("comments", queryset=featured, to_attr="featured_comments"))
