"""
Панель администратора — полностью inline-навигация.
Всё управление происходит внутри одного сообщения (edit_text).
"""
from datetime import datetime
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from data.config import ADMIN_IDS, SUPER_ADMIN_ID
from data.states import AdminStates
from database.requests import (
    get_master_services, add_master_service, get_service_by_id,
    add_master, add_service, add_slot,
    get_all_masters, get_all_services, get_all_slots,
    get_user_by_tg_id, get_user_by_username, ban_user, get_master_by_user_id,
    get_all_admins, set_admin,
    get_all_appointments, delete_master, delete_slot, delete_service,
    cancel_appointment, get_appointment_by_id,
    get_slots_by_master_id, get_stats,
)
from keyboards.admin_inline import (
    admin_manage_section_kb, admin_delete_admin_kb,
    admin_services_for_slot_kb,
    admin_main_kb,
    admin_masters_section_kb, admin_masters_list_kb, admin_masters_delete_kb,
    admin_services_section_kb, admin_services_list_kb, admin_services_delete_kb,
    admin_slots_section_kb, admin_slots_list_kb,
    admin_slot_pick_master_kb, admin_slot_pick_master_del_kb, admin_slots_of_master_del_kb,
    admin_appointments_section_kb, admin_appointments_cancel_kb,
    admin_mailing_confirm_kb, admin_back_home_kb,
)
from keyboards.reply import main_menu_kb, remove_kb
from utils.validators import parse_datetime
from utils.helpers import fmt_client

router = Router()

# ── Текст главной панели ──────────────────────────────────────────────────────
PANEL_HEADER = (
    "🛠 <b>Панель администратора</b>\n"
    "─────────────────────────\n"
    "Выберите раздел:"
)


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


# ══════════════════════════════════════════════════════════════════════════════
# ОТКРЫТИЕ ПАНЕЛИ
# ══════════════════════════════════════════════════════════════════════════════

