from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from data.states import MasterStates, MasterPortfolioStates
from database.requests import (
    get_master_by_tg_id, get_master_appointments,
    update_appointment_status, get_appointment_by_id, cancel_appointment,
    get_master_portfolio, add_portfolio_photo, delete_portfolio_photo,
)
from database.models import AppointmentStatus
from keyboards.inline import master_cancel_with_reason_kb, master_portfolio_manage_kb, master_portfolio_delete_kb
from keyboards.reply import master_menu_kb
from utils.helpers import fmt_client

router = Router()




# ─── Кабинет мастера ──────────────────────────────────────────────────────────

@router.message(F.text == "👩‍🎨 Мой кабинет")
async def master_cabinet(message: Message):
    master = await get_master_by_tg_id(message.from_user.id)
    if not master:
        await message.answer("У вас нет доступа к кабинету мастера.")
        return

    appointments = await get_master_appointments(master.id)
    if not appointments:
        await message.answer(
            f"👩‍🎨 <b>Кабинет мастера</b>\n"
            f"Специализация: {master.specialization}\n\n"
            "📭 Нет активных записей.",
            reply_markup=master_menu_kb(),
            parse_mode="HTML",
        )
        return

    text = f"👩‍🎨 <b>Кабинет мастера</b>\n\n📋 <b>Ваши записи ({len(appointments)}):</b>\n\n"
    for app in appointments:
        slot_time = app.slot.start_time.strftime("%d.%m %H:%M") if app.slot else "—"
        status = "🟡" if app.status == AppointmentStatus.pending else "🟢"
        client_tag = fmt_client(app.client)
        text += (
            f"{status} <b>{slot_time}</b>\n"
            f"👤 {client_tag}\n"
            f"💅 {app.service.name}\n"
            f"📞 {app.client.phone or '—'}\n\n"
        )

    await message.answer(text, reply_markup=master_menu_kb(), parse_mode="HTML")


# ─── Подтверждение записи мастером ────────────────────────────────────────────

@router.callback_query(F.data.startswith("master_confirm:"))
async def master_confirm_appointment(callback: CallbackQuery):
    appointment_id = int(callback.data.split(":")[1])
    appointment = await get_appointment_by_id(appointment_id)

    if not appointment:
        await callback.answer("❌ Запись не найдена.", show_alert=True)
        return

    # Защита от двойного подтверждения
    if appointment.status != AppointmentStatus.pending:
        await callback.answer(
            f"⚠️ Запись уже обработана: {appointment.status.value}",
            show_alert=True,
        )
        return

    await update_appointment_status(appointment_id, AppointmentStatus.confirmed)
    client_tag = fmt_client(appointment.client)

    await callback.message.edit_text(f"✅ Запись подтверждена!\n👤 {client_tag}")

    try:
        slot_time = appointment.slot.start_time.strftime("%d.%m.%Y %H:%M") if appointment.slot else "—"
        await callback.bot.send_message(
            appointment.client.tg_id,
            f"✅ <b>Ваша запись подтверждена!</b>\n\n"
            f"📅 {slot_time}\n"
            f"💅 {appointment.service.name}\n"
            f"👩‍🎨 {appointment.master.user.full_name}",
            parse_mode="HTML",
        )
    except Exception:
        pass

    await callback.answer("✅ Подтверждено!")


# ─── Отмена с причиной ────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("master_cancel_reason:"))
async def master_cancel_start(callback: CallbackQuery, state: FSMContext):
    appointment_id = int(callback.data.split(":")[1])

    appointment = await get_appointment_by_id(appointment_id)
    if not appointment:
        await callback.answer("❌ Запись не найдена.", show_alert=True)
        return

    if appointment.status == AppointmentStatus.cancelled:
        await callback.answer("⚠️ Запись уже отменена.", show_alert=True)
        return

    await state.update_data(cancel_appointment_id=appointment_id)
    await state.set_state(MasterStates.entering_cancel_reason)
    await callback.message.edit_text(
        "Введите причину отмены (будет отправлена клиенту):\n\nДля отмены без причины напишите /cancel"
    )
    await callback.answer()


