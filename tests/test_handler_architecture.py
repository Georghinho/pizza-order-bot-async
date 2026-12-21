import unittest
from copy import deepcopy
from unittest.mock import AsyncMock, Mock

from bot.dispatcher import Dispatcher
from bot.handlers.drink import DrinkSelectionHandler
from bot.handlers.pizza import PizzaSelectionHandler
from bot.handlers.registry import build_handlers
from bot.handlers.size import SizeSelectionHandler
from bot.handlers.start import StartHandler
from bot.messenger import Messenger
from bot.models import Order
from bot.storage import Storage
from tests.helpers import click, start


class HandlerArchitectureTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.storage = Mock(spec=Storage)
        self.messenger = Mock(spec=Messenger)
        self.handlers = build_handlers(self.messenger, self.storage)
        self.dispatcher = Dispatcher(self.handlers)

    async def test_registry_contains_only_four_order_handlers(self) -> None:
        self.assertEqual(
            [type(handler) for handler in self.handlers],
            [
                StartHandler,
                PizzaSelectionHandler,
                SizeSelectionHandler,
                DrinkSelectionHandler,
            ],
        )

    async def test_each_step_has_one_match_and_returns_true(self) -> None:
        for update, order, expected in (
            (start(), None, StartHandler),
            (click("pepperoni"), Order(7, "pizza"), PizzaSelectionHandler),
            (click("large"), Order(7, "size", "pepperoni"), SizeSelectionHandler),
            (
                click("tea"),
                Order(7, "drink", "pepperoni", "large"),
                DrinkSelectionHandler,
            ),
        ):
            with self.subTest(step=expected.__name__):
                self.storage.get_order.return_value = order
                candidates = []
                for handler in self.handlers:
                    event = update.copy()
                    if handler.can_handle(event):
                        candidates.append((handler, event))
                self.assertEqual([type(h) for h, _ in candidates], [expected])
                handler, event = candidates[0]
                self.storage.get_order.reset_mock()
                self.assertIs(await handler.handle(event), True)
                self.storage.get_order.assert_not_called()

    async def test_start_rejects_missing_or_invalid_ids(self) -> None:
        for event in (
            {"message": {"text": "/start"}},
            {"message": {"text": "/start", "chat": {"id": 700}}},
            {"message": {"text": "/start", "from": {"id": 7}}},
            start(user_id="7"),
            start(chat_id=True),
            start(text="/start "),
            start(text="Привет"),
            {"message": None},
        ):
            with self.subTest(event=event):
                self.assertFalse(any(h.can_handle(event) for h in self.handlers))
        self.assertEqual(self.storage.mock_calls, [])
        self.assertEqual(self.messenger.mock_calls, [])

    async def test_bad_callbacks_are_rejected_before_reading_the_order(self) -> None:
        for event in (
            {"callback_query": None},
            {"callback_query": {"id": "x"}},
            click("pepperoni", callback_id=""),
            click("pepperoni", user_id=True),
            click("pepperoni", chat_id="700"),
            click("pepperoni", message_id=None),
            click(["pepperoni"]),
            click("unknown"),
        ):
            with self.subTest(event=event):
                self.assertFalse(any(h.can_handle(event) for h in self.handlers))
        self.assertEqual(self.storage.mock_calls, [])
        self.assertEqual(self.messenger.mock_calls, [])

    async def test_wrong_stage_or_incomplete_order_is_rejected(self) -> None:
        for order, data in (
            (None, "margherita"),
            (Order(7, "pizza"), "medium"),
            (Order(7, "size"), "medium"),
            (Order(7, "size", "unknown"), "large"),
            (Order(7, "drink", "pepperoni"), "tea"),
            (Order(7, "drink", None, "small"), "tea"),
            (Order(7, "drink", "pepperoni", "bad"), "cola"),
        ):
            with self.subTest(order=order, data=data):
                self.storage.get_order.return_value = order
                self.assertFalse(any(h.can_handle(click(data)) for h in self.handlers))
        self.storage.save_order.assert_not_called()
        self.storage.delete_order.assert_not_called()
        self.assertEqual(self.messenger.mock_calls, [])

    async def test_dispatch_reads_order_once_and_preserves_input(self) -> None:
        self.storage.get_order.return_value = Order(7, "drink", "pepperoni", "medium")
        event = click("tea")
        original = deepcopy(event)
        await self.dispatcher.dispatch(event)
        self.storage.get_order.assert_called_once_with(7)
        self.assertEqual(event, original)
        self.messenger.send_message.assert_awaited_once()

    async def test_new_handler_can_be_added_without_modifying_dispatcher(self) -> None:
        custom_handler = Mock()
        custom_handler.handle = AsyncMock(return_value=True)
        custom_handler.can_handle.side_effect = lambda update: (
            "edited_message" in update
        )
        update = {"edited_message": {"text": "changed"}}
        await Dispatcher([*self.handlers, custom_handler]).dispatch(update)
        custom_handler.handle.assert_awaited_once_with(update)
