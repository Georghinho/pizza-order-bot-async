import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from bot.__main__ import run


class StartupTests(unittest.IsolatedAsyncioTestCase):
    async def test_requires_token(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(KeyError):
                await run()

    async def test_uses_explicit_base_url(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            variables = {
                "TELEGRAM_TOKEN": "fake-token",
                "TELEGRAM_BASE_URL": "https://test.example/api",
                "PIZZA_DB_PATH": str(Path(directory) / "state.sqlite3"),
            }
            with (
                patch.dict(os.environ, variables, clear=True),
                patch("bot.__main__.TelegramMessenger") as messenger_type,
                patch(
                    "bot.__main__.start_long_polling", new_callable=AsyncMock
                ) as polling,
            ):
                messenger_type.return_value.__aenter__ = AsyncMock(
                    return_value=AsyncMock()
                )
                messenger_type.return_value.__aexit__ = AsyncMock(return_value=None)
                await run()
                messenger_type.assert_called_once_with(
                    token="fake-token", base_url="https://test.example/api"
                )
                polling.assert_awaited_once()
                self.assertTrue(Path(variables["PIZZA_DB_PATH"]).exists())

    async def test_defaults_to_public_telegram_api_url(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.dict(
                    os.environ,
                    {
                        "TELEGRAM_TOKEN": "fake",
                        "PIZZA_DB_PATH": str(Path(directory) / "state.sqlite3"),
                    },
                    clear=True,
                ),
                patch("bot.__main__.TelegramMessenger") as messenger_type,
                patch("bot.__main__.start_long_polling", new_callable=AsyncMock),
            ):
                messenger_type.return_value.__aenter__ = AsyncMock(
                    return_value=AsyncMock()
                )
                messenger_type.return_value.__aexit__ = AsyncMock(return_value=None)
                await run()
                messenger_type.assert_called_once_with(
                    token="fake", base_url="https://api.telegram.org"
                )
