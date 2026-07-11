import json
from functools import lru_cache
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# Bilingual gem-name aliases shared by search_products (keyword expansion)
# and lookup_gift_symbolism (stone_name lookup), so "ruby" and "ルビー"
# resolve to the same canonical Japanese name used in the master data.
STONE_NAME_ALIASES = {
    "ruby": "ルビー",
    "emerald": "エメラルド",
    "sapphire": "サファイア",
    "amethyst": "アメジスト",
    "diamond": "ダイヤモンド",
    "pearl": "パール",
    "真珠": "パール",
    "peridot": "ペリドット",
    "topaz": "トパーズ",
    "garnet": "ガーネット",
    "aquamarine": "アクアマリン",
    "opal": "オパール",
    "turquoise": "ターコイズ",
    "citrine": "シトリン",
    "tourmaline": "トルマリン",
    "moonstone": "ムーンストーン",
    "coral": "サンゴ",
    "tanzanite": "タンザナイト",
    "zircon": "ジルコン",
    "sardonyx": "サードオニキス",
}


def normalize_stone_name(value: str) -> str:
    return STONE_NAME_ALIASES.get(value.strip().lower(), value.strip())


@lru_cache
def load_products() -> list[dict]:
    return json.loads((DATA_DIR / "products.json").read_text(encoding="utf-8"))


@lru_cache
def load_gift_symbolism() -> dict:
    return json.loads((DATA_DIR / "gift_symbolism.json").read_text(encoding="utf-8"))
