from catalog.cache import get_author_counts
from django import template
from subscriptions.models import AuthorSubscription

register = template.Library()


@register.inclusion_tag("subscriptions/includes/button.html", takes_context=True)
def subscription_button(context, author):
    """Показывает кнопку с персональным состоянием подписки текущего пользователя."""
    request = context["request"]
    subscribed = request.user.is_authenticated and AuthorSubscription.objects.filter(user=request.user, author=author).exists()
    return {"author": author, "request": request, "subscribed": subscribed, "csrf_token": context.get("csrf_token")}


@register.simple_tag
def subscriber_count(author):
    """Возвращает общий счётчик активных подписчиков автора через кэш."""
    return get_author_counts([author.pk])[author.pk]["subscriber_count"]
