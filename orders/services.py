"""Корзина аккаунта: остатки, изменения и расчёт итогов."""
from django.contrib.auth import get_user_model
from django.db import transaction
from catalog.models import Product
from common.services import ServiceError, find_object, require_user
from decimal import Decimal
from .models import CartItem


def product_available(product):
    """Проверяет публикацию, доступность автора и положительный остаток товара."""
    return bool(product.is_active and product.owner_id and product.owner.is_active and product.owner.is_author and product.stock > 0)


def cart_context(user):
    """Группирует корзину по авторам и считает суммы только выбранных доступных позиций через Decimal."""
    items = CartItem.objects.filter(user=user).select_related("product__owner__profile", "product__category") if user.is_authenticated else []
    groups = {}
    total = Decimal("0")
    count = selected_count = 0
    for item in items:
        product = item.product
        item.available = product_available(product) and item.quantity <= product.stock
        item.is_selected = item.selected and item.available
        item.total = product.price * item.quantity
        group = groups.setdefault(product.owner_id, {"author": product.owner, "items": [], "total": Decimal("0"), "selected": False})
        group["items"].append(item)
        count += item.quantity
        if item.is_selected:
            group["total"] += item.total
            group["selected"] = True
            total += item.total
            selected_count += item.quantity
    return {"cart_groups": list(groups.values()), "cart_count": count,
            "cart_sellers": len(groups), "selected_count": selected_count,
            "selected_sellers": sum(group["selected"] for group in groups.values()), "cart_total": total}


def add_to_cart(user, pk):
    """Добавляет товар в корзину аккаунта и возвращает новое количество.

    Блокировка пользователя упорядочивает его одновременные запросы.
    Доступность товара и остаток проверяются по БД; при нарушении условий
    вызывается ServiceError. Добавление не резервирует остаток и не создаёт заказ.
    """
    require_user(user)
    with transaction.atomic():
        # Блокируем пользователя: это работает даже тогда, когда его корзина пока пуста.
        get_user_model().objects.select_for_update().get(pk=user.pk)
        product = find_object(Product.objects.select_related("owner"), pk=pk)
        if not product_available(product):
            raise ServiceError("Товар сейчас недоступен для добавления в корзину.")
        item = CartItem.objects.filter(user=user, product=product).first()
        quantity = item.quantity + 1 if item else 1
        if quantity > product.stock:
            raise ServiceError("Нельзя добавить больше товаров, чем есть в наличии.")
        if item:
            item.quantity, item.selected = quantity, True
            item.save(update_fields=["quantity", "selected"])
        else:
            CartItem.objects.create(user=user, product=product)
    return quantity


def update_cart_item(user, pk, action, selected=None):
    """Меняет только позицию своей корзины: количество, выбор или удаление с проверкой доступности."""
    require_user(user)
    with transaction.atomic():
        # Блокируем пользователя: это работает даже тогда, когда его корзина пока пуста.
        get_user_model().objects.select_for_update().get(pk=user.pk)
        item = find_object(CartItem.objects.select_related("product__owner"), pk=pk, user=user)
        if action == "remove":
            item.delete()
        elif action in ("increase", "decrease"):
            quantity = item.quantity + (1 if action == "increase" else -1)
            if quantity < 1:
                raise ServiceError("Количество не может быть меньше одного.")
            if action == "increase" and (not product_available(item.product) or quantity > item.product.stock):
                raise ServiceError("Товар недоступен или превышен остаток на складе.")
            item.quantity = quantity
            item.save(update_fields=["quantity"])
        elif action == "select" and selected in ("true", "false"):
            selected = selected == "true"
            if selected and (not product_available(item.product) or item.quantity > item.product.stock):
                raise ServiceError("Товар недоступен в указанном количестве.")
            item.selected = selected
            item.save(update_fields=["selected"])
        else:
            raise ServiceError("Некорректное действие с корзиной.")
