from django.contrib import admin

from .models import ContactMessage


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    """Настраивает просмотр полученных обращений в админке."""
    list_display = ("name", "email", "created_at")
    search_fields = ("name", "email", "message")
