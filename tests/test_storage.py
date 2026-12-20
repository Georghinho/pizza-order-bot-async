import tempfile
import unittest
from pathlib import Path

from bot.models import Order
from bot.sqlite_storage import SQLiteStorage


class SQLiteStorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "data" / "pizza.sqlite3"

    def test_unfinished_order_survives_reopen(self) -> None:
        storage = SQLiteStorage(self.path)
        storage.save_order(
            Order(user_id=11, stage="drink", pizza="pepperoni", size="large")
        )
        # Новый объект имитирует полный перезапуск Python-процесса.
        reopened = SQLiteStorage(self.path)
        self.assertEqual(
            reopened.get_order(11),
            Order(user_id=11, stage="drink", pizza="pepperoni", size="large"),
        )

    def test_reset_replaces_old_choices(self) -> None:
        storage = SQLiteStorage(self.path)
        storage.save_order(Order(user_id=9, stage="size", pizza="margherita"))
        storage.save_order(Order(user_id=9, stage="pizza"))
        self.assertEqual(storage.get_order(9), Order(user_id=9, stage="pizza"))

    def test_delete_completed_order(self) -> None:
        storage = SQLiteStorage(self.path)
        storage.save_order(Order(user_id=9, stage="pizza"))
        storage.delete_order(9)
        self.assertIsNone(storage.get_order(9))

    def test_isolation_by_user(self) -> None:
        storage = SQLiteStorage(self.path)
        storage.save_order(Order(user_id=9, stage="size", pizza="margherita"))
        storage.save_order(Order(user_id=10, stage="size", pizza="pepperoni"))
        self.assertNotEqual(storage.get_order(9).pizza, storage.get_order(10).pizza)
