from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import CustomUser


if not CustomUser._meta.swapped:
    @admin.register(CustomUser)
    class CustomUserAdmin(UserAdmin):
        """Добавляет поля проекта к стандартному управлению пользователями Django."""
        fieldsets = UserAdmin.fieldsets + (
            ("Дополнительные данные", {"fields": ("birth_date", "phone_number", "is_author")}),
        )
        add_fieldsets = UserAdmin.add_fieldsets + (
            ("Дополнительные данные", {"fields": ("birth_date", "phone_number", "is_author")}),
        )
