from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from data.config import DATABASE_URL

engine = create_async_engine(DATABASE_URL, echo=False)
async_session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def create_db():
    """Создание всех таблиц."""
    from database.models import User, Master, Service, Slot, Appointment, Portfolio  # noqa
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def drop_db():
    """Удаление всех таблиц (осторожно!)."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
