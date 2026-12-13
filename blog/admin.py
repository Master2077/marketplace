from django import forms
from django.contrib import admin
from django.db import models
from common.forms import RestrictedImageField, IMAGE_ACCEPT

from .models import BlogPost


@admin.register(BlogPost)
class BlogPostAdmin(admin.ModelAdmin):
    """Настраивает просмотр и фильтрацию постов в админке Django."""
    formfield_overrides = {
        models.ImageField: {
            "form_class": RestrictedImageField,
            "widget": forms.ClearableFileInput(attrs={"accept": IMAGE_ACCEPT}),
        },
    }

    list_display = ("id", "title", "author", "is_published", "created_at", "views_count")
    list_filter = ("is_published", "created_at")
    search_fields = ("title", "content", "author__username", "author__profile__nickname")
    readonly_fields = ("created_at", "views_count")
