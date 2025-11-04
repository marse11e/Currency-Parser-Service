"""FastAPI приложение для парсинга и хранения курсов валют."""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, Header
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from db import get_db, init_db, close_db, AsyncSessionLocal
from models import ExchangeRate
from parser import get_exchange_rate
from scheduler import start_scheduler, update_exchange_rate, scheduler
from utils import get_naive_datetime
from config_loader import get_secret_key

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Контекстный менеджер для управления жизненным циклом приложения."""
    logger.info("Инициализация базы данных...")
    await init_db()
    logger.info("База данных инициализирована")
    
    logger.info("Запуск планировщика задач...")
    start_scheduler()
    
    logger.info("Выполнение первоначального обновления курса...")
    await update_exchange_rate()
    
    yield
    
    logger.info("Остановка планировщика...")
    scheduler.shutdown()
    
    logger.info("Закрытие соединений с БД...")
    await close_db()


app = FastAPI(
    title="Currency Parser Service",
    description="Микросервис для парсинга и хранения курсов валют",
    version="1.0.0",
    lifespan=lifespan
)


async def verify_api_key(
    x_api_key: str = Header(
        ...,
        name="X-API-Key",
        description="Секретный ключ API"
    )
):
    """Dependency для проверки секретного ключа."""
    secret_key = get_secret_key()
    if x_api_key != secret_key:
        raise HTTPException(
            status_code=401,
            detail="Неверный секретный ключ"
        )
    return x_api_key


@app.get("/api/health")
async def health_check(api_key: str = Depends(verify_api_key)):
    """Healthcheck эндпоинт для мониторинга."""
    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(ExchangeRate)
                .order_by(desc(ExchangeRate.created_at))
                .limit(1)
            )
            last_rate = result.scalar_one_or_none()
            
            if last_rate:
                return {
                    "status": "healthy",
                    "last_update": last_rate.created_at.isoformat(),
                    "database": "connected"
                }
            else:
                return {
                    "status": "healthy",
                    "last_update": None,
                    "database": "connected",
                    "message": "База данных пуста"
                }
    except Exception as e:
        logger.error(f"Ошибка при проверке health: {e}")
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "error": str(e)
            }
        )


@app.get("/api/rates")
async def get_rates(
    limit: int = 10,
    db: AsyncSession = Depends(get_db),
    api_key: str = Depends(verify_api_key)
):
    """Получение курсов USD.
    
    Args:
        limit: Максимальное количество записей (по умолчанию 10).
    """
    try:
        query = (
            select(ExchangeRate)
            .where(ExchangeRate.currency == "USD")
            .order_by(desc(ExchangeRate.created_at))
            .limit(limit)
        )
        
        result = await db.execute(query)
        rates = result.scalars().all()
        
        if not rates:
            raise HTTPException(
                status_code=404,
                detail="Курсы USD не найдены"
            )
        
        return {
            "count": len(rates),
            "data": [rate.to_dict_api() for rate in rates]
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка при получении курсов: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Внутренняя ошибка сервера: {str(e)}"
        )


@app.post("/api/rates/update")
async def update_rate(
    db: AsyncSession = Depends(get_db),
    api_key: str = Depends(verify_api_key)
):
    """Ручное обновление курса USD."""
    try:
        rate_value = await get_exchange_rate()
        
        if rate_value is None:
            raise HTTPException(
                status_code=500,
                detail="Не удалось получить курс валюты"
            )
        
        new_rate = ExchangeRate(
            currency="USD",
            rate=rate_value,
            created_at=get_naive_datetime()
        )
        
        db.add(new_rate)
        await db.commit()
        await db.refresh(new_rate)
        
        logger.info(f"Курс USD обновлен: {rate_value}")
        
        return {
            "message": "Курс успешно обновлен",
            "data": new_rate.to_dict()
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка при обновлении курса: {e}")
        await db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Ошибка при обновлении курса: {str(e)}"
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
