"""Вспомогательные утилиты, используемые в нескольких модулях."""


def fmt_client(client) -> str:
    """Возвращает @тег клиента если есть, иначе полное имя."""
    if client.username:
        return f"@{client.username}"
    return client.full_name
