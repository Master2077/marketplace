from .services import ensure_product_slug

from django import forms
from common.forms import UploadImageField, IMAGE_ACCEPT

from .models import Product
from .validators import validate_product_text


class ProductForm(forms.ModelForm):
    """Проверяет данные товара и изображения; владелец и slug не вводятся пользователем."""
    class Meta:
        """Задаёт модель, редактируемые поля и элементы формы."""
        model = Product
        field_classes = {"image": UploadImageField, "background": UploadImageField}
        help_texts = {name: "JPEG, PNG или WebP, не более 5 МБ." for name in ("image", "background")}
        fields = ["name", "category", "description", "price", "old_price", "stock", "sku", "image", "background", "is_active"]
        labels = {"image": "Изображение товара", "background": "Фон страницы товара", "is_active": "Отображать товар"}
        widgets = {
            "description": forms.Textarea(attrs={"rows": 6}),
            "image": forms.FileInput(attrs={"accept": IMAGE_ACCEPT}),
            "background": forms.FileInput(attrs={"accept": IMAGE_ACCEPT}),
        }

    def __init__(self, *args, **kwargs):
        """Настраивает обязательное фото, проверку запрещённых слов и оформление полей."""
        super().__init__(*args, **kwargs)
        self.fields["image"].required = True
        for name in ("name", "description"):
            self.fields[name].validators.append(validate_product_text)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-checkbox" if isinstance(field.widget, forms.CheckboxInput) else "dark-control"

    def clean_price(self):
        """Отклоняет отрицательную цену; метод пока оставлен для учебного задания."""
        price = self.cleaned_data["price"]
        if price < 0:
            raise forms.ValidationError("Цена не может быть отрицательной.", code="negative_price")
        return price

    def save(self, commit=True):
        """Подготавливает товар со slug и сохраняет его, если commit=True."""
        product = super().save(commit=False)
        ensure_product_slug(product)
        if commit:
            product.save()
            self.save_m2m()
        return product


class ProductVisibilityForm(forms.ModelForm):
    """Принимает только флаг видимости товара; права проверяются отдельно."""
    class Meta:
        """Задаёт модель, редактируемые поля и элементы формы."""
        model = Product
        fields = ["is_active"]


class ProductEditForm(ProductForm):
    """Добавляет к форме товара настройки масштаба и положения изображения."""
    class Meta(ProductForm.Meta):
        """Задаёт модель, редактируемые поля и элементы формы."""
        fields = [*ProductForm.Meta.fields, "image_zoom", "image_x", "image_y"]
        widgets = {
            **ProductForm.Meta.widgets,
            "image_zoom": forms.NumberInput(attrs={"type": "range", "min": 1, "max": 3, "step": "0.01"}),
            "image_x": forms.NumberInput(attrs={"type": "range", "min": 0, "max": 100, "step": "any"}),
            "image_y": forms.NumberInput(attrs={"type": "range", "min": 0, "max": 100, "step": "any"}),
        }
