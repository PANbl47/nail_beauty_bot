from datetime import datetime, timezone, timedelta

MSK = timezone(timedelta(hours=3))


def parse_datetime(text: str) -> datetime | None:
    """Парсит дату и время. Возвращает None если формат неверный или дата в прошлом."""
    formats = ["%d.%m.%Y %H:%M", "%d.%m.%y %H:%M"]
    for fmt in formats:
        try:
            dt = datetime.strptime(text.strip(), fmt)
            # Проверяем что дата не в прошлом
            now_msk = datetime.now(MSK).replace(tzinfo=None)
            if dt <= now_msk:
                return None  # дата в прошлом
            return dt
        except ValueError:
            continue
    return None


def parse_datetime_any(text: str) -> datetime | None:
    """Парсит дату без проверки на прошлое (для фильтров и отображения)."""
    formats = ["%d.%m.%Y %H:%M", "%d.%m.%y %H:%M"]
    for fmt in formats:
        try:
            return datetime.strptime(text.strip(), fmt)
        except ValueError:
            continue
    return None


def is_valid_phone(phone: str) -> bool:
    digits = "".join(filter(str.isdigit, phone))
    return 10 <= len(digits) <= 15
