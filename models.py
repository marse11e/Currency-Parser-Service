"""ORM модели для работы с базой данных."""
from sqlalchemy import Column, Integer, String, Numeric, DateTime, Index
from sqlalchemy.ext.declarative import declarative_base

from utils import get_naive_datetime

Base = declarative_base()


def get_default_time():
    """Возвращает текущее время в Asia/Almaty для default значения."""
    return get_naive_datetime()


class ExchangeRate(Base):
    """ORM модель для хранения курсов валют."""
    
    __tablename__ = 'exchange_rates'
    
    __table_args__ = (
        Index('idx_currency_created', 'currency', 'created_at'),
    )

    id = Column(Integer, primary_key=True, index=True)
    currency = Column(String(10), nullable=False, index=True)
    rate = Column(Numeric(10, 4), nullable=False)
    created_at = Column(
        DateTime,
        default=get_default_time,
        nullable=False,
        index=True
    )

    def __repr__(self):
        return (
            f"<ExchangeRate(currency={self.currency}, "
            f"rate={self.rate}, created_at={self.created_at})>"
        )

    def to_dict(self):
        """Преобразует модель в словарь для JSON ответа.
        
        Returns:
            dict: Словарь с данными модели.
        """
        return {
            'id': self.id,
            'currency': self.currency,
            'rate': str(self.rate),
            'created_at': self.created_at.isoformat()
        }
    
    def to_dict_api(self):
        """Преобразует модель в словарь для API ответа (без currency).
        
        Returns:
            dict: Словарь с данными модели без поля currency.
        """
        return {
            'id': self.id,
            'rate': str(self.rate),
            'created_at': self.created_at.isoformat()
        }
