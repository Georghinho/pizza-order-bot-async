from typing import Any

from bot.handlers.base import Handler


class Dispatcher:
    def __init__(self, handlers: list[Handler]) -> None:
        self._handlers = handlers

    async def dispatch(self, update: dict[str, Any]) -> None:
        for handler in self._handlers:
            if handler.can_handle(update):
                await handler.handle(update)
                return
