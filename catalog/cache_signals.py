"""Инвалидация для сайта, admin и обычного ORM save/delete."""
from django.conf import settings
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from common.data_cache import invalidate_after_commit
from subscriptions.models import AuthorSubscription
from .models import Category, Product
from user_profile.models import UserProfile


@receiver(post_save, sender=Category)
@receiver(post_delete, sender=Category)
def categories_changed(sender, using, **kwargs):
    """После изменения категории сбрасывает её список, каталог авторов и HTML товаров."""
    invalidate_after_commit("categories", "authors", "product_pages", using=using)


@receiver(post_save, sender=Product)
@receiver(post_delete, sender=Product)
@receiver(post_save, sender=AuthorSubscription)
@receiver(post_delete, sender=AuthorSubscription)
def author_data_changed(sender, using, **kwargs):
    """Сбрасывает связанные списки и счётчики после изменения товара или подписки."""
    namespaces = ("authors", "product_list", "product_pages") if sender is Product else ("authors",)
    invalidate_after_commit(*namespaces, using=using)


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
@receiver(post_delete, sender=settings.AUTH_USER_MODEL)
def account_changed(sender, using, update_fields=None, **kwargs):
    # Вход обновляет last_login, но не влияет на счётчики и порядок каталога.
    """Обновляет кэш при изменении аккаунта; пропускает обновление только last_login."""
    if update_fields is not None and not {"is_active", "is_author", "date_joined"}.intersection(update_fields):
        return
    invalidate_after_commit("authors", "product_pages", using=using)


@receiver(post_save, sender=UserProfile)
@receiver(post_delete, sender=UserProfile)
def product_author_profile_changed(sender, using, **kwargs):
    # Никнейм, аватар и кадрирование автора входят в HTML товара.
    """Сбрасывает HTML товаров, чтобы показать новый никнейм, аватар и кадрирование автора."""
    invalidate_after_commit("product_pages", using=using)
