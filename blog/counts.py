def compact_count(value):
    """Сокращает неотрицательный счётчик: например, 1500 превращает в «1,5 тыс»."""
    value = max(0, int(value or 0))
    for unit, suffix in ((1_000_000, "м"), (1000, "тыс")):
        if value >= unit:
            whole, fraction = divmod(value * 10 // unit, 10)
            number = f"{whole},{fraction}" if fraction else str(whole)
            return f"{number} {suffix}"
    return str(value)
