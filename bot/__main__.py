import asyncio
import logging
import os

from bot.dispatcher import Dispatcher
from bot.handlers.registry import build_handlers
from bot.long_polling import start_long_polling
from bot.sqlite_storage import SQLiteStorage
from bot.telegram_messenger import TelegramMessenger


async def run() -> None:
    token = os.environ["TELEGRAM_TOKEN"]
    base_url = os.environ.get("TELEGRAM_BASE_URL", "https://api.telegram.org")
    db_path = os.environ.get("PIZZA_DB_PATH", "orders.sqlite3")

    async with TelegramMessenger(token=token, base_url=base_url) as messenger:
        storage = SQLiteStorage(db_path)
        dispatcher = Dispatcher(build_handlers(messenger, storage))
        await start_long_polling(dispatcher, messenger)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
