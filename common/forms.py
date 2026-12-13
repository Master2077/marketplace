from django import forms


MAX_IMAGE_SIZE = 5 * 1024 * 1024
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
IMAGE_ACCEPT = ".jpg,.jpeg,.png,.webp"


class RestrictedImageField(forms.ImageField):
    """Проверяет реальный формат изображения, включая переименованные файлы."""

    def to_python(self, data):
        """Проверяет содержимое файла и разрешает только поддерживаемые форматы изображений."""
        image = super().to_python(data)
        if image is not None and image.image.format not in ALLOWED_IMAGE_FORMATS:
            raise forms.ValidationError(
                "Файл распознан как %(format)s. Допустимы JPG/JPEG, PNG и WebP. "
                "Сохраните изображение в одном из этих форматов: простая смена расширения не меняет формат файла.",
                code="unsupported_image_format",
                params={"format": image.image.format or "неизвестный формат"},
            )
        return image


class UploadImageField(RestrictedImageField):
    """Общие ограничения загрузки изображений товаров и постов."""

    def to_python(self, data):
        """Отклоняет файлы больше 5 МБ до проверки формата изображения."""
        if data is not None and getattr(data, "size", 0) > MAX_IMAGE_SIZE:
            raise forms.ValidationError(
                "Размер изображения не должен превышать 5 МБ.", code="image_too_large",
            )
        return super().to_python(data)
