from datetime import datetime, timedelta, timezone
from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery, ReplyKeyboardRemove

from data.states import BookingStates, RegistrationStates
from database.requests import (
    get_or_create_user, get_master_by_user_id,
    get_client_appointments, cancel_appointment_by_client,
    get_appointment_by_id, get_all_services,
    complete_registration, is_user_registered,
)
from keyboards.reply import main_menu_kb
from keyboards.inline import client_appointments_kb, services_kb
from utils.helpers import fmt_client

router = Router()
MSK = timezone(timedelta(hours=3))


# ══════════════════════════════════════════════════════════════════════════════
# РЕГИСТРАЦИЯ
# ══════════════════════════════════════════════════════════════════════════════

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    user = await get_or_create_user(
        tg_id=message.from_user.id,
        full_name=message.from_user.full_name,
        username=message.from_user.username,
    )

    # Если уже зарегистрирован — сразу в меню
    if user.is_registered:
        master = await get_master_by_user_id(user.id)
        await message.answer(
            f"💅 Привет, <b>{user.full_name}</b>!\n\n"
            "Добро пожаловать в <b>Nail Beauty</b>!\n"
            "Выберите, что вас интересует:",
            reply_markup=main_menu_kb(is_master=master is not None),
            parse_mode="HTML",
        )
        return

    # Новый пользователь — запускаем регистрацию
    await state.set_state(RegistrationStates.waiting_first_name)
    await message.answer(
        "👋 Добро пожаловать в <b>Nail Beauty</b>!\n\n"
        "Для записи нам нужно ваше имя.\n\n"
        "Введите ваше <b>имя</b>:",
        parse_mode="HTML",
        reply_markup=ReplyKeyboardRemove(),
    )


@router.message(RegistrationStates.waiting_first_name)
async def reg_first_name(message: Message, state: FSMContext):
    name = message.text.strip()
    if not name or len(name) < 2 or len(name) > 50:
        await message.answer("❌ Имя должно быть от 2 до 50 символов. Попробуйте ещё раз:")
        return
    if any(ch.isdigit() for ch in name):
        await message.answer("❌ Имя не должно содержать цифры. Попробуйте ещё раз:")
        return
    await state.update_data(first_name=name)
    await state.set_state(RegistrationStates.waiting_last_name)
    await message.answer(
        f"✅ Имя: <b>{name}</b>\n\n"
        "Теперь введите вашу <b>фамилию</b>:",
        parse_mode="HTML",
    )


@router.message(RegistrationStates.waiting_last_name)
async def reg_last_name(message: Message, state: FSMContext):
    last = message.text.strip()
    if not last or len(last) < 2 or len(last) > 50:
        await message.answer("❌ Фамилия должна быть от 2 до 50 символов. Попробуйте ещё раз:")
        return
    if any(ch.isdigit() for ch in last):
        await message.answer("❌ Фамилия не должна содержать цифры. Попробуйте ещё раз:")
        return

    data = await state.get_data()
    full_name = f"{data['first_name']} {last}"
    await complete_registration(message.from_user.id, full_name)
    await state.clear()

    user = await get_or_create_user(
        tg_id=message.from_user.id,
        full_name=full_name,
        username=message.from_user.username,
    )
    master = await get_master_by_user_id(user.id)

    await message.answer(
        f"✅ <b>Регистрация завершена!</b>\n\n"
        f"Добро пожаловать, <b>{full_name}</b>! 💅\n\n"
        "Теперь вы можете записаться на маникюр:",
        reply_markup=main_menu_kb(is_master=master is not None),
        parse_mode="HTML",
    )


# ══════════════════════════════════════════════════════════════════════════════
# ГЛАВНОЕ МЕНЮ
# ══════════════════════════════════════════════════════════════════════════════

async def _require_registration(message: Message) -> bool:
    """Проверяет регистрацию. Если не зарегистрирован — просит нажать /start."""
    registered = await is_user_registered(message.from_user.id)
    if not registered:
        await message.answer(
            "Пожалуйста, сначала пройдите регистрацию.\nНажмите /start",
        )
    return registered


