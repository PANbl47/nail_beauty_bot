"""
Inline-клавиатуры для клиентской и мастерской части бота.
Для панели администратора используется keyboards/admin_inline.py
"""
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from utils.helpers import fmt_client

from database.models import Service, Master, Slot


# ── Клиентские ────────────────────────────────────────────────────────────────

def services_kb(services: list[Service]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for service in services:
        builder.button(
            text=f"💅 {service.name} — {service.price} ₽",
            callback_data=f"service:{service.id}",
        )
    builder.adjust(1)
    return builder.as_markup()


def masters_kb(masters: list[Master]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for master in masters:
        builder.button(
            text=f"👩‍🎨 {master.user.full_name}  ·  {master.specialization}",
            callback_data=f"master:{master.id}",
        )
    builder.button(text="⬅️ Назад", callback_data="back")
    builder.adjust(1)
    return builder.as_markup()


def slots_kb(slots: list[Slot]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for slot in slots:
        builder.button(
            text=slot.start_time.strftime("📅 %d.%m  %H:%M"),
            callback_data=f"slot:{slot.id}",
        )
    builder.button(text="⬅️ Назад", callback_data="back")
    builder.adjust(2)
    return builder.as_markup()


def confirm_booking_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Подтвердить", callback_data="confirm_booking")
    builder.button(text="❌ Отменить",   callback_data="cancel_booking")
    builder.adjust(2)
    return builder.as_markup()


def client_appointments_kb(appointments: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for a in appointments:
        slot_time = a.slot.start_time.strftime("%d.%m %H:%M") if a.slot else "—"
        builder.button(
            text=f"❌ Отменить {slot_time} — {a.service.name}",
            callback_data=f"cancel_app:{a.id}",
        )
    builder.adjust(1)
    return builder.as_markup()


# ── Мастерские ────────────────────────────────────────────────────────────────

def master_confirm_kb(appointment_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Подтвердить", callback_data=f"master_confirm:{appointment_id}")
    builder.button(text="❌ Отменить",    callback_data=f"master_cancel:{appointment_id}")
    builder.adjust(2)
    return builder.as_markup()


def master_cancel_with_reason_kb(appointment_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Подтвердить",         callback_data=f"master_confirm:{appointment_id}")
    builder.button(text="❌ Отменить с причиной", callback_data=f"master_cancel_reason:{appointment_id}")
    builder.adjust(2)
    return builder.as_markup()


# ── Портфолио ─────────────────────────────────────────────────────────────────

def portfolio_masters_kb(masters: list[Master]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for master in masters:
        builder.button(
            text=f"👩‍🎨 {master.user.full_name}",
            callback_data=f"portfolio_master:{master.id}",
        )
    builder.adjust(1)
    return builder.as_markup()


# ── Портфолио мастера ─────────────────────────────────────────────────────────

def master_portfolio_manage_kb(photos: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="➕ Добавить фото", callback_data="portfolio:add")
    if photos:
        builder.button(text="🗑 Удалить фото", callback_data="portfolio:delete_list")
    builder.adjust(1)
    return builder.as_markup()


def master_portfolio_delete_kb(photos: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for p in photos:
        caption = p.caption[:20] + "…" if p.caption and len(p.caption) > 20 else (p.caption or f"Фото #{p.id}")
        builder.button(
            text=f"🗑 {caption}",
            callback_data=f"portfolio:del:{p.id}",
        )
    builder.button(text="⬅️ Назад", callback_data="portfolio:back")
    builder.adjust(1)
    return builder.as_markup()
