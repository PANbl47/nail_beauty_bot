"""
Все inline-клавиатуры для панели администратора.
Навигация полностью через callback — reply-клавиатура не используется.
"""
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder


# ══════════════════════════════════════════════════════════════════════
# ГЛАВНОЕ МЕНЮ
# ══════════════════════════════════════════════════════════════════════

def admin_main_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="👥 Мастера",  callback_data="adm:masters"),
        InlineKeyboardButton(text="💅 Услуги",   callback_data="adm:services"),
    )
    builder.row(
        InlineKeyboardButton(text="📅 Слоты",    callback_data="adm:slots"),
        InlineKeyboardButton(text="📋 Записи",   callback_data="adm:appointments"),
    )
    builder.row(InlineKeyboardButton(text="📢 Рассылка",          callback_data="adm:mailing"))
    builder.row(InlineKeyboardButton(text="🔑 Администраторы",    callback_data="adm:admins"))
    return builder.as_markup()


# ══════════════════════════════════════════════════════════════════════
# РАЗДЕЛ: МАСТЕРА
# ══════════════════════════════════════════════════════════════════════

def admin_masters_section_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📋 Список мастеров",  callback_data="adm:masters_list"))
    builder.row(
        InlineKeyboardButton(text="➕ Добавить", callback_data="adm:master_add"),
        InlineKeyboardButton(text="❌ Удалить",  callback_data="adm:master_del"),
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="adm:home"))
    return builder.as_markup()


def admin_masters_list_kb(masters: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for m in masters:
        builder.row(InlineKeyboardButton(
            text=f"👩‍🎨 {m.user.full_name}{(' @'+m.user.username) if m.user.username else ''}  ·  {m.specialization}",
            callback_data=f"adm:noop",
        ))
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="adm:masters"))
    return builder.as_markup()


def admin_masters_delete_kb(masters: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for m in masters:
        builder.row(InlineKeyboardButton(
            text=f"🗑 {m.user.full_name}  ·  {m.specialization}",
            callback_data=f"adm:del_master:{m.id}",
        ))
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="adm:masters"))
    return builder.as_markup()


# ══════════════════════════════════════════════════════════════════════
# РАЗДЕЛ: УСЛУГИ
# ══════════════════════════════════════════════════════════════════════

def admin_services_section_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📋 Список услуг",     callback_data="adm:services_list"))
    builder.row(
        InlineKeyboardButton(text="➕ Добавить", callback_data="adm:service_add"),
        InlineKeyboardButton(text="❌ Удалить",  callback_data="adm:service_del"),
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="adm:home"))
    return builder.as_markup()


def admin_services_list_kb(services: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for s in services:
        builder.row(InlineKeyboardButton(
            text=f"💅 {s.name}  ·  {s.price} ₽  ·  {s.duration} мин",
            callback_data="adm:noop",
        ))
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="adm:services"))
    return builder.as_markup()


def admin_services_delete_kb(services: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for s in services:
        builder.row(InlineKeyboardButton(
            text=f"🗑 {s.name}  ·  {s.price} ₽",
            callback_data=f"adm:del_service:{s.id}",
        ))
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="adm:services"))
    return builder.as_markup()


# ══════════════════════════════════════════════════════════════════════
# РАЗДЕЛ: СЛОТЫ
# ══════════════════════════════════════════════════════════════════════

def admin_slots_section_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📋 Все слоты",       callback_data="adm:slots_list"))
    builder.row(
        InlineKeyboardButton(text="➕ Добавить", callback_data="adm:slot_add"),
        InlineKeyboardButton(text="❌ Удалить",  callback_data="adm:slot_del"),
    )
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="adm:home"))
    return builder.as_markup()


def admin_slots_list_kb(slots: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for s in slots:
        status = "🟢" if s.is_free else "🔴"
        text = (
            f"{status} {s.start_time.strftime('%d.%m  %H:%M')}–{s.end_time.strftime('%H:%M')}"
            f"  ·  {s.master.user.full_name}"
        )
        builder.row(InlineKeyboardButton(text=text, callback_data="adm:noop"))
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="adm:slots"))
    return builder.as_markup()


def admin_slot_pick_master_kb(masters: list, back_cb: str = "adm:slots") -> InlineKeyboardMarkup:
    """Выбор мастера (универсальный — для добавления и для удаления слота)."""
    builder = InlineKeyboardBuilder()
    for m in masters:
        builder.row(InlineKeyboardButton(
            text=f"👩‍🎨 {m.user.full_name}{(' @'+m.user.username) if m.user.username else ''}  ·  {m.specialization}",
            callback_data=f"adm:slot_master:{m.id}",
        ))
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=back_cb))
    return builder.as_markup()


def admin_slot_pick_master_del_kb(masters: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for m in masters:
        builder.row(InlineKeyboardButton(
            text=f"👩‍🎨 {m.user.full_name}{(' @'+m.user.username) if m.user.username else ''}  ·  {m.specialization}",
            callback_data=f"adm:del_slot_master:{m.id}",
        ))
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="adm:slots"))
    return builder.as_markup()