@router.message(MasterStates.entering_cancel_reason)
async def master_cancel_with_reason(message: Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("❌ Отменено.", reply_markup=master_menu_kb())
        return

    data = await state.get_data()
    appointment_id = data["cancel_appointment_id"]
    reason = message.text.strip()

    appointment = await get_appointment_by_id(appointment_id)
    if appointment:
        await cancel_appointment(appointment_id)
        try:
            slot_time = appointment.slot.start_time.strftime("%d.%m.%Y %H:%M") if appointment.slot else "—"
            await message.bot.send_message(
                appointment.client.tg_id,
                f"❌ <b>Ваша запись отменена мастером</b>\n\n"
                f"📅 {slot_time}\n"
                f"💅 {appointment.service.name}\n\n"
                f"📝 Причина: {reason}\n\n"
                "Пожалуйста, выберите другое время.",
                parse_mode="HTML",
            )
        except Exception:
            pass

    await state.clear()
    await message.answer("✅ Запись отменена, клиент уведомлён!", reply_markup=master_menu_kb())


# ─── Старый обработчик master_cancel (без причины, для совместимости) ─────────

@router.callback_query(F.data.startswith("master_cancel:"))
async def master_cancel_old(callback: CallbackQuery):
    appointment_id = int(callback.data.split(":")[1])
    appointment = await get_appointment_by_id(appointment_id)

    if not appointment:
        await callback.answer("❌ Запись не найдена.", show_alert=True)
        return

    await cancel_appointment(appointment_id)
    await callback.message.edit_text("❌ Запись отменена.")

    try:
        await callback.bot.send_message(
            appointment.client.tg_id,
            "❌ <b>Ваша запись отменена мастером.</b>\n\nВыберите другое время.",
            parse_mode="HTML",
        )
    except Exception:
        pass

    await callback.answer("❌ Отменено!")


# ══════════════════════════════════════════════════════════════════════════════
# ПОРТФОЛИО МАСТЕРА
# ══════════════════════════════════════════════════════════════════════════════

@router.message(F.text == "📸 Моё портфолио")
async def master_portfolio(message: Message):
    master = await get_master_by_tg_id(message.from_user.id)
    if not master:
        await message.answer("У вас нет доступа к кабинету мастера.")
        return

    photos = await get_master_portfolio(master.id)

    if not photos:
        await message.answer(
            "📸 <b>Моё портфолио</b>\n─────────────────────────\n\n"
            "Фотографий пока нет.\n\n"
            "Добавьте первое фото — клиенты увидят ваши работы!",
            reply_markup=master_portfolio_manage_kb(photos),
            parse_mode="HTML",
        )
        return

    await message.answer(
        f"📸 <b>Моё портфолио</b> ({len(photos)} фото)\n─────────────────────────",
        reply_markup=master_portfolio_manage_kb(photos),
        parse_mode="HTML",
    )
    # Показываем все фото медиагруппой (max 10 за раз)
    from aiogram.types import InputMediaPhoto
    media_groups = [photos[i:i+10] for i in range(0, len(photos), 10)]
    for group in media_groups:
        media = [
            InputMediaPhoto(
                media=p.photo_file_id,
                caption=p.caption or "",
            )
            for p in group
        ]
        try:
            await message.answer_media_group(media)
        except Exception:
            pass


# ── Добавление фото ───────────────────────────────────────────────────────────

@router.callback_query(F.data == "portfolio:add")
async def portfolio_add_start(callback: CallbackQuery, state: FSMContext):
    master = await get_master_by_tg_id(callback.from_user.id)
    if not master:
        await callback.answer("Нет доступа.", show_alert=True)
        return
    photos = await get_master_portfolio(master.id)
    if len(photos) >= 20:
        await callback.answer("Максимум 20 фото в портфолио.", show_alert=True)
        return
    await state.update_data(portfolio_master_id=master.id)
    await state.set_state(MasterPortfolioStates.waiting_photo)
    await callback.message.answer(
        "📸 Отправьте фото вашей работы.\n\n"
        "<i>Максимальный размер файла — 10 МБ</i>\n\n"
        "Для отмены: /cancel",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(MasterPortfolioStates.waiting_photo, F.photo)
async def portfolio_got_photo(message: Message, state: FSMContext):
    photo_id = message.photo[-1].file_id  # Берём самое высокое качество
    await state.update_data(portfolio_photo_id=photo_id)
    await state.set_state(MasterPortfolioStates.waiting_caption)
    await message.answer(
        "✅ Фото получено!\n\n"
        "Добавьте подпись к фото (название работы, описание):\n\n"
        "Или отправьте <b>—</b> чтобы пропустить",
        parse_mode="HTML",
    )


@router.message(MasterPortfolioStates.waiting_photo)
async def portfolio_no_photo(message: Message):
    if message.text == "/cancel":
        from aiogram.fsm.context import FSMContext
        return
    await message.answer("❌ Пожалуйста, отправьте фото (не файл, не ссылку).")


@router.message(MasterPortfolioStates.waiting_caption)
async def portfolio_got_caption(message: Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("❌ Отменено.", reply_markup=master_menu_kb())
        return

    data = await state.get_data()
    caption = None if message.text.strip() == "—" else message.text.strip()

    await add_portfolio_photo(
        master_id=data["portfolio_master_id"],
        photo_file_id=data["portfolio_photo_id"],
        caption=caption,
    )
    await state.clear()
    await message.answer(
        "✅ <b>Фото добавлено в портфолио!</b>\n\n"
        "Клиенты увидят его в разделе 📸 Портфолио.",
        reply_markup=master_menu_kb(),
        parse_mode="HTML",
    )


# ── Удаление фото ─────────────────────────────────────────────────────────────

@router.callback_query(F.data == "portfolio:delete_list")
async def portfolio_delete_list(callback: CallbackQuery):
    master = await get_master_by_tg_id(callback.from_user.id)
    if not master:
        await callback.answer("Нет доступа.", show_alert=True)
        return
    photos = await get_master_portfolio(master.id)
    if not photos:
        await callback.answer("Фотографий нет.", show_alert=True)
        return
    await callback.message.answer(
        "🗑 Выберите фото для удаления:",
        reply_markup=master_portfolio_delete_kb(photos),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("portfolio:del:"))
async def portfolio_delete_photo(callback: CallbackQuery):
    photo_id = int(callback.data.split(":")[2])
    master = await get_master_by_tg_id(callback.from_user.id)
    if not master:
        await callback.answer("Нет доступа.", show_alert=True)
        return
    result = await delete_portfolio_photo(photo_id, master.id)
    if result:
        await callback.message.edit_text("✅ Фото удалено из портфолио.")
    else:
        await callback.answer("❌ Фото не найдено.", show_alert=True)
    await callback.answer()


@router.callback_query(F.data == "portfolio:back")
async def portfolio_back(callback: CallbackQuery):
    master = await get_master_by_tg_id(callback.from_user.id)
    photos = await get_master_portfolio(master.id) if master else []
    await callback.message.edit_text(
        f"📸 <b>Моё портфолио</b> ({len(photos)} фото)\n─────────────────────────",
        reply_markup=master_portfolio_manage_kb(photos),
        parse_mode="HTML",
    )
    await callback.answer()
