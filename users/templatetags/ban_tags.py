"""Общие элементы модерации на публичных профилях."""

from django import template

from users.ban_services import can_ban, active_ban

register = template.Library()


@register.inclusion_tag("users/includes/ban_controls.html", takes_context=True)
def account_ban_controls(context, target):
    """Показывает меню только модератору, которому разрешено блокировать эту цель."""
    request = context["request"]
    allowed = bool(target and can_ban(request.user, target))
    return {"target": target, "allowed": allowed, "already_banned": active_ban(target) if allowed else None}
