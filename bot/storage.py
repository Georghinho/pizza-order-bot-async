from typing import Protocol

from bot.models import Order


class Storage(Protocol):
    def get_order(self, user_id: int) -> Order | None: ...

    def save_order(self, order: Order) -> None: ...

    def delete_order(self, user_id: int) -> None: ...
