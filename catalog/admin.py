from django import forms
from django.contrib import admin
from django.db import models
from django.utils import timezone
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
    actions = ["unpublish_products"]

    def has_view_permission(self, request, obj=None):
        return (super().has_view_permission(request, obj)
                or request.user.has_perm("catalog.can_unpublish_product")
                or request.user.has_perm("catalog.delete_product"))

    def has_unpublish_permission(self, request):
        return request.user.has_perm("catalog.can_unpublish_product")

    @admin.action(description="Снять выбранные товары с публикации", permissions=["unpublish"])
    def unpublish_products(self, request, queryset):
        count = queryset.filter(is_active=True).update(is_active=False, updated_at=timezone.now())
        self.message_user(request, f"Снято с публикации товаров: {count}.")

    def save_model(self, request, obj, form, change):
        if not obj.owner_id:
            obj.owner = request.user
        super().save_model(request, obj, form, change)
