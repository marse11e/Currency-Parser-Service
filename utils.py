"""Утилиты для работы с временем и часовыми поясами."""
import pytz
from datetime import datetime

TIMEZONE = pytz.timezone('Asia/Almaty')


def get_current_time() -> datetime:
    """Возвращает текущее время в часовом поясе Asia/Almaty.
    
    Returns:
        datetime: Текущее время с учетом часового пояса.
    """
    return datetime.now(TIMEZONE)


def get_naive_datetime() -> datetime:
    """Возвращает текущее время в часовом поясе Asia/Almaty без timezone.
    
    Используется для сохранения в БД, которая хранит naive datetime.
    
    Returns:
        datetime: Текущее время без информации о часовом поясе.
    """
    return datetime.now(TIMEZONE).replace(tzinfo=None)
