import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from aiogram import Bot

from database.requests import (
    release_expired_holds,
    get_upcoming_appointments_for_reminder,
    mark_reminder_sent,
    delete_past_slots,
)

logger = logging.getLogger(__name__)


async def check_and_release_holds():
    """Каждую минуту освобождает истёкшие временные брони."""
    try:
        await release_expired_holds()
    except Exception as e:
        logger.error(f"Ошибка при освобождении холдов: {e}")


async def send_reminders(bot: Bot):
    """Каждые 5 минут отправляет напоминания клиентам."""
    try:
        appointments = await get_upcoming_appointments_for_reminder()
        for app in appointments:
            slot_time = app.slot.start_time.strftime("%d.%m.%Y в %H:%M")
            try:
                await bot.send_message(
                    app.client.tg_id,
                    f"⏰ <b>Напоминание о записи!</b>\n\n"
                    f"💅 Услуга: {app.service.name}\n"
                    f"👩‍🎨 Мастер: {app.master.user.full_name}\n"
                    f"📅 Время: {slot_time}\n\n"
                    "Ждём вас! До встречи! 💅",
                    parse_mode="HTML",
                )
                await mark_reminder_sent(app.id)
                logger.info(f"Напоминание отправлено клиенту {app.client.tg_id}")
            except Exception as e:
                logger.warning(f"Не удалось отправить напоминание {app.client.tg_id}: {e}")
    except Exception as e:
        logger.error(f"Ошибка при отправке напоминаний: {e}")


async def cleanup_past_slots():
    """Каждые 10 минут удаляет слоты, время которых уже прошло."""
    try:
        await delete_past_slots()
    except Exception as e:
        logger.error(f"Ошибка при удалении прошедших слотов: {e}")


def setup_scheduler(bot: Bot) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone="Europe/Moscow")

    # Освобождение истёкших броней — каждую минуту
    scheduler.add_job(
        check_and_release_holds,
        trigger=IntervalTrigger(minutes=1),
        id="release_holds",
        replace_existing=True,
    )

    # Напоминания клиентам — каждые 5 минут
    scheduler.add_job(
        send_reminders,
        trigger=IntervalTrigger(minutes=5),
        args=[bot],
        id="send_reminders",
        replace_existing=True,
    )

    # Удаление прошедших слотов — каждые 10 минут
    scheduler.add_job(
        cleanup_past_slots,
        trigger=IntervalTrigger(minutes=10),
        id="cleanup_past_slots",
        replace_existing=True,
    )

    return scheduler
