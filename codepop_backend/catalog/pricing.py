"""Server-side pricing and standard serving amounts.

LLD CreateCustomDrink step 3: "Calculates basePrice on the server from the
drink's size and ingredients. Prices sent by the app are ignored."
These numbers are placeholders the team can tune; tests read them from here.
"""

from decimal import Decimal

from common.money import to_money

SIZE_BASE_PRICE = {"small": Decimal("2.00"), "medium": Decimal("2.50"), "large": Decimal("3.00")}

# Extra charge for each ingredient of a category. The first soda is included in the base price.
CATEGORY_PRICE = {
    "soda": Decimal("0.00"),
    "syrup": Decimal("0.50"),
    "cream": Decimal("0.50"),
    "add_in": Decimal("0.75"),
}

# Standard amount of each category in a medium drink, in the ingredient's unit.
STANDARD_SERVING = {"soda": Decimal("16"), "syrup": Decimal("2"), "cream": Decimal("1"), "add_in": Decimal("1")}
SIZE_MULTIPLIER = {"small": Decimal("0.75"), "medium": Decimal("1"), "large": Decimal("1.5")}

CATEGORY_UNIT = {"soda": "oz", "syrup": "pump", "cream": "oz", "add_in": "serving"}


def standard_amount(category: str, size: str) -> Decimal:
    return (STANDARD_SERVING[category] * SIZE_MULTIPLIER[size]).quantize(Decimal("0.01"))


def price_drink(size: str, categories: list[str]) -> Decimal:
    """Price of a drink of `size` containing one ingredient per entry in `categories`."""
    total = SIZE_BASE_PRICE[size]
    sodas_seen = 0
    for category in categories:
        if category == "soda":
            sodas_seen += 1
            if sodas_seen > 1:  # extra sodas cost like a syrup
                total += CATEGORY_PRICE["syrup"]
        else:
            total += CATEGORY_PRICE[category]
    return to_money(total)
