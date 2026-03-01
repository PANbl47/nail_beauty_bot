import asyncio
import logging
from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from data.states import BookingStates
from data.config import HOLD_MINUTES
from database.requests import (
    get_all_services, get_masters_by_service, get_free_slots,
    get_service_by_id, get_master_by_id,
    hold_slot, release_slot, book_slot,
    create_appointment, update_user_phone, get_user_by_tg_id,
    get_slot_by_id,
)
from keyboards.inline import (
    services_kb, masters_kb, slots_kb, confirm_booking_kb,
)
from keyboards.reply import main_menu_kb, contact_kb
from utils.notifications import notify_master_new_appointment

router = Router()
logger = logging.getLogger(__name__)

_hold_tasks: dict[int, asyncio.Task] = {}


# ─── Шаг 1→2: Выбор услуги → мастера ────────────────────────────────────────

@router.callback_query(BookingStates.choosing_service, F.data.startswith("service:"))
async def choose_master(callback: CallbackQuery, state: FSMContext):
    service_id = int(callback.data.split(":")[1])
    service = await get_service_by_id(service_id)
    if not service:
        await callback.answer("❌ Услуга не найдена.", show_alert=True)
        return

    await state.update_data(service_id=service_id, service_name=service.name)

    # Только мастера у которых есть слоты под эту услугу
    masters = await get_masters_by_service(service_id)
    if not masters:
        await callback.answer(
            "К сожалению, на эту услугу сейчас нет свободных записей.\nПопробуйте позже.",
            show_alert=True,
        )
        return

    await state.set_state(BookingStates.choosing_master)
    await callback.message.edit_text(
        f"✅ Услуга: <b>{service.name}</b> — {service.price} ₽\n\n"
        f"Шаг 2/4: Выберите мастера ({len(masters)}):",
        reply_markup=masters_kb(masters),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(BookingStates.choosing_service, F.data == "back")
async def back_to_services(callback: CallbackQuery, state: FSMContext):
    services = await get_all_services()
    await state.set_state(BookingStates.choosing_service)
    await callback.message.edit_text(
        "💅 Выберите услугу:",
        reply_markup=services_kb(services),
    )
    await callback.answer()


# ─── Шаг 2→3: Выбор мастера → слота ─────────────────────────────────────────

@router.callback_query(BookingStates.choosing_master, F.data.startswith("master:"))
async def choose_slot(callback: CallbackQuery, state: FSMContext):
    master_id = int(callback.data.split(":")[1])
    master = await get_master_by_id(master_id)
    if not master:
        await callback.answer("❌ Мастер не найден.", show_alert=True)
        return

    data = await state.get_data()
    service_id = data.get("service_id")

    # Слоты этого мастера под выбранную услугу
    slots = await get_free_slots(master_id, service_id=service_id)
    if not slots:
        await callback.answer(
            "У этого мастера нет свободных окон на эту услугу.\nВыберите другого.",
            show_alert=True,
        )
        return

    await state.update_data(master_id=master_id, master_name=master.user.full_name)
    await state.set_state(BookingStates.choosing_slot)
    await callback.message.edit_text(
        f"✅ Мастер: <b>{master.user.full_name}</b>\n\n"
        "Шаг 3/4: Выберите дату и время:",
        reply_markup=slots_kb(slots),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(BookingStates.choosing_master, F.data == "back")
async def back_to_services_from_master(callback: CallbackQuery, state: FSMContext):
    services = await get_all_services()
    await state.set_state(BookingStates.choosing_service)
    await callback.message.edit_text(
        "💅 Выберите услугу:",
        reply_markup=services_kb(services),
    )
    await callback.answer()


# ─── Шаг 3→4: Выбор слота → контакт ─────────────────────────────────────────

@router.callback_query(BookingStates.choosing_slot, F.data.startswith("slot:"))
async def request_contact(callback: CallbackQuery, state: FSMContext):
    slot_id = int(callback.data.split(":")[1])

    success = await hold_slot(slot_id)
    if not success:
        await callback.answer("⚠️ Слот уже занят! Выберите другое время.", show_alert=True)
        data = await state.get_data()
        slots = await get_free_slots(data["master_id"], service_id=data.get("service_id"))
        if slots:
            await callback.message.edit_reply_markup(reply_markup=slots_kb(slots))
        else:
            await callback.message.edit_text("😔 Свободных слотов не осталось.")
            await state.clear()
        return

    await state.update_data(slot_id=slot_id)
    task = asyncio.create_task(_auto_release_slot(slot_id, HOLD_MINUTES * 60))
    _hold_tasks[slot_id] = task

    await state.set_state(BookingStates.waiting_contact)
    await callback.message.answer(
        f"⏳ Слот зарезервирован на <b>{HOLD_MINUTES} минут</b>!\n\n"
        "Шаг 4/4: Поделитесь номером телефона для подтверждения:\n\n"
        "Для отмены нажмите кнопку ниже ↓",
        reply_markup=contact_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


async def _auto_release_slot(slot_id: int, delay_seconds: int):
    try:
        await asyncio.sleep(delay_seconds)
        await release_slot(slot_id)
        _hold_tasks.pop(slot_id, None)
        logger.info(f"Авторелиз слота {slot_id}")
    except asyncio.CancelledError:
        pass
    except Exception as e:
        logger.error(f"Ошибка авторелиза слота {slot_id}: {e}")


@router.callback_query(BookingStates.choosing_slot, F.data == "back")
async def back_to_masters_from_slot(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    service_id = data.get("service_id")
    masters = await get_masters_by_service(service_id) if service_id else []
    await state.set_state(BookingStates.choosing_master)

    service = await get_service_by_id(service_id) if service_id else None
    service_info = f"✅ Услуга: <b>{service.name}</b> — {service.price} ₽\n\n" if service else ""

    await callback.message.edit_text(
        f"{service_info}Шаг 2/4: Выберите мастера:",
        reply_markup=masters_kb(masters),
        parse_mode="HTML",
    )
    await callback.answer()


# ─── Отмена при запросе контакта ─────────────────────────────────────────────

@router.message(BookingStates.waiting_contact, F.text == "❌ Отменить запись")
async def cancel_booking_at_contact(message: Message, state: FSMContext):
    data = await state.get_data()
    slot_id = data.get("slot_id")
    if slot_id:
        task = _hold_tasks.pop(slot_id, None)
        if task:
            task.cancel()
        await release_slot(slot_id)
    await state.clear()
    await message.answer("❌ Запись отменена. Слот освобождён.", reply_markup=main_menu_kb())


# ─── Финал: подтверждение ─────────────────────────────────────────────────────

@router.message(BookingStates.waiting_contact, F.contact)
async def confirm_booking(message: Message, state: FSMContext):
    phone = message.contact.phone_number
    await update_user_phone(message.from_user.id, phone)

    data = await state.get_data()
    service = await get_service_by_id(data["service_id"])
    master = await get_master_by_id(data["master_id"])
    slot = await get_slot_by_id(data["slot_id"])

    if not slot:
        await message.answer(
            "❌ Слот уже недоступен. Пожалуйста, начните запись заново.",
            reply_markup=main_menu_kb(),
        )
        await state.clear()
        return

    slot_time = slot.start_time.strftime("%d.%m.%Y в %H:%M")
    await state.set_state(BookingStates.confirming)
    await message.answer(
        "📋 <b>Проверьте вашу запись:</b>\n\n"
        f"💅 Услуга: <b>{service.name}</b>\n"
        f"👩‍🎨 Мастер: <b>{master.user.full_name}</b>\n"
        f"📅 Время: <b>{slot_time}</b>\n"
        f"💰 Стоимость: <b>{service.price} ₽</b>\n"
        f"📞 Телефон: <b>{phone}</b>\n\n"
        "Всё верно?",
        reply_markup=confirm_booking_kb(),
        parse_mode="HTML",
    )


@router.callback_query(BookingStates.confirming, F.data == "confirm_booking")
async def finalize_booking(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    user = await get_user_by_tg_id(callback.from_user.id)
    slot_id = data["slot_id"]

    task = _hold_tasks.pop(slot_id, None)
    if task:
        task.cancel()

    await book_slot(slot_id)
    appointment = await create_appointment(
        client_id=user.id,
        master_id=data["master_id"],
        service_id=data["service_id"],
        slot_id=slot_id,
    )

    await state.clear()
    await callback.message.edit_text(
        "✅ <b>Запись успешно создана!</b>\n\n"
        "Мастер подтвердит вашу запись в ближайшее время.\n"
        "Мы напомним вам за 2 часа до визита. 💅",
        parse_mode="HTML",
    )
    await callback.message.answer("Главное меню:", reply_markup=main_menu_kb())
    await notify_master_new_appointment(callback.bot, appointment.id)
    await callback.answer()


@router.callback_query(BookingStates.confirming, F.data == "cancel_booking")
async def cancel_booking(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    slot_id = data.get("slot_id")
    if slot_id:
        task = _hold_tasks.pop(slot_id, None)
        if task:
            task.cancel()
        await release_slot(slot_id)
    await state.clear()
    await callback.message.edit_text("❌ Запись отменена. Слот освобождён.")
    await callback.message.answer("Главное меню:", reply_markup=main_menu_kb())
    await callback.answer()
