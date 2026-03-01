from typing import Any, Awaitable, Callable, Dict
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Message, CallbackQuery

from database.requests import get_user_by_tg_id


class BanCheckMiddleware(BaseMiddleware):
    """Проверяет, не заблокирован ли пользователь."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if not user:
            return await handler(event, data)

        db_user = await get_user_by_tg_id(user.id)
        if db_user and db_user.is_banned:
            if isinstance(event, Message):
                await event.answer("⛔ Вы заблокированы в этом боте.")
            elif isinstance(event, CallbackQuery):
                await event.answer("⛔ Вы заблокированы.", show_alert=True)
            return  # Прерываем обработку

        return await handler(event, data)
