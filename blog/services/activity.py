"""Учёт уникальных просмотров за 24 часа."""
from datetime import timedelta
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from common.services import find_object
from ..models import BlogPost, PostView
from ..notifications import queue_view_notifications


def count_post_view(user, pk, viewer_key):
    # Блокируем пост до завершения учёта: параллельные запросы не
    # смогут одновременно засчитать повторный просмотр в PostgreSQL.
    """Учитывает просмотр не чаще раза в сутки для viewer_key; собственные просмотры автора исключены."""
    with transaction.atomic():
        post = find_object(
            BlogPost.objects.select_for_update(), pk=pk, is_published=True,
        )
        if user.is_authenticated and post.author_id == user.pk:
            return {"counted": False, "views_count": post.views_count}
        now = timezone.now()
        visit, created = PostView.objects.get_or_create(
            post=post, viewer_key=viewer_key, defaults={"last_viewed_at": now},
        )
        counted = created or visit.last_viewed_at <= now - timedelta(hours=24)
        if counted:
            if not created:
                visit.last_viewed_at = now
                visit.save(update_fields=["last_viewed_at"])
            BlogPost.objects.filter(pk=post.pk).update(views_count=F("views_count") + 1)
            post.refresh_from_db(fields=["views_count"])
        queue_view_notifications(post)
    return {"counted": counted, "views_count": post.views_count}
