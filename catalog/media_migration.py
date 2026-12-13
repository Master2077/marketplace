from pathlib import Path

from django.conf import settings
from django.core import serializers
from django.core.management.base import CommandError


def relocate_file(instance, field_name, upload_path, copied, obsolete, fallback=""):
    """Копирует файл по новому пути и собирает списки для очистки или отката переноса."""
    field = getattr(instance, field_name)
    old_name = field.name
    if not old_name:
        return
    storage = field.storage
    source = old_name if storage.exists(old_name) else fallback
    if not source or not storage.exists(source):
        raise CommandError(f"Не найден файл {field_name} записи {instance.pk}: {old_name}")
    target = upload_path(instance, Path(source).name)
    if source != target:
        with storage.open(source, "rb") as original:
            if storage.exists(target):
                with storage.open(target, "rb") as existing:
                    if original.read() != existing.read():
                        raise CommandError(f"В целевой папке уже есть другой файл: {target}")
            else:
                target = storage.save(target, original)
                copied.append((storage, target))
    setattr(instance, field_name, target)
    if old_name != target:
        obsolete.append((storage, old_name))


def delete_unused_files(obsolete):
    """Удаляет старые файлы, если проверяемые модели больше на них не ссылаются."""
    from catalog.models import Product
    from seller.models import SellerProfile

    for storage, filename in obsolete:
        if not (
            Product.objects.filter(image=filename).exists()
            or Product.objects.filter(background=filename).exists()
            or SellerProfile.objects.filter(avatar=filename).exists()
            or SellerProfile.objects.filter(cover=filename).exists()
        ):
            storage.delete(filename)


def export_catalog_fixture(products):
    """Записывает категории и товары в фикстуру через временный файл."""
    from catalog.models import Category

    # Числовые внешние ключи больше не зависят от логина пользователя.
    data = serializers.serialize(
        "json", list(Category.objects.order_by("pk")) + list(products),
        indent=2, ensure_ascii=False,
    )
    destination = Path(settings.BASE_DIR) / "catalog_fixture.json"
    temporary = destination.with_suffix(".json.tmp")
    temporary.write_text(data + "\n", encoding="utf-8")
    temporary.replace(destination)
