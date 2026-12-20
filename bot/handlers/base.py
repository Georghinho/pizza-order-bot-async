from typing import Any, Protocol


class Handler(Protocol):
    def can_handle(self, update: dict[str, Any]) -> bool: ...

    async def handle(self, update: dict[str, Any]) -> None: ...
