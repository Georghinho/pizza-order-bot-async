import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, cast

from bot.models import Order, Stage


class SQLiteStorage:
    def __init__(self, path: str | Path = "orders.sqlite3") -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS orders (
                    user_id INTEGER PRIMARY KEY,
                    stage TEXT NOT NULL,
                    pizza TEXT,
                    size TEXT
                )
                """
            )

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self._path)
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def get_order(self, user_id: int) -> Order | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT stage, pizza, size FROM orders WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        if row is None:
            return None
        return Order(
            user_id=user_id,
            stage=cast(Stage, row[0]),
            pizza=row[1],
            size=row[2],
        )

    def save_order(self, order: Order) -> None:
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO orders (user_id, stage, pizza, size)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    stage = excluded.stage,
                    pizza = excluded.pizza,
                    size = excluded.size
                """,
                (order.user_id, order.stage, order.pizza, order.size),
            )

    def delete_order(self, user_id: int) -> None:
        with self._connection() as connection:
            connection.execute("DELETE FROM orders WHERE user_id = ?", (user_id,))