def admin_slots_of_master_del_kb(slots: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for s in slots:
        status = "🟢" if s.is_free else "🔴"
        builder.row(InlineKeyboardButton(
            text=f"{status} {s.start_time.strftime('%d.%m  %H:%M')}–{s.end_time.strftime('%H:%M')}",
            callback_data=f"adm:del_slot:{s.id}",
        ))
    builder.row(InlineKeyboardButton(text="⬅️ К мастерам", callback_data="adm:slot_del"))
    return builder.as_markup()


# ══════════════════════════════════════════════════════════════════════
# РАЗДЕЛ: ЗАПИСИ
# ══════════════════════════════════════════════════════════════════════

def admin_appointments_section_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📋 Все записи",       callback_data="adm:appointments_list"))
    builder.row(InlineKeyboardButton(text="🚫 Отменить запись",  callback_data="adm:appointment_cancel"))
    builder.row(InlineKeyboardButton(text="⬅️ Назад",            callback_data="adm:home"))
    return builder.as_markup()


def admin_appointments_cancel_kb(appointments: list) -> InlineKeyboardMarkup:
    from utils.helpers import fmt_client
    builder = InlineKeyboardBuilder()
    for a in appointments:
        slot_time = a.slot.start_time.strftime("%d.%m  %H:%M") if a.slot else "—"
        client_tag = fmt_client(a.client)
        builder.row(InlineKeyboardButton(
            text=f"🚫 {slot_time}  ·  {client_tag}",
            callback_data=f"adm:cancel_app:{a.id}",
        ))
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="adm:appointments"))
    return builder.as_markup()


# ══════════════════════════════════════════════════════════════════════
# РАССЫЛКА
# ══════════════════════════════════════════════════════════════════════

def admin_mailing_confirm_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ Отправить", callback_data="adm:mailing_send"),
        InlineKeyboardButton(text="✏️ Изменить",  callback_data="adm:mailing_edit"),
    )
    builder.row(InlineKeyboardButton(text="❌ Отменить", callback_data="adm:mailing_cancel"))
    return builder.as_markup()


# ══════════════════════════════════════════════════════════════════════
# ОБЩИЕ КНОПКИ
# ══════════════════════════════════════════════════════════════════════

def admin_back_home_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="⬅️ В главное меню", callback_data="adm:home"))
    return builder.as_markup()


def admin_confirm_action_kb(yes_cb: str, no_cb: str, yes_text: str = "✅ Да, удалить") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text=yes_text,    callback_data=yes_cb),
        InlineKeyboardButton(text="❌ Отмена", callback_data=no_cb),
    )
    return builder.as_markup()


# ══════════════════════════════════════════════════════════════════════════════
# ВЫБОР УСЛУГИ ДЛЯ СЛОТА
# ══════════════════════════════════════════════════════════════════════════════

def admin_services_for_slot_kb(all_services: list, master_services: list = None) -> "InlineKeyboardMarkup":
    """
    Список всех услуг для привязки к слоту.
    Услуги которые уже есть у мастера помечаются ✅.
    """
    master_service_ids = {s.id for s in (master_services or [])}
    builder = InlineKeyboardBuilder()
    for s in all_services:
        mark = "✅" if s.id in master_service_ids else "➕"
        builder.row(InlineKeyboardButton(
            text=f"{mark} {s.name}  ·  {s.price} ₽  ·  {s.duration} мин",
            callback_data=f"adm:slot_service:{s.id}",
        ))
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="adm:slot_add"))
    return builder.as_markup()


# ══════════════════════════════════════════════════════════════════════════════
# РАССЫЛКА — выбор аудитории
# ══════════════════════════════════════════════════════════════════════════════

def admin_mailing_target_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="👥 Клиентам",           callback_data="adm:mail_target:clients"))
    builder.row(InlineKeyboardButton(text="👩‍🎨 Мастерам",          callback_data="adm:mail_target:masters"))
    builder.row(InlineKeyboardButton(text="📣 Всем",               callback_data="adm:mail_target:all"))
    builder.row(InlineKeyboardButton(text="⬅️ Назад",               callback_data="adm:home"))
    return builder.as_markup()


# ══════════════════════════════════════════════════════════════════════════════
# УПРАВЛЕНИЕ АДМИНИСТРАТОРАМИ
# ══════════════════════════════════════════════════════════════════════════════

def admin_manage_section_kb(is_super: bool = False) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📋 Список админов",     callback_data="adm:admins_list"))
    if is_super:
        builder.row(
            InlineKeyboardButton(text="➕ Добавить",               callback_data="adm:admin_add"),
            InlineKeyboardButton(text="❌ Удалить",                callback_data="adm:admin_del"),
        )
    builder.row(InlineKeyboardButton(text="⬅️ Назад",              callback_data="adm:home"))
    return builder.as_markup()


def admin_delete_admin_kb(admins: list, super_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for u in admins:
        if u.tg_id == super_id:
            continue  # Нельзя удалить главного
        tag = f" @{u.username}" if u.username else ""
        builder.row(InlineKeyboardButton(
            text=f"🗑 {u.full_name}{tag}",
            callback_data=f"adm:del_admin:{u.tg_id}",
        ))
    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="adm:admins"))
    return builder.as_markup()
