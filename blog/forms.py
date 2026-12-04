from django import forms

from .models import BlogPost


class BlogPostForm(forms.ModelForm):
    class Meta:
        model = BlogPost
        fields = ["title", "content", "preview", "is_published"]
        labels = {"content": "Текст поста", "is_published": "Опубликовать"}
        help_texts = {
            "content": "Не более 5000 символов.",
            "is_published": "Заголовок обязателен. Без галочки пост сохранится как черновик.",
        }
        widgets = {
            "content": forms.Textarea(attrs={"rows": 10}),
            "preview": forms.FileInput(attrs={"accept": "image/*"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-checkbox" if isinstance(field.widget, forms.CheckboxInput) else "dark-control"