@router.message(F.text == "💅 Услуги и цены")
async def show_services_info(message: Message, state: FSMContext):
    if not await _require_registration(message):
        return
    services = await get_all_services()
    if not services:
        await message.answer("Услуги пока не добавлены. Скоро появятся! 🔜")
        return
    await state.set_state(BookingStates.choosing_service)
    await message.answer(
        "💅 <b>Наши услуги:</b>\n\nВыберите услугу чтобы записаться:",
        reply_markup=services_kb(services),
        parse_mode="HTML",
    )


@router.message(F.text == "📞 Контакты")
async def show_contacts(message: Message):
    await message.answer(
        "📍 <b>Адрес:</b> ул. Примерная, д. 1\n"
        "📞 <b>Телефон:</b> +7 (999) 123-45-67\n"
        "🕐 <b>Режим работы:</b> Пн–Сб, 9:00–20:00\n"
        "📸 <b>Instagram:</b> @nail_beauty_studio",
        parse_mode="HTML",
    )


@router.message(F.text == "📋 Мои записи")
async def show_my_appointments(message: Message):
    if not await _require_registration(message):
        return

    user = await get_or_create_user(
        tg_id=message.from_user.id,
        full_name=message.from_user.full_name,
        username=message.from_user.username,
    )
    appointments = await get_client_appointments(user.id)

    if not appointments:
        await message.answer(
            "📋 У вас пока нет активных записей.\n\n"
            "Нажмите <b>💅 Услуги и цены</b> чтобы записаться!",
            parse_mode="HTML",
        )
        return

    text = "📋 <b>Ваши записи:</b>\n\n"
    for a in appointments:
        slot_time = a.slot.start_time.strftime("%d.%m.%Y %H:%M") if a.slot else "—"
        status = "⏳ Ожидает" if a.status.value == "pending" else "✅ Подтверждена"
        text += (
            f"🔹 <b>{a.service.name}</b>\n"
            f"📅 {slot_time}\n"
            f"👩‍🎨 {a.master.user.full_name}\n"
            f"📊 {status}\n\n"
        )
    text += "⚠️ <i>Отменить можно не позднее чем за 2 часа до визита.</i>"

    await message.answer(
        text,
        reply_markup=client_appointments_kb(appointments),
        parse_mode="HTML",
    )


# ── Отмена записи клиентом ────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("cancel_app:"))
async def cancel_my_appointment(callback: CallbackQuery):
    appointment_id = int(callback.data.split(":")[1])

    appointment = await get_appointment_by_id(appointment_id)
    if not appointment:
        await callback.answer("❌ Запись не найдена.", show_alert=True)
        return

    if appointment.client.tg_id != callback.from_user.id:
        await callback.answer("❌ Это не ваша запись.", show_alert=True)
        return

    if appointment.slot:
        now = datetime.now(MSK).replace(tzinfo=None)
        if appointment.slot.start_time - now < timedelta(hours=2):
            await callback.answer(
                "❌ Отменить можно не позднее чем за 2 часа до визита!",
                show_alert=True,
            )
            return

    success = await cancel_appointment_by_client(appointment_id)
    if success:
        await callback.message.edit_text(
            "✅ <b>Запись отменена!</b>\n\n"
            "Нажмите <b>💅 Услуги и цены</b> чтобы записаться снова.",
            parse_mode="HTML",
        )
        if appointment.master and appointment.master.user:
            client_tag = fmt_client(appointment.client)
            slot_time = appointment.slot.start_time.strftime("%d.%m.%Y %H:%M") if appointment.slot else "—"
            try:
                await callback.bot.send_message(
                    appointment.master.user.tg_id,
                    f"❌ <b>Клиент отменил запись</b>\n\n"
                    f"👤 {client_tag}\n"
                    f"📅 {slot_time}\n"
                    f"💅 {appointment.service.name}",
                    parse_mode="HTML",
                )
            except Exception:
                pass
    else:
        await callback.answer("❌ Не удалось отменить.", show_alert=True)

    await callback.answer()
