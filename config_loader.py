"""Утилита для загрузки конфигурации из config.ini."""
import configparser
from pathlib import Path

CONFIG_PATH = Path(__file__).parent / "config.ini"

_config = None


def load_config():
    """Загружает конфигурацию из config.ini.
    
    Returns:
        configparser.ConfigParser: Объект конфигурации.
        
    Raises:
        FileNotFoundError: Если файл config.ini не найден.
    """
    global _config
    if _config is None:
        _config = configparser.ConfigParser()
        if CONFIG_PATH.exists():
            _config.read(CONFIG_PATH)
        else:
            raise FileNotFoundError(
                f"Конфигурационный файл не найден: {CONFIG_PATH}"
            )
    return _config


def get_secret_key() -> str:
    """Получает секретный ключ из конфигурации.
    
    Returns:
        str: Секретный ключ или пустая строка если не найден.
    """
    config = load_config()
    return config.get("keys", "secret_key", fallback="")


def get_interval() -> int:
    """Получает интервал обновления (в минутах) из конфигурации.
    
    Returns:
        int: Интервал в минутах (по умолчанию 60).
    """
    config = load_config()
    return config.getint("trigger", "interval", fallback=60)
