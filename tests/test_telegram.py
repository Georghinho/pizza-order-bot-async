import json
import unittest
import urllib.parse

import httpx

from bot.telegram_messenger import TelegramMessenger


class TelegramMessengerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.requests: list[httpx.Request] = []

        async def handler(request: httpx.Request) -> httpx.Response:
            self.requests.append(request)
            method = request.url.path.rsplit("/", 1)[-1]
            result: object = [] if method == "getUpdates" else True
            if method == "sendMessage":
                result = {}
            return httpx.Response(200, json={"ok": True, "result": result})

        self.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        self.messenger = TelegramMessenger(
            "token-example", "https://telegram.test/base/", client=self.client
        )

    async def asyncTearDown(self) -> None:
        await self.client.aclose()

    def assert_request(self, method: str, params: dict[str, list[str]]) -> None:
        request = self.requests[-1]
        self.assertEqual(
            str(request.url), f"https://telegram.test/base/bottoken-example/{method}"
        )
        self.assertEqual(request.method, "POST")
        self.assertEqual(urllib.parse.parse_qs(request.content.decode()), params)

    async def test_get_updates_sends_every_required_parameter(self) -> None:
        await self.messenger.get_updates(
            offset=0,
            timeout=30,
            limit=100,
            allowed_updates=["message", "callback_query"],
        )
        self.assert_request(
            "getUpdates",
            {
                "offset": ["0"],
                "timeout": ["30"],
                "limit": ["100"],
                "allowed_updates": ['["message", "callback_query"]'],
            },
        )

    async def test_inline_keyboard_encoded_as_json(self) -> None:
        keyboard = {
            "inline_keyboard": [[{"text": "Маргарита", "callback_data": "margherita"}]]
        }
        await self.messenger.send_message(
            chat_id=55, text="Выберите пиццу:", reply_markup=keyboard
        )
        req = urllib.parse.parse_qs(self.requests[-1].content.decode())
        self.assertEqual(json.loads(req["reply_markup"][0]), keyboard)
        self.assertEqual(req["text"], ["Выберите пиццу:"])

    async def test_delete_message_method_and_parameters(self) -> None:
        await self.messenger.delete_message(chat_id=7, message_id=90)
        self.assert_request("deleteMessage", {"chat_id": ["7"], "message_id": ["90"]})

    async def test_answer_callback_query_method(self) -> None:
        await self.messenger.answer_callback_query(callback_query_id="callback-x")
        self.assert_request(
            "answerCallbackQuery", {"callback_query_id": ["callback-x"]}
        )

    async def test_without_keyboard_does_not_send_reply_markup(self) -> None:
        await self.messenger.send_message(chat_id=7, text="Итог")
        params = urllib.parse.parse_qs(self.requests[-1].content.decode())
        self.assertNotIn("reply_markup", params)

    async def test_api_error_raises(self) -> None:
        async def bad(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"ok": False, "description": "bad"})

        async with httpx.AsyncClient(transport=httpx.MockTransport(bad)) as client:
            messenger = TelegramMessenger("token", "https://x.test", client=client)
            with self.assertRaisesRegex(RuntimeError, "bad"):
                await messenger.send_message(chat_id=7, text="Итог")
