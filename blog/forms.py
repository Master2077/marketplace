from django import forms
from common.forms import UploadImageField, IMAGE_ACCEPT

from .models import BlogPost, Comment


class BlogPostForm(forms.ModelForm):
    """Проверяет заголовок, текст, превью и статус публикации поста."""
    class Meta:
        """Задаёт модель, редактируемые поля и элементы формы."""
        model = BlogPost
        field_classes = {"preview": UploadImageField}
        fields = ["title", "content", "preview", "is_published"]
        labels = {"content": "Текст поста", "is_published": "Опубликовать"}
        help_texts = {
            "preview": "JPEG, PNG или WebP, не более 5 МБ.",
            "content": "Не более 5000 символов.",
            "is_published": "Заголовок обязателен. Без галочки пост сохранится как черновик.",
        }
        widgets = {
            "content": forms.Textarea(attrs={"rows": 10}),
            "preview": forms.FileInput(attrs={"accept": IMAGE_ACCEPT}),
        }

    def __init__(self, *args, **kwargs):
        """Задаёт оформление полей редактора поста, включая флажок публикации."""
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-checkbox" if isinstance(field.widget, forms.CheckboxInput) else "dark-control"


class CommentForm(forms.ModelForm):
    """Проверяет текст комментария или ответа перед передачей сервису."""
    class Meta:
        """Задаёт модель, редактируемые поля и элементы формы."""
        model = Comment
        fields = ["content"]
        widgets = {"content": forms.Textarea(attrs={"rows": 3, "maxlength": 1000, "placeholder": "Напишите комментарий", "class": "comment-input"})}
        error_messages = {"content": {"required": "Напишите комментарий.", "max_length": "Комментарий должен содержать не более 1000 символов."}}

    def clean_content(self):
        """Удаляет пробелы по краям и запрещает пустой комментарий."""
        text = self.cleaned_data["content"].strip()
        if not text:
            raise forms.ValidationError("Напишите комментарий.")
        return text