@router.message(Command("admin"))
async def admin_panel(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Доступ запрещён.")
        return
    await state.clear()
    stats = await get_stats()
    header = (
        "🛠 <b>Панель администратора</b>\n"
        "─────────────────────────\n"
        f"👥 Мастеров: <b>{stats['masters']}</b>  "
        f"💅 Услуг: <b>{stats['services']}</b>\n"
        f"📅 Слотов: <b>{stats['slots_free']}/{stats['slots_total']}</b> свободно  "
        f"📋 Записей: <b>{stats['pending'] + stats['confirmed']}</b> активных\n"
        "─────────────────────────\n"
        "Выберите раздел:"
    )
    await message.answer(header, reply_markup=admin_main_kb(), parse_mode="HTML")


# ── Возврат в главное меню панели (callback) ──────────────────────────────────
@router.callback_query(F.data == "adm:home")
async def adm_home(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    stats = await get_stats()
    header = (
        "🛠 <b>Панель администратора</b>\n"
        "─────────────────────────\n"
        f"👥 Мастеров: <b>{stats['masters']}</b>  "
        f"💅 Услуг: <b>{stats['services']}</b>\n"
        f"📅 Слотов: <b>{stats['slots_free']}/{stats['slots_total']}</b> свободно  "
        f"📋 Записей: <b>{stats['pending'] + stats['confirmed']}</b> активных\n"
        "─────────────────────────\n"
        "Выберите раздел:"
    )
    await callback.message.edit_text(header, reply_markup=admin_main_kb(), parse_mode="HTML")
    await callback.answer()


# ── Заглушка для кнопок-отображений (без действия) ───────────────────────────
@router.callback_query(F.data == "adm:noop")
async def adm_noop(callback: CallbackQuery):
    await callback.answer()


# ══════════════════════════════════════════════════════════════════════════════
# РАЗДЕЛ: МАСТЕРА
# ══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data == "adm:masters")
async def adm_masters(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        "👥 <b>Мастера</b>\n─────────────────────────\nЧто хотите сделать?",
        reply_markup=admin_masters_section_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "adm:masters_list")
async def adm_masters_list(callback: CallbackQuery):
    masters = await get_all_masters()
    if not masters:
        await callback.answer("Мастеров пока нет", show_alert=True)
        return
    lines = "\n".join(
        f"  {i+1}. <b>{m.user.full_name}</b>{(' @'+m.user.username) if m.user.username else ''} — {m.specialization}"
        for i, m in enumerate(masters)
    )
    await callback.message.edit_text(
        f"👥 <b>Мастера ({len(masters)})</b>\n─────────────────────────\n{lines}",
        reply_markup=admin_masters_list_kb(masters),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "adm:master_add")
async def adm_master_add(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStates.adding_master_user_id)
    await callback.message.edit_text(
        "👤 <b>Добавление мастера</b>\n─────────────────────────\n"
        "Введите <b>@username</b> или <b>Telegram ID</b> пользователя.\n\n"
        "<i>Пользователь должен был написать боту /start</i>\n\n"
        "Для отмены: /cancel",
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "adm:master_del")
async def adm_master_del(callback: CallbackQuery):
    masters = await get_all_masters()
    if not masters:
        await callback.answer("Мастеров нет", show_alert=True)
        return
    await callback.message.edit_text(
        "🗑 <b>Удаление мастера</b>\n─────────────────────────\nВыберите кого удалить:",
        reply_markup=admin_masters_delete_kb(masters),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("adm:del_master:"))
async def adm_del_master_confirm(callback: CallbackQuery):
    master_id = int(callback.data.split(":")[2])
    result = await delete_master(master_id)
    if result:
        await callback.message.edit_text(
            "✅ <b>Мастер удалён</b>\n"
            "─────────────────────────\n"
            "<i>Все его слоты удалены, активные записи отменены.</i>",
            reply_markup=admin_back_home_kb(),
            parse_mode="HTML",
        )
    else:
        await callback.answer("❌ Мастер не найден или уже удалён", show_alert=True)
        return
    await callback.answer()


# ══════════════════════════════════════════════════════════════════════════════
# РАЗДЕЛ: УСЛУГИ
# ══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data == "adm:services")
async def adm_services(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        "💅 <b>Услуги</b>\n─────────────────────────\nЧто хотите сделать?",
        reply_markup=admin_services_section_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "adm:services_list")
async def adm_services_list(callback: CallbackQuery):
    services = await get_all_services()
    if not services:
        await callback.answer("Услуг пока нет", show_alert=True)
        return
    lines = "\n".join(
        f"  {i+1}. <b>{s.name}</b> — {s.price} ₽, {s.duration} мин"
        for i, s in enumerate(services)
    )
    await callback.message.edit_text(
        f"💅 <b>Услуги ({len(services)})</b>\n─────────────────────────\n{lines}",
        reply_markup=admin_services_list_kb(services),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "adm:service_add")
async def adm_service_add(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStates.adding_service_name)
    await callback.message.edit_text(
        "➕ <b>Добавление услуги</b>\n─────────────────────────\n"
        "Введите <b>название</b> услуги:\n\nДля отмены: /cancel",
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "adm:service_del")
async def adm_service_del(callback: CallbackQuery):
    services = await get_all_services()
    if not services:
        await callback.answer("Услуг нет", show_alert=True)
        return
    await callback.message.edit_text(
        "🗑 <b>Удаление услуги</b>\n─────────────────────────\nВыберите что удалить:",
        reply_markup=admin_services_delete_kb(services),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("adm:del_service:"))
async def adm_del_service_confirm(callback: CallbackQuery):
    service_id = int(callback.data.split(":")[2])
    result = await delete_service(service_id)
    if result:
        await callback.message.edit_text(
            "✅ <b>Услуга удалена</b>\n"
            "─────────────────────────\n"
            "<i>Активные записи с этой услугой отменены.</i>",
            reply_markup=admin_back_home_kb(),
            parse_mode="HTML",
        )
    else:
        await callback.answer("❌ Услуга не найдена или уже удалена", show_alert=True)
        return
    await callback.answer()


# ══════════════════════════════════════════════════════════════════════════════
# РАЗДЕЛ: СЛОТЫ
# ══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data == "adm:slots")
async def adm_slots(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        "📅 <b>Слоты</b>\n─────────────────────────\nЧто хотите сделать?",
        reply_markup=admin_slots_section_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "adm:slots_list")
async def adm_slots_list(callback: CallbackQuery):
    slots = await get_all_slots()
    if not slots:
        await callback.answer("Слотов нет", show_alert=True)
        return
    await callback.message.edit_text(
        f"📅 <b>Все слоты ({len(slots)})</b>\n─────────────────────────",
        reply_markup=admin_slots_list_kb(slots),
        parse_mode="HTML",
    )
    await callback.answer()


# ── Добавление слота: выбор мастера ───────────────────────────────────────────
@router.callback_query(F.data == "adm:slot_add")
async def adm_slot_add(callback: CallbackQuery, state: FSMContext):
    masters = await get_all_masters()
    if not masters:
        await callback.answer("Сначала добавьте мастеров", show_alert=True)
        return
    await state.set_state(AdminStates.choosing_master_for_slot)
    await callback.message.edit_text(
        "📅 <b>Добавление слота</b>\n─────────────────────────\n"
        "Шаг 1/3: Выберите мастера:",
        reply_markup=admin_slot_pick_master_kb(masters, back_cb="adm:slots"),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(AdminStates.choosing_master_for_slot, F.data.startswith("adm:slot_master:"))
async def adm_slot_master_chosen(callback: CallbackQuery, state: FSMContext):
    master_id = int(callback.data.split(":")[2])
    await state.update_data(slot_master_id=master_id)

    # Показываем услуги этого мастера
    services = await get_master_services(master_id)
    all_services = await get_all_services()

    if not all_services:
        await callback.answer("Сначала добавьте услуги", show_alert=True)
        return

    await state.set_state(AdminStates.choosing_service_for_slot)
    await callback.message.edit_text(
        "📅 <b>Добавление слота</b>\n─────────────────────────\n"
        "Шаг 2/3: Выберите услугу для слота:\n\n"
        "<i>Клиент увидит этот слот только при выборе этой услуги</i>",
        reply_markup=admin_services_for_slot_kb(all_services, master_services=services),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(AdminStates.choosing_service_for_slot, F.data.startswith("adm:slot_service:"))
async def adm_slot_service_chosen(callback: CallbackQuery, state: FSMContext):
    service_id = int(callback.data.split(":")[2])
    service = await get_service_by_id(service_id)
    if not service:
        await callback.answer("Услуга не найдена", show_alert=True)
        return

    data = await state.get_data()
    master_id = data["slot_master_id"]

    # Если мастер ещё не связан с этой услугой — автоматически добавляем
    await add_master_service(master_id, service_id)

    await state.update_data(slot_service_id=service_id)
    await state.set_state(AdminStates.entering_slot_date)
    await callback.message.edit_text(
        f"✅ Услуга: <b>{service.name}</b>\n\n"
        "📅 <b>Добавление слота</b>\n─────────────────────────\n"
        "Шаг 3/3: Введите дату и время <b>начала</b>:\n\n"
        "Формат: <code>25.03.2026 10:00</code>\n\n"
        "Для отмены: /cancel",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(AdminStates.entering_slot_date)
async def adm_slot_date(message: Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer(PANEL_HEADER, reply_markup=admin_main_kb(), parse_mode="HTML")
        return
    dt = parse_datetime(message.text.strip())
    if not dt:
        await message.answer(
            "❌ Неверный формат или дата в прошлом.\n"
            "Формат: <code>25.03.2026 10:00</code>",
            parse_mode="HTML",
        )
        return
    await state.update_data(slot_start=dt.isoformat())
    await state.set_state(AdminStates.entering_slot_time)
    await message.answer(
        f"✅ Начало: <b>{dt.strftime('%d.%m.%Y %H:%M')}</b>\n\n"
        "Шаг 3/3: Введите время <b>окончания</b>:\n\n"
        "Формат: <code>25.03.2026 11:00</code>\n\n"
        "Для отмены: /cancel",
        parse_mode="HTML",
    )


@router.message(AdminStates.entering_slot_time)
async def adm_slot_time(message: Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer(PANEL_HEADER, reply_markup=admin_main_kb(), parse_mode="HTML")
        return
    dt_end = parse_datetime(message.text.strip())
    if not dt_end:
        await message.answer(
            "❌ Неверный формат или дата в прошлом.\n"
            "Формат: <code>25.03.2026 11:00</code>",
            parse_mode="HTML",
        )
        return
    data = await state.get_data()
    dt_start = datetime.fromisoformat(data["slot_start"])
    if dt_end <= dt_start:
        await message.answer("❌ Время окончания должно быть позже начала.")
        return
    await add_slot(
        master_id=data["slot_master_id"],
        start_time=dt_start,
        end_time=dt_end,
        service_id=data.get("slot_service_id"),
    )
    await state.clear()
    await message.answer(
        "✅ <b>Слот добавлен!</b>",
        reply_markup=admin_main_kb(),
        parse_mode="HTML",
    )


# ── Удаление слота: выбор мастера → выбор слота ───────────────────────────────
@router.callback_query(F.data == "adm:slot_del")
async def adm_slot_del(callback: CallbackQuery, state: FSMContext):
    masters = await get_all_masters()
    if not masters:
        await callback.answer("Мастеров нет", show_alert=True)
        return
    await state.set_state(AdminStates.deleting_slot_choose_master)
    await callback.message.edit_text(
        "🗑 <b>Удаление слота</b>\n─────────────────────────\n"
        "Шаг 1/2: Выберите мастера:",
        reply_markup=admin_slot_pick_master_del_kb(masters),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(AdminStates.deleting_slot_choose_master, F.data.startswith("adm:del_slot_master:"))
async def adm_del_slot_master_chosen(callback: CallbackQuery, state: FSMContext):
    master_id = int(callback.data.split(":")[2])
    slots = await get_slots_by_master_id(master_id)
    await state.clear()
    if not slots:
        await callback.answer("У этого мастера нет слотов", show_alert=True)
        return
    await callback.message.edit_text(
        "🗑 <b>Удаление слота</b>\n─────────────────────────\n"
        "Шаг 2/2: Выберите слот:",
        reply_markup=admin_slots_of_master_del_kb(slots),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("adm:del_slot:"))
async def adm_del_slot_confirm(callback: CallbackQuery):
    slot_id = int(callback.data.split(":")[2])
    result = await delete_slot(slot_id)
    if result:
        await callback.message.edit_text(
            "✅ <b>Слот удалён</b>\n─────────────────────────",
            reply_markup=admin_back_home_kb(),
            parse_mode="HTML",
        )
    else:
        await callback.answer("❌ Слот не найден или уже удалён", show_alert=True)
        return
    await callback.answer()


# ══════════════════════════════════════════════════════════════════════════════
# РАЗДЕЛ: ЗАПИСИ
# ══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data == "adm:appointments")
async def adm_appointments(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        "📋 <b>Записи</b>\n─────────────────────────\nЧто хотите сделать?",
        reply_markup=admin_appointments_section_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "adm:appointments_list")
async def adm_appointments_list(callback: CallbackQuery):
    appointments = await get_all_appointments()
    if not appointments:
        await callback.answer("Записей нет", show_alert=True)
        return

    STATUS_EMOJI = {"pending": "⏳", "confirmed": "✅", "cancelled": "❌", "completed": "🏁"}
    lines = []
    for a in appointments[:20]:  # максимум 20 чтобы не переполнить
        slot_time = a.slot.start_time.strftime("%d.%m %H:%M") if a.slot else "—"
        client_tag = fmt_client(a.client)
        emoji = STATUS_EMOJI.get(a.status.value, "•")
        lines.append(
            f"{emoji} <b>{slot_time}</b>  ·  {client_tag}\n"
            f"   👩‍🎨 {a.master.user.full_name}  ·  💅 {a.service.name}"
        )

    suffix = f"\n\n<i>Показано 20 из {len(appointments)}</i>" if len(appointments) > 20 else ""
    await callback.message.edit_text(
        f"📋 <b>Записи ({len(appointments)})</b>\n"
        f"─────────────────────────\n"
        + "\n\n".join(lines) + suffix,
        reply_markup=admin_appointments_section_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "adm:appointment_cancel")
async def adm_appointment_cancel(callback: CallbackQuery):
    appointments = await get_all_appointments()
    active = [a for a in appointments if a.status.value in ("pending", "confirmed")]
    if not active:
        await callback.answer("Активных записей нет", show_alert=True)
        return
    await callback.message.edit_text(
        "🚫 <b>Отмена записи</b>\n─────────────────────────\nВыберите запись:",
        reply_markup=admin_appointments_cancel_kb(active),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("adm:cancel_app:"))
async def adm_cancel_app_reason(callback: CallbackQuery, state: FSMContext):
    appointment_id = int(callback.data.split(":")[2])
    await state.update_data(cancel_appointment_id=appointment_id)
    await state.set_state(AdminStates.cancel_reason)
    await callback.message.edit_text(
        "🚫 <b>Отмена записи</b>\n─────────────────────────\n"
        "Введите причину отмены — она будет отправлена клиенту и мастеру:\n\n"
        "Для отмены: /cancel",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(AdminStates.cancel_reason)
async def adm_cancel_app_do(message: Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer(PANEL_HEADER, reply_markup=admin_main_kb(), parse_mode="HTML")
        return
    data = await state.get_data()
    appointment_id = data["cancel_appointment_id"]
    reason = message.text.strip()

    appointment = await get_appointment_by_id(appointment_id)
    if appointment:
        await cancel_appointment(appointment_id)
        client_tag = fmt_client(appointment.client)
        slot_time = appointment.slot.start_time.strftime("%d.%m.%Y %H:%M") if appointment.slot else "—"
        try:
            await message.bot.send_message(
                appointment.client.tg_id,
                f"❌ <b>Ваша запись отменена администратором</b>\n\n"
                f"📅 {slot_time}\n"
                f"💅 {appointment.service.name}\n\n"
                f"📝 Причина: {reason}",
                parse_mode="HTML",
            )
        except Exception:
            pass
        try:
            await message.bot.send_message(
                appointment.master.user.tg_id,
                f"❌ <b>Запись отменена администратором</b>\n\n"
                f"👤 {client_tag}\n"
                f"📅 {slot_time}\n"
                f"📝 Причина: {reason}",
                parse_mode="HTML",
            )
        except Exception:
            pass

    await state.clear()
    await message.answer(
        "✅ <b>Запись отменена, уведомления отправлены</b>",
        reply_markup=admin_main_kb(),
        parse_mode="HTML",
    )


# ══════════════════════════════════════════════════════════════════════════════
# ДОБАВЛЕНИЕ МАСТЕРА (FSM)
# ══════════════════════════════════════════════════════════════════════════════

@router.message(AdminStates.adding_master_user_id)
async def adm_master_add_id(message: Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer(PANEL_HEADER, reply_markup=admin_main_kb(), parse_mode="HTML")
        return

    raw = message.text.strip()

    # Пробуем найти по @username
    if raw.startswith("@") or not raw.lstrip("-").isdigit():
        user = await get_user_by_username(raw)
    else:
        # Числовой ID
        try:
            user = await get_user_by_tg_id(int(raw))
        except ValueError:
            user = None

    if not user:
        await message.answer(
            "❌ Пользователь не найден.\n"
            "<i>Убедитесь что он написал боту /start, и проверьте @username или ID.</i>",
            parse_mode="HTML",
        )
        return

    data = await state.get_data()

    # Режим добавления администратора
    if data.get("admin_add_mode"):
        await set_admin(user.tg_id, True)
        if user.tg_id not in ADMIN_IDS:
            ADMIN_IDS.append(user.tg_id)
        await state.clear()
        tg_tag = f" (@{user.username})" if user.username else ""
        await message.answer(
            f"✅ <b>{user.full_name}</b>{tg_tag} назначен администратором.",
            reply_markup=admin_main_kb(),
            parse_mode="HTML",
        )
        return

    await state.update_data(master_user_id=user.id)
    await state.set_state(AdminStates.adding_master_spec)
    tg_tag = f" (@{user.username})" if user.username else ""
    await message.answer(
        f"✅ Найден: <b>{user.full_name}</b>{tg_tag}\n\n"
        "Введите <b>специализацию</b> мастера:\n\n"
        "Для отмены: /cancel",
        parse_mode="HTML",
    )


@router.message(AdminStates.adding_master_spec)
async def adm_master_add_spec(message: Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer(PANEL_HEADER, reply_markup=admin_main_kb(), parse_mode="HTML")
        return
    data = await state.get_data()
    result = await add_master(user_id=data["master_user_id"], specialization=message.text.strip())
    await state.clear()
    if result is None:
        await message.answer(
            "⚠️ Этот пользователь уже является мастером.",
            reply_markup=admin_main_kb(),
        )
    else:
        await message.answer(
            "✅ <b>Мастер добавлен!</b>",
            reply_markup=admin_main_kb(),
            parse_mode="HTML",
        )


# ══════════════════════════════════════════════════════════════════════════════
# ДОБАВЛЕНИЕ УСЛУГИ (FSM)
# ══════════════════════════════════════════════════════════════════════════════

@router.message(AdminStates.adding_service_name)
async def adm_service_add_name(message: Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer(PANEL_HEADER, reply_markup=admin_main_kb(), parse_mode="HTML")
        return
    await state.update_data(service_name=message.text.strip())
    await state.set_state(AdminStates.adding_service_price)
    await message.answer(
        f"✅ Название: <b>{message.text.strip()}</b>\n\n"
        "Введите <b>цену</b> в ₽:\n\nДля отмены: /cancel",
        parse_mode="HTML",
    )


@router.message(AdminStates.adding_service_price)
async def adm_service_add_price(message: Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer(PANEL_HEADER, reply_markup=admin_main_kb(), parse_mode="HTML")
        return
    try:
        price = int(message.text.strip())
        if price <= 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ Введите целое положительное число:")
        return
    await state.update_data(service_price=price)
    await state.set_state(AdminStates.adding_service_duration)
    await message.answer(
        f"✅ Цена: <b>{price} ₽</b>\n\n"
        "Введите <b>длительность</b> в минутах:\n\nДля отмены: /cancel",
        parse_mode="HTML",
    )


@router.message(AdminStates.adding_service_duration)
async def adm_service_add_duration(message: Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer(PANEL_HEADER, reply_markup=admin_main_kb(), parse_mode="HTML")
        return
    try:
        duration = int(message.text.strip())
        if duration <= 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ Введите целое положительное число:")
        return
    data = await state.get_data()
    await add_service(name=data["service_name"], price=data["service_price"], duration=duration)
    await state.clear()
    await message.answer(
        "✅ <b>Услуга добавлена!</b>",
        reply_markup=admin_main_kb(),
        parse_mode="HTML",
    )


# ══════════════════════════════════════════════════════════════════════════════
# РАЗДЕЛ: РАССЫЛКА (переключение на mailing.py через callback)
# ══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data == "adm:mailing")
async def adm_mailing(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStates.mailing_text)
    await callback.message.edit_text(
        "📢 <b>Рассылка клиентам</b>\n─────────────────────────\n"
        "Введите текст сообщения.\n"
        "<i>Поддерживается HTML-разметка: &lt;b&gt;, &lt;i&gt;, &lt;a&gt;</i>\n\n"
        "Для отмены: /cancel",
        parse_mode="HTML",
    )
    await callback.answer()



# ══════════════════════════════════════════════════════════════════════════════
# РАЗДЕЛ: АДМИНИСТРАТОРЫ (только SUPER_ADMIN)
# ══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data == "adm:admins")
async def adm_admins(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    is_super = callback.from_user.id == SUPER_ADMIN_ID
    admins = await get_all_admins()
    count = len(admins)
    note = "" if is_super else "\n<i>Просмотр. Управление — только у главного администратора.</i>"
    await callback.message.edit_text(
        f"🔑 <b>Администраторы ({count})</b>\n─────────────────────────{note}\n\nЧто хотите сделать?",
        reply_markup=admin_manage_section_kb(is_super=is_super),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "adm:admins_list")
async def adm_admins_list(callback: CallbackQuery):
    admins = await get_all_admins()
    if not admins:
        await callback.answer("Администраторов нет", show_alert=True)
        return
    lines = []
    for u in admins:
        tag = f" @{u.username}" if u.username else ""
        crown = " 👑" if u.tg_id == SUPER_ADMIN_ID else ""
        lines.append(f"  • <b>{u.full_name}</b>{tag}{crown}")
    await callback.message.edit_text(
        f"🔑 <b>Администраторы ({len(admins)})</b>\n"
        f"─────────────────────────\n"
        + "\n".join(lines) +
        "\n\n<i>👑 — главный администратор</i>",
        reply_markup=admin_manage_section_kb(is_super=callback.from_user.id == SUPER_ADMIN_ID),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "adm:admin_add")
async def adm_admin_add(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id != SUPER_ADMIN_ID:
        await callback.answer("⛔ Только главный администратор может добавлять других.", show_alert=True)
        return
    await state.set_state(AdminStates.adding_master_user_id)  # переиспользуем состояние ввода ID
    await state.update_data(admin_add_mode=True)
    await callback.message.edit_text(
        "🔑 <b>Добавление администратора</b>\n─────────────────────────\n"
        "Введите <b>@username</b> или <b>Telegram ID</b> пользователя.\n\n"
        "<i>Пользователь должен был написать боту /start</i>\n\n"
        "Для отмены: /cancel",
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "adm:admin_del")
async def adm_admin_del(callback: CallbackQuery):
    if callback.from_user.id != SUPER_ADMIN_ID:
        await callback.answer("⛔ Только главный администратор может удалять других.", show_alert=True)
        return
    admins = await get_all_admins()
    deletable = [u for u in admins if u.tg_id != SUPER_ADMIN_ID]
    if not deletable:
        await callback.answer("Нет администраторов для удаления", show_alert=True)
        return
    await callback.message.edit_text(
        "🗑 <b>Удаление администратора</b>\n─────────────────────────\nВыберите кого удалить:",
        reply_markup=admin_delete_admin_kb(admins, super_id=SUPER_ADMIN_ID),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("adm:del_admin:"))
async def adm_del_admin_confirm(callback: CallbackQuery):
    if callback.from_user.id != SUPER_ADMIN_ID:
        await callback.answer("⛔ Нет прав.", show_alert=True)
        return
    tg_id = int(callback.data.split(":")[2])
    if tg_id == SUPER_ADMIN_ID:
        await callback.answer("❌ Нельзя удалить главного администратора.", show_alert=True)
        return
    result = await set_admin(tg_id, False)
    # Убираем из ADMIN_IDS если есть
    if tg_id in ADMIN_IDS:
        ADMIN_IDS.remove(tg_id)
    if result:
        await callback.message.edit_text(
            "✅ <b>Администратор удалён</b>\n─────────────────────────",
            reply_markup=admin_back_home_kb(),
            parse_mode="HTML",
        )
    else:
        await callback.answer("❌ Пользователь не найден", show_alert=True)
        return
    await callback.answer()


# ══════════════════════════════════════════════════════════════════════════════
# БАН
# ══════════════════════════════════════════════════════════════════════════════

@router.message(Command("ban"))
async def ban_user_cmd(message: Message):
    if not is_admin(message.from_user.id):
        return
    args = message.text.split()
    if len(args) < 2:
        await message.answer("Использование: /ban &lt;tg_id&gt;", parse_mode="HTML")
        return
    try:
        await ban_user(int(args[1]), True)
        await message.answer(f"✅ Пользователь <code>{args[1]}</code> заблокирован.", parse_mode="HTML")
    except ValueError:
        await message.answer("❌ Неверный ID.")


@router.message(Command("unban"))
async def unban_user_cmd(message: Message):
    if not is_admin(message.from_user.id):
        return
    args = message.text.split()
    if len(args) < 2:
        await message.answer("Использование: /unban &lt;tg_id&gt;", parse_mode="HTML")
        return
    try:
        await ban_user(int(args[1]), False)
        await message.answer(f"✅ Пользователь <code>{args[1]}</code> разблокирован.", parse_mode="HTML")
    except ValueError:
        await message.answer("❌ Неверный ID.")


# ══════════════════════════════════════════════════════════════════════════════
# 🏠 ГЛАВНОЕ МЕНЮ (reply — для выхода из любого состояния)
# ══════════════════════════════════════════════════════════════════════════════

@router.message(F.text == "🏠 Главное меню")
async def back_to_main(message: Message, state: FSMContext):
    await state.clear()
    user = await get_user_by_tg_id(message.from_user.id)
    is_master = False
    if user:
        from database.requests import get_master_by_user_id
        master = await get_master_by_user_id(user.id)
        is_master = master is not None
    from keyboards.reply import main_menu_kb
    await message.answer("🏠 Главное меню", reply_markup=main_menu_kb(is_master=is_master))
