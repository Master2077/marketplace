from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from catalog.media_migration import relocate_file, delete_unused_files, export_catalog_fixture
from catalog.models import Product
from catalog.uploads import product_image_path, product_background_path
from seller.models import SellerProfile, avatar_upload_path, cover_upload_path


class Command(BaseCommand):
    """Переносит существующие медиафайлы в структуру папок с ID."""
    help = "Перенести изображения товаров и аватары в папки с ID и обновить фикстуру каталога."

    def handle(self, *args, **options):
        """Обновляет пути и фикстуру, удаляя старые файлы только после успешного переноса."""
        copied, obsolete = [], []
        try:
            with transaction.atomic():
                products = list(Product.objects.select_for_update().order_by("pk"))
                for product in products:
                    if not product.owner_id and (product.image or product.background):
                        raise CommandError(f"У товара {product.pk} нет автора. Сначала назначьте владельца.")
                    relocate_file(product, "image", product_image_path, copied, obsolete)
                    relocate_file(product, "background", product_background_path, copied, obsolete)
                    product.save(update_fields=["image", "background"])
                profiles = list(SellerProfile.objects.select_for_update().order_by("pk"))
                for profile in profiles:
                    relocate_file(profile, "avatar", avatar_upload_path, copied, obsolete)
                    relocate_file(profile, "cover", cover_upload_path, copied, obsolete)
                    profile.save(update_fields=["avatar", "cover"])
        except Exception:
            for storage, name in copied:
                storage.delete(name)
            raise

        # Старые файлы удаляем только после обновления БД и фикстуры.
        export_catalog_fixture(Product.objects.order_by("pk"))
        delete_unused_files(obsolete)
        self.stdout.write(self.style.SUCCESS(
            f"Готово: товаров {len(products)}, профилей {len(profiles)}. Пути используют ID; фикстура обновлена."
        ))
