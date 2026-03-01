import logging
from aiogram import Bot

from database.requests import get_appointment_by_id
from keyboards.inline import master_cancel_with_reason_kb
from utils.helpers import fmt_client

logger = logging.getLogger(__name__)




async def notify_master_new_appointment(bot: Bot, appointment_id: int):
    """Отправляет мастеру уведомление о новой записи с кнопками."""
    try:
        appointment = await get_appointment_by_id(appointment_id)
        if not appointment:
            return

        slot_time = appointment.slot.start_time.strftime("%d.%m.%Y в %H:%M")
        master_tg_id = appointment.master.user.tg_id
        client_tag = fmt_client(appointment.client)

        await bot.send_message(
            master_tg_id,
            f"🔔 <b>Новая запись!</b>\n\n"
            f"👤 Клиент: {client_tag}\n"
            f"📞 Телефон: {appointment.client.phone or 'не указан'}\n"
            f"💅 Услуга: {appointment.service.name}\n"
            f"📅 Время: {slot_time}\n\n"
            "Подтвердите или отмените запись:",
            reply_markup=master_cancel_with_reason_kb(appointment.id),
            parse_mode="HTML",
        )
        logger.info(f"Уведомление отправлено мастеру {master_tg_id}")
    except Exception as e:
        logger.error(f"Ошибка при уведомлении мастера: {e}")


async def notify_admin_error(bot: Bot, admin_ids: list[int], error_text: str):
    """Уведомляет администраторов об ошибке."""
    for admin_id in admin_ids:
        try:
            await bot.send_message(
                admin_id,
                f"⚠️ <b>Ошибка в боте:</b>\n<code>{error_text}</code>",
                parse_mode="HTML",
            )
        except Exception as e:
            logger.error(f"Не удалось уведомить админа {admin_id}: {e}")
