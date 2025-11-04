"""Парсер курсов валют с сайта mig.kz."""
import aiohttp
import asyncio
import logging
import time
from decimal import Decimal
from lxml import html
from typing import Optional

logger = logging.getLogger(__name__)


async def fetch(
    session: aiohttp.ClientSession,
    url: str,
    headers: Optional[dict] = None
) -> str:
    """Асинхронно получает HTML страницы.
    
    Args:
        session: Сессия aiohttp.
        url: URL для запроса.
        headers: Заголовки HTTP запроса.
        
    Returns:
        str: HTML содержимое страницы.
        
    Raises:
        aiohttp.ClientError: При ошибке HTTP запроса.
        asyncio.TimeoutError: При таймауте запроса.
    """
    try:
        async with session.get(
            url,
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=10)
        ) as response:
            response.raise_for_status()
            return await response.text()
    except aiohttp.ClientError as e:
        logger.error(f"Ошибка при получении HTML с {url}: {e}")
        raise
    except asyncio.TimeoutError:
        logger.error(f"Таймаут при запросе к {url}")
        raise
    except Exception as e:
        logger.error(f"Неожиданная ошибка при запросе к {url}: {e}")
        raise


def parse_usd_sell_rate(html_content: str) -> Optional[Decimal]:
    """Парсит курс продажи USD из HTML.
    
    Args:
        html_content: HTML содержимое страницы.
        
    Returns:
        Optional[Decimal]: Курс продажи USD или None если не найден.
    """
    try:
        tree = html.fromstring(html_content)
        rate = tree.xpath(
            "//tr[td[@class='currency' and normalize-space(text())='USD']]"
            "/td[@class='sell delta-neutral']/text()"
        )
        if rate and len(rate) > 0:
            rate_value = Decimal(rate[0].strip())
            logger.info(f"Успешно распарсен курс USD: {rate_value}")
            return rate_value
        else:
            logger.warning("Не удалось найти курс USD в HTML")
            return None
    except Exception as e:
        logger.error(f"Ошибка при парсинге HTML: {e}")
        return None


async def get_exchange_rate() -> Optional[Decimal]:
    """Получает курс продажи USD с сайта mig.kz.
    
    Returns:
        Optional[Decimal]: Курс продажи USD или None при ошибке.
    """
    start_time = time.time()
    url = "https://mig.kz/"
    headers = {
        "user-agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36"
        )
    }
    
    try:
        async with aiohttp.ClientSession() as session:
            html_content = await fetch(session, url, headers)
            rate = parse_usd_sell_rate(html_content)
            
            elapsed_time = time.time() - start_time
            logger.info(
                f"Парсинг курса завершен за {elapsed_time:.2f} секунд"
            )
            
            return rate
    except Exception as e:
        elapsed_time = time.time() - start_time
        logger.error(
            f"Ошибка при получении курса "
            f"(время выполнения: {elapsed_time:.2f}с): {e}"
        )
        return None
