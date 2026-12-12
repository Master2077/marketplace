from django import forms
from django.contrib import admin
from django.db import models
from common.forms import RestrictedImageField, IMAGE_ACCEPT
from .models import Product, Category

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'name')


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    formfield_overrides = {
        models.ImageField: {
            "form_class": RestrictedImageField,
            "widget": forms.ClearableFileInput(attrs={"accept": IMAGE_ACCEPT}),
        },
    }

    list_display = ('id', 'name', 'price', 'category', 'image', 'owner')
    list_filter = ('category',)
    search_fields = ('name', 'description')

    def save_model(self, request, obj, form, change):
        if not obj.owner_id:
            obj.owner = request.user
        super().save_model(request, obj, form, change)
