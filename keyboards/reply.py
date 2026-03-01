from aiogram.types import (
    ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
)


def main_menu_kb(is_master: bool = False) -> ReplyKeyboardMarkup:
    keyboard = [
        [KeyboardButton(text="💅 Услуги и цены"), KeyboardButton(text="📋 Мои записи")],
        [KeyboardButton(text="📸 Портфолио"), KeyboardButton(text="📞 Контакты")],
    ]
    if is_master:
        keyboard.append([KeyboardButton(text="👩‍🎨 Мой кабинет")])
    return ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True,
        input_field_placeholder="Выберите действие...",
    )


def contact_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📱 Отправить мой номер", request_contact=True)],
            [KeyboardButton(text="❌ Отменить запись")],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
        input_field_placeholder="Нажмите кнопку ниже...",
    )


def admin_menu_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            # ── Добавление ──
            [
                KeyboardButton(text="👩‍🎨 Добавить мастера"),
                KeyboardButton(text="💅 Добавить услугу"),
            ],
            [KeyboardButton(text="🗓 Добавить слот")],
            # ── Просмотр ──
            [
                KeyboardButton(text="📋 Все записи"),
                KeyboardButton(text="📅 Все слоты"),
            ],
            [
                KeyboardButton(text="👥 Все мастера"),
                KeyboardButton(text="🛠 Все услуги"),
            ],
            # ── Удаление и управление ──
            [
                KeyboardButton(text="🗑 Удалить мастера"),
                KeyboardButton(text="🗑 Удалить услугу"),
            ],
            [
                KeyboardButton(text="🗑 Удалить слот"),
                KeyboardButton(text="🚫 Отменить запись"),
            ],
            # ── Рассылка и выход ──
            [KeyboardButton(text="📢 Рассылка")],
            [KeyboardButton(text="🏠 Главное меню")],
        ],
        resize_keyboard=True,
        input_field_placeholder="Панель администратора",
    )


def master_menu_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="👩‍🎨 Мой кабинет")],
            [KeyboardButton(text="📸 Моё портфолио")],
            [KeyboardButton(text="🏠 Главное меню")],
        ],
        resize_keyboard=True,
        input_field_placeholder="Кабинет мастера",
    )


def remove_kb() -> ReplyKeyboardRemove:
    return ReplyKeyboardRemove()
