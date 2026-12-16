from django.core.exceptions import ValidationError


FORBIDDEN_PRODUCT_WORDS = (
    "казино", "криптовалюта", "крипта", "биржа", "дешево",
    "бесплатно", "обман", "полиция", "радар",
)


def validate_product_text(value):
    """Отклоняет текст с запрещёнными сочетаниями букв независимо от регистра."""
    text = value.casefold()
    found = [word for word in FORBIDDEN_PRODUCT_WORDS if word in text]
    if found:
        raise ValidationError(
            "Уберите запрещённые слова: %(words)s.",
            code="forbidden_product_words",
            params={"words": ", ".join(found)},
        )
