import json
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PRICE_FILE = os.path.join(BASE_DIR, "premium_price.json")

DEFAULT_PREMIUM_PRICES = {
    "3": 60000,
    "6": 95000,
    "12": 165000,
}


def get_premium_prices() -> dict[int, int]:
    prices = {int(k): int(v) for k, v in DEFAULT_PREMIUM_PRICES.items()}
    if os.path.exists(PRICE_FILE):
        try:
            with open(PRICE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                for m in (3, 6, 12):
                    val = int(data.get(str(m), prices[m]))
                    if val > 0:
                        prices[m] = val
        except Exception:
            pass
    return prices


def get_premium_price(months: int) -> int:
    return get_premium_prices().get(int(months), DEFAULT_PREMIUM_PRICES.get(str(months), 60000))


def set_premium_price(months: int, price: int) -> dict[int, int]:
    prices = get_premium_prices()
    prices[int(months)] = int(price)
    with open(PRICE_FILE, "w", encoding="utf-8") as f:
        json.dump(
            {str(k): int(v) for k, v in prices.items()},
            f,
            ensure_ascii=False,
            indent=2,
        )
    return prices