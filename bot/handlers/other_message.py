from typing import Any


class OtherMessageHandler:
    def can_handle(self, update: dict[str, Any]) -> bool:
        message = update.get("message")
        return isinstance(message, dict) and message.get("text") != "/start"

    async def handle(self, update: dict[str, Any]) -> None:
        # Не отвечаем на текст (кроме /start), фото или стикеры.
        pass
