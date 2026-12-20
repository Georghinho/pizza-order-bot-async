import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, call

from bot.catalog import DRINKS, PIZZAS, SIZES
from bot.dispatcher import Dispatcher
from bot.handlers.registry import build_handlers
from bot.sqlite_storage import SQLiteStorage
from tests.helpers import click, start


class PizzaHandlersTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.storage = SQLiteStorage(Path(self.directory.name) / "state.sqlite3")
        self.messenger = AsyncMock()
        self.dispatcher = Dispatcher(build_handlers(self.messenger, self.storage))

    async def test_start_has_all_five_pizzas_and_only_one_message(self) -> None:
        await self.dispatcher.dispatch(start(user_id=7, chat_id=700))
        self.messenger.send_message.assert_called_once()
        kwargs = self.messenger.send_message.call_args.kwargs
        self.assertEqual(kwargs["chat_id"], 700)
        self.assertTrue(kwargs["text"])
        keyboard = kwargs["reply_markup"]["inline_keyboard"]
        buttons = [button for row in keyboard for button in row]
        self.assertEqual(
            buttons,
            [{"text": title, "callback_data": code} for code, title in PIZZAS.items()],
        )
        self.assertEqual(self.storage.get_order(7).stage, "pizza")

    async def test_only_exact_start_works(self) -> None:
        for text in ["/start ", "/start now", "start", "/START", "Привет"]:
            with self.subTest(text=text):
                await self.dispatcher.dispatch(start(text=text))
        await self.dispatcher.dispatch({"message": {"photo": ["file"]}})
        self.messenger.send_message.assert_not_called()
        self.assertIsNone(self.storage.get_order(7))

    async def test_click_has_exactly_three_calls_and_correct_ids(self) -> None:
        await self.dispatcher.dispatch(start(user_id=7, chat_id=700))
        self.messenger.reset_mock()
        await self.dispatcher.dispatch(
            click("pepperoni", user_id=7, chat_id=700, message_id=88)
        )
        self.assertEqual(
            self.messenger.mock_calls,
            [
                call.delete_message(chat_id=700, message_id=88),
                call.send_message(
                    chat_id=700,
                    text="Выберите размер:",
                    reply_markup=self.messenger.send_message.call_args.kwargs[
                        "reply_markup"
                    ],
                ),
                call.answer_callback_query(callback_query_id="callback-1"),
            ],
        )
        self.assertEqual(self.storage.get_order(7).pizza, "pepperoni")
        buttons = [
            button
            for row in self.messenger.send_message.call_args.kwargs["reply_markup"][
                "inline_keyboard"
            ]
            for button in row
        ]
        self.assertEqual(
            buttons,
            [{"text": title, "callback_data": code} for code, title in SIZES.items()],
        )

    async def test_full_order_has_exactly_five_drinks_and_labels(self) -> None:
        await self.dispatcher.dispatch(start())
        await self.dispatcher.dispatch(click("four_cheese"))
        await self.dispatcher.dispatch(click("large"))
        buttons = [
            button
            for row in self.messenger.send_message.call_args.kwargs["reply_markup"][
                "inline_keyboard"
            ]
            for button in row
        ]
        self.assertEqual(
            buttons,
            [{"text": title, "callback_data": code} for code, title in DRINKS.items()],
        )
        self.messenger.reset_mock()
        await self.dispatcher.dispatch(
            click("none", message_id=94, callback_id="cb-done")
        )
        self.assertEqual(self.messenger.delete_message.call_count, 1)
        self.assertEqual(self.messenger.send_message.call_count, 1)
        self.assertEqual(self.messenger.answer_callback_query.call_count, 1)
        self.messenger.delete_message.assert_called_once_with(
            chat_id=700, message_id=94
        )
        self.messenger.answer_callback_query.assert_called_once_with(
            callback_query_id="cb-done"
        )
        kwargs = self.messenger.send_message.call_args.kwargs
        self.assertEqual(kwargs["chat_id"], 700)
        self.assertIsNone(kwargs["reply_markup"])
        self.assertIn("Четыре сыра", kwargs["text"])
        self.assertIn("Большая", kwargs["text"])
        self.assertIn("Без напитка", kwargs["text"])
        self.assertIsNone(self.storage.get_order(7))

    async def test_all_75_combinations(self) -> None:
        for pizza, pizza_label in PIZZAS.items():
            for size, size_label in SIZES.items():
                for drink, drink_label in DRINKS.items():
                    with self.subTest(pizza=pizza, size=size, drink=drink):
                        await self.dispatcher.dispatch(start())
                        await self.dispatcher.dispatch(click(pizza))
                        await self.dispatcher.dispatch(click(size))
                        await self.dispatcher.dispatch(click(drink))
                        summary = self.messenger.send_message.call_args.kwargs["text"]
                        self.assertIn("Пицца: " + pizza_label, summary)
                        self.assertIn("Размер: " + size_label, summary)
                        self.assertIn("Напиток: " + drink_label, summary)
                        self.assertIsNone(self.storage.get_order(7))

    async def test_repeat_start_resets_order(self) -> None:
        await self.dispatcher.dispatch(start())
        await self.dispatcher.dispatch(click("margherita"))
        await self.dispatcher.dispatch(click("small"))
        await self.dispatcher.dispatch(start())
        order = self.storage.get_order(7)
        self.assertEqual(order.stage, "pizza")
        self.assertIsNone(order.pizza)
        self.assertIsNone(order.size)
        self.assertEqual(
            self.messenger.send_message.call_args.kwargs["text"], "Выберите пиццу:"
        )

    async def test_incomplete_order_continues_after_restart(self) -> None:
        await self.dispatcher.dispatch(start())
        await self.dispatcher.dispatch(click("napoletano"))
        other_storage = SQLiteStorage(Path(self.directory.name) / "state.sqlite3")
        other_dispatcher = Dispatcher(build_handlers(self.messenger, other_storage))
        await other_dispatcher.dispatch(click("medium"))
        self.assertEqual(other_storage.get_order(7).stage, "drink")
        await other_dispatcher.dispatch(click("juice"))
        text = self.messenger.send_message.call_args.kwargs["text"]
        self.assertIn("Неаполитанская", text)
        self.assertIn("Средняя", text)
        self.assertIn("Сок", text)
        self.assertIsNone(other_storage.get_order(7))

    async def test_two_users_in_same_chat_have_independent_orders(self) -> None:
        await self.dispatcher.dispatch(start(user_id=7))
        await self.dispatcher.dispatch(start(user_id=8))
        await self.dispatcher.dispatch(click("pepperoni", user_id=7))
        self.assertEqual(self.storage.get_order(7).pizza, "pepperoni")
        self.assertEqual(self.storage.get_order(8).stage, "pizza")
        await self.dispatcher.dispatch(click("margherita", user_id=8))
        self.assertEqual(self.storage.get_order(8).pizza, "margherita")

    async def test_chat_id_is_from_current_callback_and_user_from_from_id(self) -> None:
        await self.dispatcher.dispatch(start(user_id=7, chat_id=111))
        self.messenger.reset_mock()
        await self.dispatcher.dispatch(
            click("pepperoni", user_id=7, chat_id=222, message_id=333)
        )
        self.messenger.delete_message.assert_called_once_with(
            chat_id=222, message_id=333
        )
        self.assertEqual(self.messenger.send_message.call_args.kwargs["chat_id"], 222)
        self.assertEqual(self.storage.get_order(7).pizza, "pepperoni")

    async def test_unknown_or_stale_callback_does_not_crash(self) -> None:
        await self.dispatcher.dispatch(start())
        await self.dispatcher.dispatch(click("unknown"))
        self.messenger.send_message.assert_called_once()
        self.messenger.answer_callback_query.assert_called_once()
        # Нельзя выбрать размер до выбора пиццы.
        await self.dispatcher.dispatch(click("small"))
        self.assertEqual(self.messenger.answer_callback_query.call_count, 2)
        self.assertEqual(self.storage.get_order(7).stage, "pizza")

    async def test_callback_without_order_or_message_is_just_answered(self) -> None:
        await self.dispatcher.dispatch(click("pepperoni"))
        self.assertEqual(self.messenger.answer_callback_query.call_count, 1)
        await self.dispatcher.dispatch(
            {"callback_query": {"id": "next", "from": {"id": 7}, "data": "a"}}
        )
        self.assertEqual(self.messenger.answer_callback_query.call_count, 2)
        self.messenger.delete_message.assert_not_called()


if __name__ == "__main__":
    unittest.main()
