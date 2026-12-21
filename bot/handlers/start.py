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
        if not isinstance(message, dict) or message.get("text") != "/start":
            return False
        sender = message.get("from")
        chat = message.get("chat")
        return (
            isinstance(sender, dict)
            and type(sender.get("id")) is int
            and isinstance(chat, dict)
            and type(chat.get("id")) is int
        )

    async def handle(self, update: dict[str, Any]) -> bool:
        message = update["message"]
        user_id = message["from"]["id"]
        chat_id = message["chat"]["id"]
        self._storage.save_order(Order(user_id=user_id, stage="pizza"))
        text, keyboard = menu("pizza")
        await self._messenger.send_message(
            chat_id=chat_id, text=text, reply_markup=keyboard
        )
        return True
