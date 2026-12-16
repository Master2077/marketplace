from pathlib import PurePosixPath

def product_file_path(instance, filename, kind):
    """Строит путь по ID автора и товара, оставляя от входного пути только имя файла."""
    if not instance.owner_id:
        raise ValueError("Перед загрузкой изображения укажите автора товара.")
    if not instance.pk:
        raise ValueError("Перед загрузкой изображения сохраните товар, чтобы получить ID.")
    filename = PurePosixPath(filename.replace("\\", "/")).name
    return f"authors/{instance.owner_id}/products/{instance.pk}/{kind}/{filename}"


def product_image_path(instance, filename):
    """Возвращает путь фотографии в папке конкретного товара."""
    return product_file_path(instance, filename, "images")


def product_background_path(instance, filename):
    """Возвращает путь фона страницы в папке конкретного товара."""
    return product_file_path(instance, filename, "backgrounds")
