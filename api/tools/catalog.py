import json
from functools import lru_cache
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@lru_cache
def load_products() -> list[dict]:
    return json.loads((DATA_DIR / "products.json").read_text(encoding="utf-8"))


@lru_cache
def load_gift_symbolism() -> dict:
    return json.loads((DATA_DIR / "gift_symbolism.json").read_text(encoding="utf-8"))
