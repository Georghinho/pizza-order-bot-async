from typing import Any

from bot.catalog import SIZES, menu
from bot.handlers.callback_helpers import matching_selection, send_step
from bot.messenger import Messenger
from bot.models import Order
from bot.storage import Storage


class SizeSelectionHandler:
    def __init__(self, messenger: Messenger, storage: Storage) -> None:
        self._messenger = messenger
        self._storage = storage

    def can_handle(self, update: dict[str, Any]) -> bool:
        selection = matching_selection(
            update, self._storage, stage="size", choices=SIZES
        )
        return selection is not None and selection[1].pizza is not None

    async def handle(self, update: dict[str, Any]) -> None:
        selection = matching_selection(
            update, self._storage, stage="size", choices=SIZES
        )
        if selection is None:
            return
        event, order = selection
        if order.pizza is None:
            return
        self._storage.save_order(
            Order(
                user_id=event.user_id,
                stage="drink",
                pizza=order.pizza,
                size=event.data,
            )
        )
        text, keyboard = menu("drink")
        await send_step(self._messenger, event, text, keyboard)
