import logging
from typing import Any, Awaitable, Callable, Dict
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Message

logger = logging.getLogger(__name__)


class LoggingMiddleware(BaseMiddleware):
    """Логирует входящие сообщения."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if user and isinstance(event, Message):
            logger.info(
                f"[MSG] user_id={user.id} username=@{user.username} "
                f"text={event.text!r}"
            )
        try:
            return await handler(event, data)
        except Exception as e:
            logger.exception(f"Ошибка при обработке события от {user.id if user else '?'}: {e}")
            raise
