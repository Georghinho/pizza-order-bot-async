from typing import Any

from bot.messenger import Messenger


class UnknownCallbackHandler:
    def __init__(self, messenger: Messenger) -> None:
        self._messenger = messenger

    def can_handle(self, update: dict[str, Any]) -> bool:
        return isinstance(update.get("callback_query"), dict)

    async def handle(self, update: dict[str, Any]) -> None:
        callback = update.get("callback_query")
        if not isinstance(callback, dict):
            return
        callback_id = callback.get("id")
        if isinstance(callback_id, str):
            await self._messenger.answer_callback_query(callback_query_id=callback_id)
