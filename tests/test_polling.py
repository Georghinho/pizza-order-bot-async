import asyncio
import unittest
from unittest.mock import AsyncMock

from bot.dispatcher import Dispatcher
from bot.long_polling import UpdateScheduler, poll_once


class PollingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.messenger = AsyncMock()
        self.dispatcher = AsyncMock(spec=Dispatcher)
        self.scheduler = UpdateScheduler(self.dispatcher)

    async def asyncTearDown(self) -> None:
        await self.scheduler.stop()

    async def test_first_request_arguments(self) -> None:
        self.messenger.get_updates.return_value = []
        self.assertEqual(await poll_once(self.messenger, self.scheduler, 0), 0)
        self.messenger.get_updates.assert_awaited_once_with(
            offset=0,
            timeout=30,
            limit=100,
            allowed_updates=["message", "callback_query"],
        )
        self.dispatcher.dispatch.assert_not_awaited()

    async def test_offset_moves_forward_before_handlers_finish(self) -> None:
        pending = asyncio.Event()

        async def hold(_: object) -> None:
            await pending.wait()

        self.dispatcher.dispatch.side_effect = hold
        self.messenger.get_updates.return_value = [
            {"update_id": 31, "message": {"from": {"id": 7}}},
            {"update_id": 33, "message": {"from": {"id": 8}}},
        ]
        self.assertEqual(await poll_once(self.messenger, self.scheduler, 0), 34)
        self.messenger.get_updates.return_value = []
        self.assertEqual(await poll_once(self.messenger, self.scheduler, 34), 34)
        self.assertEqual(self.messenger.get_updates.call_args.kwargs["offset"], 34)
        pending.set()
        await self.scheduler.wait_pending()
        self.assertEqual(self.dispatcher.dispatch.await_count, 2)

    async def test_empty_poll_keeps_offset(self) -> None:
        self.messenger.get_updates.return_value = []
        self.assertEqual(await poll_once(self.messenger, self.scheduler, 5), 5)
        self.assertEqual(await poll_once(self.messenger, self.scheduler, 5), 5)
        self.assertEqual(self.messenger.get_updates.await_count, 2)

    async def test_offset_never_decreases(self) -> None:
        self.messenger.get_updates.return_value = [{"update_id": 1}]
        self.assertEqual(await poll_once(self.messenger, self.scheduler, 10), 10)
        await self.scheduler.wait_pending()
