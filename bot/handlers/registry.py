from bot.handlers.base import Handler
from bot.handlers.drink import DrinkSelectionHandler
from bot.handlers.pizza import PizzaSelectionHandler
from bot.handlers.size import SizeSelectionHandler
from bot.handlers.start import StartHandler
from bot.messenger import Messenger
from bot.storage import Storage


def build_handlers(messenger: Messenger, storage: Storage) -> list[Handler]:
    return [
        StartHandler(messenger, storage),
        PizzaSelectionHandler(messenger, storage),
        SizeSelectionHandler(messenger, storage),
        DrinkSelectionHandler(messenger, storage),
    ]
