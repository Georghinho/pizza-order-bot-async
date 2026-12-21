from typing import Any

from bot.catalog import DRINKS, PIZZAS, SIZES, summary
from bot.handlers.callback_helpers import CallbackEvent, matching_selection, send_step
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
        if selection is None:
            return False
        event, order = selection
        if order.pizza not in PIZZAS or order.size not in SIZES:
            return False
        update["event"] = event
        update["pizza"] = order.pizza
        update["size"] = order.size
        return True

    async def handle(self, update: dict[str, Any]) -> bool:
        event: CallbackEvent = update["event"]
        text = summary(update["pizza"], update["size"], event.data)
        self._storage.delete_order(event.user_id)
        await send_step(self._messenger, event, text, None)
        return True
