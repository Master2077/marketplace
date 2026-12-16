from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import UserProfile


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_profile(sender, instance, created, raw=False, using="default", **kwargs):
    """Создаёт общий профиль после появления нового пользователя."""
    if created and not raw:
        UserProfile.objects.using(using).get_or_create(
            user=instance, defaults={"nickname": instance.username, "display_name": instance.get_full_name() or instance.username},
        )
