"""Общие показатели рассылок для административной сводки."""

from django.db.models import Count, Q

from .models import Mailing, MailingReachedRecipient


def mailing_statistics():
    """Считает рассылки и разные адреса с хотя бы одной успешной отправкой."""
    totals = Mailing.objects.aggregate(
        total=Count("pk"),
        active=Count("pk", filter=Q(status=Mailing.Status.STARTED)),
    )
    totals["unique_recipients"] = MailingReachedRecipient.objects.count()
    return totals
