import asyncio
import logging
from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from data.config import ADMIN_IDS
from data.states import AdminStates
from database.requests import get_all_clients, get_all_masters_users
from keyboards.admin_inline import (
    admin_mailing_confirm_kb, admin_main_kb, admin_back_home_kb,
    admin_mailing_target_kb,
)

router = Router()
logger = logging.getLogger(__name__)

PANEL_HEADER = (
    "🛠 <b>Панель администратора</b>\n"
    "─────────────────────────\n"
    "Выберите раздел:"
)

TARGET_LABELS = {
    "clients": "👥 Клиентам",
    "masters": "👩‍🎨 Мастерам",
    "all": "📣 Всем",
}


# ── Шаг 1: выбор аудитории ────────────────────────────────────────────────────

@router.callback_query(F.data == "adm:mailing")
async def mailing_choose_target(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStates.mailing_text)
    await callback.message.edit_text(
        "📢 <b>Рассылка</b>\n─────────────────────────\n"
        "Выберите кому отправить:",
        reply_markup=admin_mailing_target_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


# ── Шаг 2: ввод текста ───────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("adm:mail_target:"))
async def mailing_get_target(callback: CallbackQuery, state: FSMContext):
    target = callback.data.split(":")[2]  # clients / masters / all
    await state.update_data(mailing_target=target)
    await state.set_state(AdminStates.mailing_text)
    label = TARGET_LABELS.get(target, target)
    await callback.message.edit_text(
        f"📢 <b>Рассылка — {label}</b>\n─────────────────────────\n"
        "Введите текст сообщения.\n"
        "<i>Поддерживается HTML: &lt;b&gt;, &lt;i&gt;, &lt;a href=...&gt;</i>\n\n"
        "Для отмены: /cancel",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(AdminStates.mailing_text)
async def mailing_preview(message: Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer(PANEL_HEADER, reply_markup=admin_main_kb(), parse_mode="HTML")
        return

    data = await state.get_data()
    target = data.get("mailing_target", "clients")
    label = TARGET_LABELS.get(target, target)

    if target == "clients":
        recipients = await get_all_clients()
    elif target == "masters":
        recipients = await get_all_masters_users()
    else:
        clients = await get_all_clients()
        masters = await get_all_masters_users()
        # Объединяем без дублей по tg_id
        seen = set()
        recipients = []
        for u in clients + masters:
            if u.tg_id not in seen:
                seen.add(u.tg_id)
                recipients.append(u)

    await state.update_data(mailing_text=message.text)
    await state.set_state(AdminStates.mailing_confirm)

    await message.answer(
        f"📢 <b>Предпросмотр — {label}</b>\n"
        f"─────────────────────────\n\n"
        f"{message.text}\n\n"
        f"─────────────────────────\n"
        f"📬 Получателей: <b>{len(recipients)}</b>\n\n"
        "Отправить?",
        reply_markup=admin_mailing_confirm_kb(),
        parse_mode="HTML",
    )


# ── Шаг 3: отправка ──────────────────────────────────────────────────────────

@router.callback_query(AdminStates.mailing_confirm, F.data == "adm:mailing_send")
async def mailing_send(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    text = data["mailing_text"]
    target = data.get("mailing_target", "clients")

    if target == "clients":
        recipients = await get_all_clients()
    elif target == "masters":
        recipients = await get_all_masters_users()
    else:
        clients = await get_all_clients()
        masters = await get_all_masters_users()
        seen = set()
        recipients = []
        for u in clients + masters:
            if u.tg_id not in seen:
                seen.add(u.tg_id)
                recipients.append(u)

    label = TARGET_LABELS.get(target, target)
    await callback.message.edit_text(
        f"⏳ <b>Рассылка {label}...</b>\n"
        f"─────────────────────────\n"
        f"Отправляю {len(recipients)} получателям",
        parse_mode="HTML",
    )
    await state.clear()

    success = 0
    failed = 0
    for user in recipients:
        try:
            await callback.bot.send_message(user.tg_id, text, parse_mode="HTML")
            success += 1
            await asyncio.sleep(0.05)
        except Exception as e:
            logger.warning(f"Не удалось отправить {user.tg_id}: {e}")
            failed += 1

    await callback.message.edit_text(
        f"✅ <b>Рассылка завершена — {label}</b>\n"
        f"─────────────────────────\n"
        f"✔️ Доставлено: <b>{success}</b>\n"
        f"❌ Ошибок:    <b>{failed}</b>",
        reply_markup=admin_back_home_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(AdminStates.mailing_confirm, F.data == "adm:mailing_edit")
async def mailing_edit(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    target = data.get("mailing_target", "clients")
    label = TARGET_LABELS.get(target, target)
    await state.set_state(AdminStates.mailing_text)
    await callback.message.edit_text(
        f"📢 <b>Рассылка — {label}</b>\n─────────────────────────\n"
        "Введите новый текст:\n\nДля отмены: /cancel",
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(AdminStates.mailing_confirm, F.data == "adm:mailing_cancel")
async def mailing_cancel(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        PANEL_HEADER, reply_markup=admin_main_kb(), parse_mode="HTML"
    )
    await callback.answer()
