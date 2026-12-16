from django import forms

from .models import ContactMessage


class ContactForm(forms.ModelForm):
    """Форма обратной связи на странице «Контакты»."""

    class Meta:
        """Задаёт модель, редактируемые поля и элементы формы."""
        model = ContactMessage
        fields = ["name", "email", "message"]
        widgets = {
            "name": forms.TextInput(attrs={
                "id": "contactName", "class": "dark-control", "placeholder": "Как к вам обращаться",
            }),
            "email": forms.EmailInput(attrs={
                "id": "contactEmail", "class": "dark-control", "placeholder": "you@example.com",
            }),
            "message": forms.Textarea(attrs={
                "id": "contactMessage", "class": "dark-control", "placeholder": "Опишите ваш вопрос", "rows": 2,
            }),
        }
