import asyncio
import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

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

scheduler = AsyncIOScheduler(
    timezone=TIMEZONE,
    job_defaults={"coalesce": True, "max_instances": 1}
)
_scheduler_started = False
_update_in_progress = False


async def update_exchange_rate():
    """Обновляет курс валюты и сохраняет в БД."""
    global _update_in_progress
    
    if _update_in_progress:
        logger.warning(
            "Обновление курса уже выполняется, "
            "пропускаем повторный запуск"
        )
        return
    
    _update_in_progress = True
    logger.info("Запуск задачи обновления курса валюты...")
    
    session = None
    try:
        rate_value = await get_exchange_rate()
        
        if rate_value is None:
            logger.error("Не удалось получить курс валюты, пропускаем обновление")
            _update_in_progress = False
            return
        
        session = AsyncSessionLocal()

        # Защита от дубликатов: проверяем последнюю запись
        now_dt = get_naive_datetime()
        result = await session.execute(
            select(ExchangeRate)
            .where(ExchangeRate.currency == "USD")
            .order_by(desc(ExchangeRate.created_at))
            .limit(1)
        )
        last_rate = result.scalar_one_or_none()
        if last_rate is not None:
            seconds_diff = (now_dt - last_rate.created_at).total_seconds()
            if seconds_diff < 50:
                logger.warning(
                    "Последняя запись слишком свежая (%.1f сек), пропускаем",
                    seconds_diff
                )
                return
            if str(last_rate.rate) == str(rate_value) and now_dt.strftime("%Y-%m-%d %H:%M") == last_rate.created_at.strftime("%Y-%m-%d %H:%M"):
                logger.warning("Та же минута и тот же курс, пропускаем дублирование")
                return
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
        _update_in_progress = False


def start_scheduler():
    """Запускает планировщик задач."""
    global _scheduler_started
    
    if _scheduler_started:
        logger.warning("Планировщик уже запущен, пропускаем повторный запуск")
        return
    
    logger.info("Инициализация планировщика задач...")
    
    interval = get_interval()
    
    scheduler.add_job(
        update_exchange_rate,
        trigger=IntervalTrigger(minutes=interval),
        id='update_exchange_rate',
        name='Обновление курса USD',
        replace_existing=True,
        max_instances=1,
        misfire_grace_time=300
    )
    
    if not scheduler.running:
        scheduler.start()
        _scheduler_started = True
    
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
