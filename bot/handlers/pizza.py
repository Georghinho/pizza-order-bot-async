from typing import Any

from bot.catalog import PIZZAS, menu
from bot.handlers.callback_helpers import matching_selection, send_step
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
        return selection is not None

    async def handle(self, update: dict[str, Any]) -> None:
        selection = matching_selection(
            update, self._storage, stage="pizza", choices=PIZZAS
        )
        if selection is None:
            return
        event, _order = selection
        self._storage.save_order(
            Order(user_id=event.user_id, stage="size", pizza=event.data)
        )
        text, keyboard = menu("size")
        await send_step(self._messenger, event, text, keyboard)
