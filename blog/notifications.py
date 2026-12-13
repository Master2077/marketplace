import logging

from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from .models import PostMilestoneNotification

logger = logging.getLogger(__name__)

# Следующие пороги (1000, 10000 и т. д.) добавляются сюда.
VIEW_MILESTONES = (100,)


def queue_view_notifications(post):
    """Вызывается внутри транзакции учёта просмотра."""
    for milestone in VIEW_MILESTONES:
        if post.views_count < milestone:
            continue
        notification, _ = PostMilestoneNotification.objects.get_or_create(post=post, milestone=milestone)
        if notification.sent_at is None:
            transaction.on_commit(lambda pk=notification.pk: send_view_notification(pk))


def send_view_notification(notification_id):
    """Отправляет ещё не отправленное письмо о просмотрах; при ошибке оставляет возможность повтора."""
    try:
        with transaction.atomic():
            notification = PostMilestoneNotification.objects.select_for_update().filter(pk=notification_id).first()
            if notification is None or notification.sent_at is not None:
                return
            post = notification.post
            email = post.author.email.strip()
            if not email or not post.is_published:
                return
            title = post.title or "Пост без заголовка"
            sent = send_mail(
                subject=f"Ваш пост набрал {notification.milestone} просмотров!",
                message=f"Поздравляем! Ваш пост {title} набрал {notification.milestone} просмотров!",
                from_email=None,
                recipient_list=[email],
                using="default",
            )
            if sent:
                notification.sent_at = timezone.now()
                notification.save(update_fields=["sent_at"])
    except Exception:
        # Ошибка почты не должна отменять просмотр. Незавершённое
        # уведомление будет повторно обработано при следующем запросе просмотра.
        logger.warning("Не удалось отправить уведомление о просмотрах, id=%s", notification_id)
