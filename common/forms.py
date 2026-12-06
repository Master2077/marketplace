from django import forms


MAX_IMAGE_SIZE = 5 * 1024 * 1024
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
IMAGE_ACCEPT = ".jpg,.jpeg,.png,.webp"


class UploadImageField(forms.ImageField):
    """Общие ограничения загрузки изображений товаров и постов."""

    def to_python(self, data):
        if data is not None and getattr(data, "size", 0) > MAX_IMAGE_SIZE:
            raise forms.ValidationError(
                "Размер изображения не должен превышать 5 МБ.", code="image_too_large",
            )
        image = super().to_python(data)
        if image is not None and image.image.format not in ALLOWED_IMAGE_FORMATS:
            raise forms.ValidationError(
                "Допустимы только изображения JPEG, PNG и WebP.", code="unsupported_image_format",
            )
        return image
