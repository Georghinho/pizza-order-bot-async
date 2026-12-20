from dataclasses import dataclass
from typing import Literal

Stage = Literal["pizza", "size", "drink"]


@dataclass(frozen=True)
class Order:
    user_id: int
    stage: Stage
    pizza: str | None = None
    size: str | None = None
