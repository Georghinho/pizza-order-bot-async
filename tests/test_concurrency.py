import asyncio
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from typing import Any

import httpx

from bot.dispatcher import Dispatcher
from bot.handlers.registry import build_handlers
from bot.long_polling import start_long_polling
from bot.models import Order
from bot.sqlite_storage import SQLiteStorage
from bot.telegram_messenger import TelegramMessenger
from tests.helpers import click, start


def params(request: httpx.Request) -> dict[str, list[str]]:
    return urllib.parse.parse_qs(request.content.decode())


def response(method: str) -> httpx.Response:
    result: object = [] if method == "getUpdates" else True
    if method == "sendMessage":
        result = {"message_id": 987}
    return httpx.Response(200, json={"ok": True, "result": result})


class ConcurrencyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.storage = SQLiteStorage(Path(self.dir.name) / "orders.sqlite3")
        self.client: httpx.AsyncClient | None = None
        self.bot_task: asyncio.Task[None] | None = None
        self.open_http: list[httpx.Request] = []

    async def asyncTearDown(self) -> None:
        if self.bot_task is not None:
            self.bot_task.cancel()
            await asyncio.gather(self.bot_task, return_exceptions=True)
        if self.client is not None:
            await self.client.aclose()

    def launch(self, handler: Any) -> None:
        self.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        messenger = TelegramMessenger(
            "mock-token", "http://api.mock", client=self.client
        )
        dispatcher = Dispatcher(build_handlers(messenger, self.storage))
        self.bot_task = asyncio.create_task(start_long_polling(dispatcher, messenger))

    async def until(self, flag: asyncio.Event) -> None:
        # Тайм-аут только не даёт зависнуть неисправному тесту.
        await asyncio.wait_for(flag.wait(), timeout=3.0)

    async def test_three_callback_requests_and_next_poll_are_in_flight(self) -> None:
        self.storage.save_order(Order(user_id=7, stage="pizza"))
        first = {"update_id": 123, **click("pepperoni", message_id=75)}
        requests: list[tuple[str, dict[str, list[str]]]] = []
        posted_all = asyncio.Event()
        next_poll = asyncio.Event()
        release = asyncio.Event()
        release_poll = asyncio.Event()
        polls = 0

        async def handler(request: httpx.Request) -> httpx.Response:
            nonlocal polls
            method = request.url.path.rsplit("/", 1)[-1]
            requests.append((method, params(request)))
            if method == "getUpdates":
                polls += 1
                if polls == 1:
                    return httpx.Response(200, json={"ok": True, "result": [first]})
                next_poll.set()
                await release_poll.wait()
                return response(method)
            if len([item for item in requests if item[0] != "getUpdates"]) == 3:
                posted_all.set()
            await release.wait()
            return response(method)

        self.launch(handler)
        await self.until(posted_all)
        await self.until(next_poll)
        methods = [method for method, _ in requests]
        self.assertEqual(methods.count("getUpdates"), 2)
        self.assertEqual(methods.count("deleteMessage"), 1)
        self.assertEqual(methods.count("sendMessage"), 1)
        self.assertEqual(methods.count("answerCallbackQuery"), 1)
        self.assertEqual(
            [p["offset"] for method, p in requests if method == "getUpdates"],
            [["0"], ["124"]],
        )
        self.assertEqual(
            next(
                p["message_id"] for method, p in requests if method == "deleteMessage"
            ),
            ["75"],
        )
        release.set()

    async def test_one_users_two_callbacks_are_serial(self) -> None:
        self.storage.save_order(Order(user_id=7, stage="pizza"))
        batch = [
            {"update_id": 10, **click("pepperoni", message_id=100, callback_id="cb1")},
            {"update_id": 11, **click("medium", message_id=101, callback_id="cb2")},
        ]
        polls: list[dict[str, list[str]]] = []
        outgoing: list[tuple[str, dict[str, list[str]]]] = []
        first_three = asyncio.Event()
        second_three = asyncio.Event()
        poll2 = asyncio.Event()
        first_released = asyncio.Event()
        poll_released = asyncio.Event()
        second_released = asyncio.Event()

        async def handler(request: httpx.Request) -> httpx.Response:
            method = request.url.path.rsplit("/", 1)[-1]
            data = params(request)
            if method == "getUpdates":
                polls.append(data)
                if len(polls) == 1:
                    return httpx.Response(200, json={"ok": True, "result": batch})
                poll2.set()
                await poll_released.wait()
                return response(method)
            outgoing.append((method, data))
            if len(outgoing) == 3:
                first_three.set()
            if len(outgoing) == 6:
                second_three.set()
            if len(outgoing) <= 3:
                await first_released.wait()
            else:
                await second_released.wait()
            return response(method)

        self.launch(handler)
        await self.until(first_three)
        await self.until(poll2)
        self.assertEqual(len(outgoing), 3)  # Второй callback даже не начался.
        self.assertEqual([p["offset"] for p in polls], [["0"], ["12"]])
        self.assertEqual(
            [p["message_id"] for method, p in outgoing if method == "deleteMessage"],
            [["100"]],
        )
        first_released.set()
        await self.until(second_three)
        self.assertEqual(len(outgoing), 6)
        self.assertEqual(
            [p["message_id"] for method, p in outgoing if method == "deleteMessage"],
            [["100"], ["101"]],
        )
        self.assertEqual(self.storage.get_order(7).stage, "drink")
        second_released.set()
        second_released.set()

    async def test_two_people_send_menu_concurrently(self) -> None:
        batch = [
            {"update_id": 1, **start(user_id=10, chat_id=1010)},
            {"update_id": 2, **start(user_id=20, chat_id=2020)},
        ]
        outgoing: list[dict[str, list[str]]] = []
        polls: list[dict[str, list[str]]] = []
        both_sent = asyncio.Event()
        next_poll = asyncio.Event()
        release = asyncio.Event()
        release_poll = asyncio.Event()

        async def handler(request: httpx.Request) -> httpx.Response:
            method = request.url.path.rsplit("/", 1)[-1]
            data = params(request)
            if method == "getUpdates":
                polls.append(data)
                if len(polls) == 1:
                    return httpx.Response(200, json={"ok": True, "result": batch})
                next_poll.set()
                await release_poll.wait()
                return response(method)
            outgoing.append(data)
            if len(outgoing) == 2:
                both_sent.set()
            await release.wait()
            return response(method)

        self.launch(handler)
        await self.until(both_sent)
        await self.until(next_poll)
        self.assertEqual(len(outgoing), 2)
        self.assertEqual({p["chat_id"][0] for p in outgoing}, {"1010", "2020"})
        self.assertEqual([p["offset"] for p in polls], [["0"], ["3"]])
        self.assertEqual(self.storage.get_order(10).stage, "pizza")
        self.assertEqual(self.storage.get_order(20).stage, "pizza")
        release.set()

    async def test_one_poll_at_a_time_and_empty_poll_same_offset(self) -> None:
        calls: list[dict[str, list[str]]] = []
        first_started = asyncio.Event()
        release_first = asyncio.Event()
        second_started = asyncio.Event()
        release_second = asyncio.Event()

        async def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("getUpdates"):
                calls.append(params(request))
                if len(calls) == 1:
                    first_started.set()
                    await release_first.wait()
                else:
                    second_started.set()
                    await release_second.wait()
            return response("getUpdates")

        self.launch(handler)
        await self.until(first_started)
        # Между двумя проходами цикла допускаем переключение задач.
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        self.assertEqual(len(calls), 1)
        release_first.set()
        await self.until(second_started)
        self.assertEqual([p["offset"] for p in calls], [["0"], ["0"]])
