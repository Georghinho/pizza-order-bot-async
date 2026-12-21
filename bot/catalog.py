from bot.models import Stage

PIZZAS = {
    "margherita": "Маргарита",
    "pepperoni": "Пепперони",
    "four_cheese": "Четыре сыра",
    "hawaiian": "Гавайская",
    "napoletano": "Неаполитанская",
}

SIZES = {
    "small": "Маленькая",
    "medium": "Средняя",
    "large": "Большая",
}

DRINKS = {
    "juice": "Сок",
    "mors": "Морс",
    "tea": "Чай",
    "cola": "Кола",
    "none": "Без напитка",
}


def menu(stage: Stage) -> tuple[str, dict[str, object]]:
    if stage == "pizza":
        prompt, catalog = "Выберите пиццу:", PIZZAS
    elif stage == "size":
        prompt, catalog = "Выберите размер:", SIZES
    else:
        prompt, catalog = "Выберите напиток:", DRINKS

    buttons = [
        [{"text": label, "callback_data": data}] for data, label in catalog.items()
    ]
    return prompt, {"inline_keyboard": buttons}


def summary(pizza: str, size: str, drink: str) -> str:
    return (
        "Ваш заказ:\n"
        f"Пицца: {PIZZAS[pizza]}\n"
        f"Размер: {SIZES[size]}\n"
        f"Напиток: {DRINKS[drink]}"
    )
