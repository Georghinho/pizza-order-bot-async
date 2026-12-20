from typing import Any

from bot.catalog import menu
from bot.messenger import Messenger
from bot.models import Order
from bot.storage import Storage


class StartHandler:
    def __init__(self, messenger: Messenger, storage: Storage) -> None:
        self._messenger = messenger
        self._storage = storage

    def can_handle(self, update: dict[str, Any]) -> bool:
        message = update.get("message")
        return isinstance(message, dict) and message.get("text") == "/start"

    async def handle(self, update: dict[str, Any]) -> None:
        message = update.get("message")
        if not isinstance(message, dict):
            return
        sender = message.get("from")
        chat = message.get("chat")
        if not isinstance(sender, dict) or not isinstance(chat, dict):
            return
        user_id = sender.get("id")
        chat_id = chat.get("id")
        if not isinstance(user_id, int) or not isinstance(chat_id, int):
            return

        # Повторный /start начинает новый заказ.
        self._storage.save_order(Order(user_id=user_id, stage="pizza"))
        text, keyboard = menu("pizza")
        await self._messenger.send_message(
            chat_id=chat_id, text=text, reply_markup=keyboard
        )
