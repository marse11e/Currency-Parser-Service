import asyncio
import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy.ext.asyncio import AsyncSession

from db import AsyncSessionLocal, init_db
from models import ExchangeRate
from parser import get_exchange_rate
from utils import get_naive_datetime, TIMEZONE
from config_loader import get_interval

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler(timezone=TIMEZONE)


async def update_exchange_rate():
    """Обновляет курс валюты и сохраняет в БД."""
    logger.info("Запуск задачи обновления курса валюты...")
    
    session = None
    try:
        rate_value = await get_exchange_rate()
        
        if rate_value is None:
            logger.error("Не удалось получить курс валюты, пропускаем обновление")
            return
        
        session = AsyncSessionLocal()
        new_rate = ExchangeRate(
            currency="USD",
            rate=rate_value,
            created_at=get_naive_datetime()
        )
        
        session.add(new_rate)
        await session.commit()
        
        logger.info(f"Курс USD успешно обновлен и сохранен: {rate_value}")
        
    except Exception as e:
        logger.error(
            f"Ошибка при обновлении курса в планировщике: {e}",
            exc_info=True
        )
        if session:
            await session.rollback()
    finally:
        if session:
            await session.close()


def start_scheduler():
    """Запускает планировщик задач."""
    logger.info("Инициализация планировщика задач...")
    
    interval = get_interval()
    
    scheduler.add_job(
        update_exchange_rate,
        trigger=IntervalTrigger(minutes=interval),
        id='update_exchange_rate',
        name='Обновление курса USD',
        replace_existing=True,
        max_instances=1
    )
    
    scheduler.start()
    logger.info(
        f"Планировщик задач запущен. "
        f"Обновление курса каждые {interval} минут."
    )


async def init_and_start_scheduler():
    """Инициализирует БД и запускает планировщик."""
    await init_db()
    start_scheduler()


if __name__ == "__main__":
    async def main():
        await init_and_start_scheduler()
        try:
            await update_exchange_rate()
            while True:
                await asyncio.sleep(1)
        except KeyboardInterrupt:
            logger.info("Остановка планировщика...")
            scheduler.shutdown()
    
    asyncio.run(main())
