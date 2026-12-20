from typing import Any


def start(user_id: int = 7, chat_id: int = 700, text: str = "/start") -> dict[str, Any]:
    return {"message": {"from": {"id": user_id}, "chat": {"id": chat_id}, "text": text}}


def click(
    data: str,
    *,
    user_id: int = 7,
    chat_id: int = 700,
    message_id: int = 55,
    callback_id: str = "callback-1",
) -> dict[str, Any]:
    return {
        "callback_query": {
            "id": callback_id,
            "from": {"id": user_id},
            "data": data,
            "message": {"chat": {"id": chat_id}, "message_id": message_id},
        }
    }
