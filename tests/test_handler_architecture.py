import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock

from bot.dispatcher import Dispatcher
from bot.handlers.registry import build_handlers
from bot.sqlite_storage import SQLiteStorage
from tests.helpers import click, start


class HandlerArchitectureTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.storage = SQLiteStorage(Path(self.directory.name) / "orders.sqlite3")
        self.messenger = AsyncMock()
        self.handlers = build_handlers(self.messenger, self.storage)
        self.dispatcher = Dispatcher(self.handlers)

    async def test_handler_types_are_separate(self) -> None:
        self.assertEqual(
            [type(handler).__name__ for handler in self.handlers],
            [
                "StartHandler",
                "PizzaSelectionHandler",
                "SizeSelectionHandler",
                "DrinkSelectionHandler",
                "UnknownCallbackHandler",
                "OtherMessageHandler",
            ],
        )

    async def test_start_goes_to_start_handler_only(self) -> None:
        matching = [
            type(handler).__name__
            for handler in self.handlers
            if handler.can_handle(start())
        ]
        self.assertEqual(matching, ["StartHandler"])
        await self.dispatcher.dispatch(start())
        self.messenger.send_message.assert_called_once()

    async def test_each_stage_is_processed_by_a_different_handler(self) -> None:
        await self.dispatcher.dispatch(start())
        for callback_data, expected_handler, expected_stage in (
            ("pepperoni", "PizzaSelectionHandler", "size"),
            ("medium", "SizeSelectionHandler", "drink"),
        ):
            event = click(callback_data)
            first = next(
                type(handler).__name__
                for handler in self.handlers
                if handler.can_handle(event)
            )
            self.assertEqual(first, expected_handler)
            await self.dispatcher.dispatch(event)
            self.assertEqual(self.storage.get_order(7).stage, expected_stage)

        event = click("tea")
        first = next(
            type(handler).__name__
            for handler in self.handlers
            if handler.can_handle(event)
        )
        self.assertEqual(first, "DrinkSelectionHandler")
        await self.dispatcher.dispatch(event)
        self.assertIsNone(self.storage.get_order(7))

    async def test_invalid_button_is_handled_by_separate_fallback(self) -> None:
        await self.dispatcher.dispatch(start())
        self.messenger.reset_mock()
        await self.dispatcher.dispatch(click("medium"))  # Размер до выбора пиццы.
        self.messenger.answer_callback_query.assert_called_once_with(
            callback_query_id="callback-1"
        )
        self.messenger.send_message.assert_not_called()
        self.messenger.delete_message.assert_not_called()

    async def test_other_message_has_its_own_handler(self) -> None:
        event = start(text="Привет")
        first = next(
            type(handler).__name__
            for handler in self.handlers
            if handler.can_handle(event)
        )
        self.assertEqual(first, "OtherMessageHandler")
        await self.dispatcher.dispatch(event)
        self.messenger.send_message.assert_not_called()

    async def test_new_handler_can_be_added_without_modifying_dispatcher(self) -> None:
        custom_handler = Mock()
        custom_handler.handle = AsyncMock()
        custom_handler.can_handle.side_effect = lambda update: (
            "edited_message" in update
        )
        self.dispatcher = Dispatcher([custom_handler, *self.handlers])
        update = {"edited_message": {"text": "changed"}}
        await self.dispatcher.dispatch(update)
        custom_handler.handle.assert_called_once_with(update)
        self.messenger.send_message.assert_not_called()


if __name__ == "__main__":
    unittest.main()
