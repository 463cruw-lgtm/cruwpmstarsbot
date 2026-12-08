import json
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PRICE_FILE = os.path.join(BASE_DIR, "star_price.json")
DEFAULT_PRICE_PER_STAR = 200
BASE_STARS_PACK = 50


def get_price_per_star() -> float:
    if os.path.exists(PRICE_FILE):
        try:
            with open(PRICE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                val = float(data.get("price_per_star", DEFAULT_PRICE_PER_STAR))
                if val > 0:
                    return val
        except Exception:
            pass
    return float(DEFAULT_PRICE_PER_STAR)


def get_50_stars_price() -> int:
    return round(get_price_per_star() * BASE_STARS_PACK)


def set_50_stars_price(price_for_50_stars: int) -> float:
    per_star = price_for_50_stars / BASE_STARS_PACK
    with open(PRICE_FILE, "w", encoding="utf-8") as f:
        json.dump(
            {
                "price_per_star": per_star,
                "price_for_50_stars": int(price_for_50_stars),
            },
            f,
            ensure_ascii=False,
            indent=2,
        )
    return per_star


def calc_stars_total(amount: int) -> int:
    return round(amount * get_price_per_star())