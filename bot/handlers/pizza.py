from typing import Any

from bot.catalog import PIZZAS, menu
from bot.handlers.callback_helpers import CallbackEvent, matching_selection, send_step
from bot.messenger import Messenger
from bot.models import Order
from bot.storage import Storage


class PizzaSelectionHandler:
    def __init__(self, messenger: Messenger, storage: Storage) -> None:
        self._messenger = messenger
        self._storage = storage

    def can_handle(self, update: dict[str, Any]) -> bool:
        selection = matching_selection(
            update, self._storage, stage="pizza", choices=PIZZAS
        )
        if selection is None:
            return False
        update["event"] = selection[0]
        return True

    async def handle(self, update: dict[str, Any]) -> bool:
        event: CallbackEvent = update["event"]
        self._storage.save_order(
            Order(user_id=event.user_id, stage="size", pizza=event.data)
        )
        text, keyboard = menu("size")
        await send_step(self._messenger, event, text, keyboard)
        return True
