import json
from typing import Any, Mapping, cast

import httpx

from bot.messenger import Messenger

REQUEST_TIMEOUT = 40.0


class TelegramMessenger(Messenger):
    def __init__(
        self,
        token: str,
        base_url: str,
        *,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._url = f"{base_url.rstrip('/')}/bot{token}"
        self._client = client
        self._own_client = client is None

    async def __aenter__(self) -> "TelegramMessenger":
        if self._client is None:
            self._client = httpx.AsyncClient()
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        if self._own_client and self._client is not None:
            await self._client.aclose()
            self._client = None

    async def _request_telegram_bot_api(
        self,
        method: str,
        *,
        params: Mapping[str, str],
        http_timeout: float = REQUEST_TIMEOUT,
    ) -> object:
        client = self._client
        if client is None:
            raise RuntimeError("TelegramMessenger must be used with 'async with'")
        response = await client.post(
            f"{self._url}/{method}",
            data=params,
            timeout=http_timeout,
        )
        response.raise_for_status()
        payload: Any = response.json()
        if not isinstance(payload, dict) or payload.get("ok") is not True:
            description = (
                payload.get("description", "Telegram API error")
                if isinstance(payload, dict)
                else "Invalid Telegram API response"
            )
            raise RuntimeError(str(description))
        return cast(object, payload["result"])

    async def get_updates(
        self,
        *,
        offset: int,
        timeout: int,
        limit: int,
        allowed_updates: list[str],
    ) -> list[dict[str, Any]]:
        result = await self._request_telegram_bot_api(
            "getUpdates",
            http_timeout=float(timeout + 10),
            params={
                "offset": str(offset),
                "timeout": str(timeout),
                "limit": str(limit),
                "allowed_updates": json.dumps(allowed_updates),
            },
        )
        return cast(list[dict[str, Any]], result)

    async def send_message(
        self,
        *,
        chat_id: int,
        text: str,
        reply_markup: dict[str, object] | None = None,
    ) -> dict[str, Any]:
        params = {"chat_id": str(chat_id), "text": text}
        if reply_markup is not None:
            params["reply_markup"] = json.dumps(reply_markup, ensure_ascii=False)
        result = await self._request_telegram_bot_api("sendMessage", params=params)
        return cast(dict[str, Any], result)

    async def delete_message(self, *, chat_id: int, message_id: int) -> bool:
        result = await self._request_telegram_bot_api(
            "deleteMessage",
            params={"chat_id": str(chat_id), "message_id": str(message_id)},
        )
        return cast(bool, result)

    async def answer_callback_query(self, *, callback_query_id: str) -> bool:
        result = await self._request_telegram_bot_api(
            "answerCallbackQuery", params={"callback_query_id": callback_query_id}
        )
        return cast(bool, result)
