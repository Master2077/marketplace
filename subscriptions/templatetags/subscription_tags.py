from django import template
from subscriptions.models import AuthorSubscription

register = template.Library()


@register.inclusion_tag("subscriptions/includes/button.html", takes_context=True)
def subscription_button(context, author):
    request = context["request"]
    subscribed = request.user.is_authenticated and AuthorSubscription.objects.filter(user=request.user, author=author).exists()
    return {"author": author, "request": request, "subscribed": subscribed, "csrf_token": context.get("csrf_token")}


@register.simple_tag
def subscriber_count(author):
    return AuthorSubscription.objects.filter(author=author, user__is_active=True).count()
