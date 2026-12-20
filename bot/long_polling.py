import asyncio
import logging
from typing import Any

from bot.dispatcher import Dispatcher
from bot.messenger import Messenger

logger = logging.getLogger(__name__)
RETRY_DELAY = 5


def update_user_id(update: dict[str, Any]) -> int | None:

    event = update.get("callback_query")
    if not isinstance(event, dict):
        event = update.get("message")
    if not isinstance(event, dict):
        return None
    sender = event.get("from")
    if not isinstance(sender, dict):
        return None
    user_id = sender.get("id")
    return user_id if isinstance(user_id, int) else None


class UpdateScheduler:
    def __init__(self, dispatcher: Dispatcher) -> None:
        self._dispatcher = dispatcher
        self._locks: dict[int, asyncio.Lock] = {}
        self._tasks: set[asyncio.Task[None]] = set()

    def submit(self, update: dict[str, Any]) -> None:
        user_id = update_user_id(update)
        lock = (
            self._locks.setdefault(user_id, asyncio.Lock())
            if user_id is not None
            else None
        )
        task = asyncio.create_task(self._run(update, lock))
        self._tasks.add(task)
        task.add_done_callback(self._finished)

    async def _run(self, update: dict[str, Any], lock: asyncio.Lock | None) -> None:
        if lock is None:
            await self._dispatcher.dispatch(update)
        else:
            async with lock:
                await self._dispatcher.dispatch(update)

    def _finished(self, task: asyncio.Task[None]) -> None:
        self._tasks.discard(task)
        if not task.cancelled():
            error = task.exception()
            if error is not None:
                logger.error(
                    "Ошибка обработки update",
                    exc_info=(type(error), error, error.__traceback__),
                )

    async def wait_pending(self) -> None:

        while self._tasks:
            pending = tuple(self._tasks)
            await asyncio.gather(*pending, return_exceptions=True)
            self._tasks.difference_update(pending)

    async def stop(self) -> None:
        for task in self._tasks:
            task.cancel()
        await self.wait_pending()


async def poll_once(
    messenger: Messenger, scheduler: UpdateScheduler, offset: int
) -> int:
    updates = await messenger.get_updates(
        offset=offset,
        timeout=30,
        limit=100,
        allowed_updates=["message", "callback_query"],
    )

    for update in updates:
        update_id = update.get("update_id")
        if isinstance(update_id, int):
            offset = max(offset, update_id + 1)
        scheduler.submit(update)
    return offset


async def start_long_polling(dispatcher: Dispatcher, messenger: Messenger) -> None:
    scheduler = UpdateScheduler(dispatcher)
    offset = 0
    try:
        while True:
            try:
                # Не ждём выполнения scheduler.tasks. Следующий getUpdates
                # уходит сразу после ответа предыдущего, в том числе пустого.
                offset = await poll_once(messenger, scheduler, offset)
                # Отдаём управление обработчикам без искусственной задержки.
                await asyncio.sleep(0)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception(
                    "Ошибка getUpdates; повтор через %s секунд", RETRY_DELAY
                )
                await asyncio.sleep(RETRY_DELAY)
    finally:
        await scheduler.stop()
