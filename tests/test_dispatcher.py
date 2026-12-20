import unittest
from unittest.mock import AsyncMock, Mock

from bot.dispatcher import Dispatcher


class DispatcherTests(unittest.IsolatedAsyncioTestCase):
    async def test_sends_update_to_matching_handler(self) -> None:
        first = Mock(handle=AsyncMock())
        first.can_handle.return_value = False
        second = Mock(handle=AsyncMock())
        second.can_handle.return_value = True
        await Dispatcher([first, second]).dispatch({"message": {"text": "/start"}})
        first.handle.assert_not_awaited()
        second.handle.assert_awaited_once_with({"message": {"text": "/start"}})

    async def test_stops_at_first_matching_handler(self) -> None:
        first = Mock(handle=AsyncMock())
        first.can_handle.return_value = True
        second = Mock(handle=AsyncMock())
        await Dispatcher([first, second]).dispatch({"callback_query": {"id": "1"}})
        first.handle.assert_awaited_once()
        second.can_handle.assert_not_called()

    async def test_unknown_update_does_not_crash(self) -> None:
        handler = Mock(handle=AsyncMock())
        handler.can_handle.return_value = False
        await Dispatcher([handler]).dispatch({"edited_message": {"text": "hello"}})
        handler.handle.assert_not_awaited()
