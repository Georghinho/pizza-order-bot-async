from typing import Any

from bot.catalog import DRINKS, summary
from bot.handlers.callback_helpers import matching_selection, send_step
from bot.messenger import Messenger
from bot.storage import Storage


class DrinkSelectionHandler:
    def __init__(self, messenger: Messenger, storage: Storage) -> None:
        self._messenger = messenger
        self._storage = storage

    def can_handle(self, update: dict[str, Any]) -> bool:
        selection = matching_selection(
            update, self._storage, stage="drink", choices=DRINKS
        )
        return (
            selection is not None
            and selection[1].pizza is not None
            and selection[1].size is not None
        )

    async def handle(self, update: dict[str, Any]) -> None:
        selection = matching_selection(
            update, self._storage, stage="drink", choices=DRINKS
        )
        if selection is None:
            return
        event, order = selection
        if order.pizza is None or order.size is None:
            return
        text = summary(order.pizza, order.size, event.data)
        self._storage.delete_order(event.user_id)
        await send_step(self._messenger, event, text, None)
