import json
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from catalog.models import Product
from catalog.media_migration import relocate_file, delete_unused_files, export_catalog_fixture
from catalog.uploads import product_background_path, product_image_path


class Command(BaseCommand):
    """Назначает владельца товарам фикстуры и переносит связанные изображения."""
    help = "Привязать товары из catalog_fixture.json к пользователю, перенести изображения и обновить фикстуру."

    def add_arguments(self, parser):
        """Объявляет обязательный параметр --username с логином существующего пользователя."""
        parser.add_argument("--username", required=True)

    def handle(self, *args, **options):
        """Проверяет владельца, переносит файлы и обновляет фикстуру; очищает копии при ошибке."""
        try:
            owner = get_user_model().objects.get_by_natural_key(options["username"])
        except get_user_model().DoesNotExist as exc:
            raise CommandError("Пользователь не найден. Укажите существующий логин Django.") from exc

        fixture_path = Path(settings.BASE_DIR) / "catalog_fixture.json"
        rows = json.loads(fixture_path.read_text(encoding="utf-8"))
        source_rows = {row["fields"]["sku"]: row["fields"] for row in rows if row["model"] == "catalog.product"}
        copied = []
        obsolete = []
        try:
            with transaction.atomic():
                products = list(Product.objects.select_for_update().filter(sku__in=source_rows))
                if len(products) != len(source_rows):
                    raise CommandError("Не все товары фикстуры найдены в базе. Изменения не выполнены.")
                for product in products:
                    if product.owner_id not in (None, owner.pk):
                        raise CommandError(f"Товар {product.sku} уже принадлежит другому пользователю.")
                    product.owner = owner
                    for field_name, upload_path in (("image", product_image_path), ("background", product_background_path)):
                        relocate_file(
                            product, field_name, upload_path, copied, obsolete,
                            fallback=source_rows[product.sku].get(field_name, ""),
                        )
                    product.save(update_fields=["owner", "image", "background"])
        except Exception:
            for storage, filename in copied:
                storage.delete(filename)
            raise

        export_catalog_fixture(Product.objects.filter(sku__in=source_rows).order_by("pk"))
        delete_unused_files(obsolete)
        self.stdout.write(self.style.SUCCESS(f"Пользователю {owner.get_username()} назначено товаров: {len(products)}. Фикстура обновлена."))
