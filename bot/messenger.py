from typing import Any, Protocol


class Messenger(Protocol):
    async def get_updates(
        self,
        *,
        offset: int,
        timeout: int,
        limit: int,
        allowed_updates: list[str],
    ) -> list[dict[str, Any]]: ...

    async def send_message(
        self,
        *,
        chat_id: int,
        text: str,
        reply_markup: dict[str, object] | None = None,
    ) -> dict[str, Any]: ...

    async def delete_message(self, *, chat_id: int, message_id: int) -> bool: ...

    async def answer_callback_query(self, *, callback_query_id: str) -> bool: ...
