import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.redis import RedisStorage
from redis.asyncio import Redis

from data.config import BOT_TOKEN, REDIS_HOST, REDIS_PORT
from database.engine import create_db, drop_db
from database.migrations import run_migrations
from handlers.client.start import router as start_router
from handlers.client.booking import router as booking_router
from handlers.client.portfolio import router as portfolio_router
from handlers.admin.manage import router as admin_router
from handlers.admin.mailing import router as mailing_router
from handlers.master import router as master_router
from middlewares.throttling import ThrottlingMiddleware
from middlewares.ban_check import BanCheckMiddleware
from middlewares.logging import LoggingMiddleware
from utils.scheduler import setup_scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


async def on_startup(bot: Bot):
    await create_db()
    await run_migrations()
    logger.info("База данных инициализирована")


async def on_shutdown(bot: Bot):
    logger.info("Бот остановлен")


async def main():
    redis = Redis(host=REDIS_HOST, port=REDIS_PORT)
    storage = RedisStorage(redis=redis)

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher(storage=storage)

    # Регистрация middleware
    dp.message.middleware(ThrottlingMiddleware())
    dp.message.middleware(BanCheckMiddleware())
    dp.message.middleware(LoggingMiddleware())
    dp.callback_query.middleware(ThrottlingMiddleware())
    dp.callback_query.middleware(BanCheckMiddleware())

    # Регистрация роутеров
    # Регистрация роутеров
    dp.include_router(admin_router)
    dp.include_router(mailing_router)
    dp.include_router(master_router)
    dp.include_router(start_router)
    dp.include_router(booking_router)
    dp.include_router(portfolio_router)

    # Планировщик задач
    scheduler = setup_scheduler(bot)
    scheduler.start()

    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    logger.info("Бот запущен")
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        scheduler.shutdown()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
