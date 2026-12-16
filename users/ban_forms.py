"""Поля срока и причины блокировки аккаунта."""

from django import forms

from .models import AccountBan


class AccountBanForm(forms.Form):
    """Проверяет длительность и обязательное пояснение для другой причины."""

    unit = forms.ChoiceField(label="Срок блокировки", choices=[
        ("hours", "На часы"), ("days", "На дни"), ("months", "На месяцы"), ("indefinite", "На неопределённый срок"),
    ])
    amount = forms.IntegerField(label="Количество", min_value=1, max_value=87600, required=False, initial=1)
    reason = forms.ChoiceField(label="Причина", choices=AccountBan.Reason.choices)
    explanation = forms.CharField(label="Подробная причина", max_length=1000, required=False, widget=forms.Textarea)

    def clean(self):
        """Ограничивает конечный срок десятью годами и проверяет зависимые поля."""
        data = super().clean()
        unit, amount = data.get("unit"), data.get("amount")
        limits = {"hours": 87600, "days": 3650, "months": 120}
        if unit in limits and (amount is None or amount > limits[unit]):
            self.add_error("amount", f"Укажите количество от 1 до {limits[unit]}.")
        if unit == "indefinite":
            data["amount"] = None
        if data.get("reason") == AccountBan.Reason.OTHER:
            if not data.get("explanation"):
                self.add_error("explanation", "Укажите причину блокировки.")
        return data
