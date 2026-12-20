import asyncio
from dataclasses import dataclass
from typing import Any, Mapping

from bot.messenger import Messenger
from bot.models import Order, Stage
from bot.storage import Storage


@dataclass(frozen=True)
class CallbackEvent:
    callback_id: str
    user_id: int
    chat_id: int
    message_id: int
    data: str


def parse_callback(update: dict[str, Any]) -> CallbackEvent | None:
    raw = update.get("callback_query")
    if not isinstance(raw, dict):
        return None

    sender = raw.get("from")
    message = raw.get("message")
    if not isinstance(sender, dict) or not isinstance(message, dict):
        return None
    chat = message.get("chat")
    if not isinstance(chat, dict):
        return None

    callback_id = raw.get("id")
    user_id = sender.get("id")
    chat_id = chat.get("id")
    message_id = message.get("message_id")
    data = raw.get("data")
    if (
        not isinstance(callback_id, str)
        or not isinstance(user_id, int)
        or not isinstance(chat_id, int)
        or not isinstance(message_id, int)
        or not isinstance(data, str)
    ):
        return None
    return CallbackEvent(callback_id, user_id, chat_id, message_id, data)


def matching_selection(
    update: dict[str, Any],
    storage: Storage,
    *,
    stage: Stage,
    choices: Mapping[str, str],
) -> tuple[CallbackEvent, Order] | None:
    event = parse_callback(update)
    if event is None or event.data not in choices:
        return None
    order = storage.get_order(event.user_id)
    if order is None or order.stage != stage:
        return None
    return event, order


async def send_step(
    messenger: Messenger,
    event: CallbackEvent,
    text: str,
    keyboard: dict[str, object] | None,
) -> None:
    """Все три запроса стартуют вместе; не держим их в ожидании друг друга.

    При ошибке одного вызова всё равно дожидаемся остальных: следующее
    событие того же пользователя не должно обгонять незавершённый запрос.
    """
    results = await asyncio.gather(
        messenger.delete_message(chat_id=event.chat_id, message_id=event.message_id),
        messenger.send_message(chat_id=event.chat_id, text=text, reply_markup=keyboard),
        messenger.answer_callback_query(callback_query_id=event.callback_id),
        return_exceptions=True,
    )
    for result in results:
        if isinstance(result, Exception):
            raise result
