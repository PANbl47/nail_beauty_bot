import asyncio
from typing import Any, Awaitable, Callable, Dict
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject


class ThrottlingMiddleware(BaseMiddleware):
    """Анти-спам middleware: не более 1 запроса в секунду на пользователя."""

    def __init__(self, rate_limit: float = 0.3):
        self.rate_limit = rate_limit
        self._timestamps: Dict[int, float] = {}

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if not user:
            return await handler(event, data)

        user_id = user.id
        now = asyncio.get_event_loop().time()
        last = self._timestamps.get(user_id, 0)

        if now - last < self.rate_limit:
            return  # Игнорируем только если меньше 0.3 сек

        self._timestamps[user_id] = now
        return await handler(event, data)