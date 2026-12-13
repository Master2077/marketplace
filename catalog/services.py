"""Сохранение и модерация товаров. Данные проходят ProductForm до вызова."""
from uuid import uuid4
from django.core.exceptions import PermissionDenied
from django.utils.text import slugify
from django.utils import timezone
from common.services import require_author
from .models import Product


def ensure_product_slug(product):
    """Создаёт адрес товара с уникальным суффиксом, если адрес ещё не задан."""
    if not product.slug:
        prefix = slugify(product.name)[:220] or "product"
        product.slug = f"{prefix}-{uuid4().hex}"
    return product


def save_product(user, product):
    """Сохраняет проверенный формой товар; при редактировании защищает владельца и slug."""
    require_author(user)
    if product.pk:
        original = Product.objects.get(pk=product.pk)
        if original.owner_id != user.pk:
            raise PermissionDenied
        product.owner_id = original.owner_id
        product.slug = original.slug
    else:
        product.owner = user
    ensure_product_slug(product)
    product.save()
    return product


def is_product_owner(user, product):
    """Проверяет, что пользователь вошёл, имеет статус автора и владеет товаром."""
    return user.is_authenticated and user.is_author and product.owner_id == user.pk


def set_product_visibility(user, product, active):
    """Меняет видимость; модератор чужого товара может только снять публикацию."""
    owned = is_product_owner(user, product)
    if not owned and (active or not user.has_perm("catalog.can_unpublish_product")):
        raise PermissionDenied("Это право разрешает только отменять публикацию товара.")
    product.is_active = active
    product.save(update_fields=["is_active", "updated_at"])


def delete_product(user, product):
    """Удаляет товар после проверки владельца-автора или права удаления."""
    if not is_product_owner(user, product) and not user.has_perm("catalog.delete_product"):
        raise PermissionDenied
    product.delete()


def unpublish_products(user, products):
    """Массово скрывает товары с проверкой права и сбросом связанного кэша."""
    if not user.has_perm("catalog.can_unpublish_product"):
        raise PermissionDenied
    count = products.filter(is_active=True).update(is_active=False, updated_at=timezone.now())
    if count:
        # QuerySet.update не вызывает post_save.
        from common.data_cache import invalidate_after_commit
        invalidate_after_commit("authors", "product_list", "product_pages", using=products.db)
    return count
