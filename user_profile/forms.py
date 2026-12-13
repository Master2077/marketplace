from django import forms
from common.forms import RestrictedImageField, IMAGE_ACCEPT
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.db.models.functions import Lower, Trim
from django.utils import timezone
from django.utils.translation import override
import re
from users.models import CustomUser
from .models import UserProfile


class ProfileForm(forms.ModelForm):
    """Редактирует общие данные и кадрирование аватара без обложки и соцсетей."""
    class Meta:
        """Задаёт модель, редактируемые поля и элементы формы."""
        model = UserProfile
        fields = ["display_name", "nickname", "description", "avatar", "avatar_x", "avatar_y", "avatar_zoom"]
        field_classes = {"avatar": RestrictedImageField}
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "avatar": forms.FileInput(attrs={"accept": IMAGE_ACCEPT, "class": "visually-hidden"}),
            "avatar_x": forms.NumberInput(attrs={"type": "range", "min": 0, "max": 100, "step": "any"}),
            "avatar_y": forms.NumberInput(attrs={"type": "range", "min": 0, "max": 100, "step": "any"}),
            "avatar_zoom": forms.NumberInput(attrs={"type": "range", "min": 1, "max": 3, "step": "0.01"}),
        }

    def __init__(self, *args, **kwargs):
        """Настраивает оформление полей и ползунков кадрирования."""
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name in ("avatar_x", "avatar_y", "avatar_zoom"):
                field.widget.attrs["class"] = "avatar-crop-control"
            elif name != "avatar":
                field.widget.attrs["class"] = "dark-control"


class LoginForm(AuthenticationForm):
    """Проверяет вход средствами Django и показывает русские сообщения об ошибках."""
    error_messages = {
        "invalid_login": "Неверный логин или пароль. Проверьте введённые данные.",
        "inactive": "Этот аккаунт отключён.",
    }

    def __init__(self, *args, **kwargs):
        """Задаёт подписи, обязательность и оформление полей входа."""
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Логин"
        self.fields["password"].label = "Пароль"
        for field in self.fields.values():
            field.error_messages["required"] = "Заполните это поле."
            field.widget.attrs["class"] = "dark-control"


class RegistrationForm(UserCreationForm):
    """Проверяет поля пошаговой регистрации; создание аккаунта выполняет отдельный сервис."""
    duplicate_email_message = "Аккаунт с этой электронной почтой уже существует."
    confirmation_code = forms.RegexField(
        regex=r"^[0-9]{6}$", required=False, label="Код из письма",
        widget=forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "one-time-code", "maxlength": 6}),
        error_messages={"invalid": "Введите шестизначный код из письма."},
    )
    display_name = forms.CharField(label="Имя", max_length=150)
    email = forms.EmailField(label="Электронная почта")

    class Meta(UserCreationForm.Meta):
        """Задаёт модель, редактируемые поля и элементы формы."""
        model = CustomUser
        fields = ["username", "email", "birth_date", "phone_number"]
        labels = {"username": "Логин"}
        widgets = {"birth_date": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, **kwargs):
        """Настраивает русские подписи и убирает постоянные подсказки под полями."""
        super().__init__(*args, **kwargs)
        self.fields["password1"].label = "Пароль"
        self.fields["password2"].label = "Подтверждение пароля"
        for field in self.fields.values():
            field.widget.attrs["class"] = "dark-control"
            field.help_text = ""
            field.error_messages["required"] = "Заполните это поле."

    def full_clean(self):
        """Выполняет проверку формы и сохраняет переведённые на русский сообщения об ошибках."""
        with override("ru"):
            super().full_clean()
            for errors in self.errors.as_data().values():
                for error in errors:
                    error.message = str(error.message)

    def clean_email(self):
        """Нормализует почту и проверяет, не занята ли она другим аккаунтом."""
        email = self.cleaned_data["email"].strip().lower()
        if CustomUser.objects.annotate(normalized_email=Lower(Trim("email"))).filter(normalized_email=email).exists():
            raise forms.ValidationError(self.duplicate_email_message, code="duplicate_email")
        return email

    def clean_phone_number(self):
        """Проверяет символы и число цифр, если необязательный телефон заполнен."""
        value = self.cleaned_data.get("phone_number", "").strip()
        if value and not re.fullmatch(r"\+?[0-9 ()-]{7,20}", value):
            raise forms.ValidationError("Введите номер телефона: цифры, пробелы, скобки, дефис и необязательный + в начале.")
        if value and not 7 <= len(re.sub(r"\D", "", value)) <= 15:
            raise forms.ValidationError("Номер телефона должен содержать от 7 до 15 цифр.")
        return value

    def clean_birth_date(self):
        """Отклоняет дату рождения, которая ещё не наступила."""
        value = self.cleaned_data.get("birth_date")
        if value and value > timezone.localdate():
            raise forms.ValidationError("Дата рождения не может быть в будущем.")
        return value



class LogoutForm(forms.Form):
    """Выход не требует ввода данных; POST защищён CSRF."""

