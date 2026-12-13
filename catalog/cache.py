"""Общие категории, счётчики авторов и ограниченные страницы каталога."""
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db.models import Count, Q, Exists, OuterRef
from common.data_cache import generation, key_for, cached_value, CACHE_ERRORS
from subscriptions.models import AuthorSubscription
from .models import Category, Product

CATEGORY_TTL = 3600
AUTHOR_TTL = 300
CATALOG_TTL = 180


def get_categories():
    """Возвращает общий список ID и названий категорий с кэшем на один час."""
    return cached_value("categories", generation("categories"), "list",
                        lambda: list(Category.objects.values("pk", "name")), CATEGORY_TTL)


def get_author_counts(author_ids, *, version=None):
    """Пакетно получает число активных товаров и подписчиков; считает отсутствующее в кэше."""
    # Убираем повторные ID, чтобы не считать одного автора несколько раз для одной страницы.
    ids = list(dict.fromkeys(author_ids))
    if not ids:
        return {}
    version = version or generation("authors")
    keys = {pk: key_for("authors", version, f"counts:{pk}") for pk in ids}
    try:
        hits = cache.get_many(keys.values()) if version else {}
    except CACHE_ERRORS:
        hits = {}
    result = {pk: hits[key] for pk, key in keys.items() if key in hits}
    missing = [pk for pk in ids if pk not in result]
    if missing:
        products = dict(Product.objects.filter(owner_id__in=missing, is_active=True).order_by()
                        .values("owner_id").annotate(total=Count("pk")).values_list("owner_id", "total"))
        subscribers = dict(AuthorSubscription.objects.filter(author_id__in=missing, user__is_active=True).order_by()
                           .values("author_id").annotate(total=Count("pk")).values_list("author_id", "total"))
        fresh = {pk: {"product_count": products.get(pk, 0), "subscriber_count": subscribers.get(pk, 0)} for pk in missing}
        result.update(fresh)
        if version:
            try:
                cache.set_many({keys[pk]: value for pk, value in fresh.items()}, timeout=AUTHOR_TTL)
            except CACHE_ERRORS:
                pass
    return result


def catalog_page(category, sort, number):
    """Только каталог без поисковой строки; в кэше нет объектов пользователей."""
    version = generation("authors")
    sellers = get_user_model().objects.filter(is_active=True, is_author=True)
    if category:
        sellers = sellers.filter(Exists(Product.objects.filter(owner_id=OuterRef("pk"), is_active=True, category_id=category)))
    total = cached_value("authors", version, f"total:{category}", sellers.count, CATALOG_TTL)
    if sort == "popular":
        sellers = sellers.annotate(subscriber_count=Count("subscribers", filter=Q(subscribers__user__is_active=True)))
        sellers = sellers.order_by("-subscriber_count", "-date_joined", "-pk")
    else:
        sellers = sellers.order_by("-date_joined", "-pk")
    paginator = Paginator(sellers, 30)
    paginator.count = total
    page = paginator.get_page(number)
    ids = cached_value("authors", version, f"page:{category}:{sort}:{page.number}",
                       lambda: list(page.object_list.values_list("pk", flat=True)), CATALOG_TTL)
    authors = get_user_model().objects.filter(pk__in=ids, is_active=True, is_author=True).select_related("seller_profile", "profile")
    by_id = {author.pk: author for author in authors}
    counts = get_author_counts(list(by_id), version=version)
    for pk, author in by_id.items():
        author.product_count = counts[pk]["product_count"]
        author.subscriber_count = counts[pk]["subscriber_count"]
    page.object_list = [by_id[pk] for pk in ids if pk in by_id]
    return page


PRODUCT_LIST_TTL = 60


def home_product_page(number, page_size=20):
    """Возвращает страницу активных товаров, сохраняя в кэше только количество и ID.

    Общий порядок действует 60 секунд. Цена, остаток и связанные профили
    загружаются из БД при каждом вызове. Неверный номер страницы обрабатывается
    так же, как в Paginator.get_page. Для результатов поиска не используется.
    """
    version = generation("product_list")
    products = Product.objects.filter(is_active=True).order_by("-created_at", "-pk")
    total = cached_value("product_list", version, "total", products.count, PRODUCT_LIST_TTL)
    paginator = Paginator(products, page_size)
    paginator.count = total
    page = paginator.get_page(number)
    ids = cached_value("product_list", version, f"page:{page_size}:{page.number}",
                       lambda: list(page.object_list.values_list("pk", flat=True)), PRODUCT_LIST_TTL)
    # Цена, остаток, видимость и связанные профили не берутся из кэша списка.
    current = Product.objects.filter(pk__in=ids, is_active=True).select_related(
        "category", "owner__seller_profile", "owner__profile",
    )
    by_id = {product.pk: product for product in current}
    page.object_list = [by_id[pk] for pk in ids if pk in by_id]
    return page
