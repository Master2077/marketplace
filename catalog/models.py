from django.db import models, router, transaction
from django.db.models import PROTECT
from django.core.validators import MinValueValidator, MaxValueValidator
from django.conf import settings

from .uploads import product_image_path, product_background_path


class Category(models.Model):
    """Хранит название и описание категории товаров."""
    name = models.CharField("Категория", max_length=30, unique=True)
    description = models.TextField("Описание")

    class Meta:
        """Задаёт дополнительные настройки модели для Django и базы данных."""
        verbose_name = "Категория"
        verbose_name_plural = "Категории"
        ordering = ["name"]
        db_table = "category"

    def __str__(self):
        """Возвращает читаемое обозначение записи для админки и списков."""
        return self.name



class Product(models.Model):
    """Хранит товар, его владельца, цену, остаток, изображения и статус публикации."""
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="products",
        verbose_name="Автор", null=True, blank=True,
    )
    name = models.CharField("Название", max_length=255)
    price = models.DecimalField("Цена", max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    description = models.TextField("Описание")
    image = models.ImageField("Картинка", upload_to=product_image_path, max_length=500)
    background = models.ImageField("Фон страницы товара", upload_to=product_background_path, max_length=500, blank=True)
    image_x = models.FloatField("По горизонтали", default=50, validators=[MinValueValidator(0), MaxValueValidator(100)])
    image_y = models.FloatField("По вертикали", default=50, validators=[MinValueValidator(0), MaxValueValidator(100)])
    image_zoom = models.FloatField("Масштаб", default=1, validators=[MinValueValidator(1), MaxValueValidator(3)])
    stock = models.PositiveIntegerField("Количество", default=0)
    created_at = models.DateTimeField("Дата публикации", auto_now_add=True)
    updated_at = models.DateTimeField("Изменено", auto_now=True)
    is_active = models.BooleanField("Активен", default=True)
    slug = models.SlugField("URL", max_length=255, unique=True)
    sku = models.CharField("Артикул", max_length=50, unique=True)
    old_price = models.DecimalField(
        "Старая цена", max_digits=10, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)]
    )
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products", verbose_name="Категория")

    def save(self, *args, **kwargs):
        # Сначала получаем ID; только затем ImageField записывает новые файлы.
        """Сначала получает ID нового товара, затем сохраняет файлы в папку с этим ID."""
        files = {name: getattr(self, name) for name in ("image", "background")}
        pending = {name: field.name for name, field in files.items() if field and not field._committed}
        if not self._state.adding or not pending:
            return super().save(*args, **kwargs)
        database = kwargs.get("using") or router.db_for_write(type(self), instance=self)
        original_pk = self.pk
        try:
            with transaction.atomic(using=database):
                for name in files:
                    setattr(self, name, "")
                super().save(*args, **kwargs)
                for name, field in files.items():
                    setattr(self, name, field)
                super().save(using=database, update_fields=list(files))
        except Exception:
            for name, field in files.items():
                current = getattr(self, name)
                if name in pending and current._committed and current.name:
                    current.storage.delete(current.name)
                if name in pending:
                    field.name = pending[name]
                    field._committed = False
                setattr(self, name, field)
            self.pk = original_pk
            self._state.adding = True
            raise

    class Meta:
        """Задаёт дополнительные настройки модели для Django и базы данных."""
        verbose_name = "Товар"
        verbose_name_plural = "Товары"
        ordering = ["-price"]
        db_table = "products"
        permissions = [("can_unpublish_product", "Может отменять публикацию продукта")]

    def __str__(self):
        """Возвращает читаемое обозначение записи для админки и списков."""
        return self.name
