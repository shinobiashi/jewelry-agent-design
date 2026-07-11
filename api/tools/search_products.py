import re
from typing import Literal

from pydantic import BaseModel

from .catalog import load_products, normalize_stone_name

NAME = "search_products"
DESCRIPTION = "商品カタログ(WooCommerce Store API由来のベクトルインデックス)から条件に合うジュエリーを検索する。提案の前に必ず呼ぶ。"

PARAMETERS_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "query": {
            "type": "string",
            "description": "セマンティック検索クエリ(例: '華奢なイエローゴールドのネックレス 重ね付け向き')",
        },
        "category": {
            "type": "string",
            "enum": ["necklace", "ring", "earring", "bracelet", "chain", "any"],
        },
        "budget_max_jpy": {"type": "integer"},
        "metal_color": {"type": "string"},
        "limit": {"type": "integer", "description": "最大取得件数。既定3"},
    },
    "required": ["query"],
}


class SearchProductsInput(BaseModel):
    query: str
    category: Literal["necklace", "ring", "earring", "bracelet", "chain", "any"] | None = "any"
    budget_max_jpy: int | None = None
    metal_color: str | None = None
    limit: int = 3


_METAL_COLOR_ALIASES = {
    "yellow_gold": "yellow_gold",
    "yellow gold": "yellow_gold",
    "yellow": "yellow_gold",
    "イエローゴールド": "yellow_gold",
    "ゴールド": "yellow_gold",
    "gold": "yellow_gold",
    "金": "yellow_gold",
    "pink_gold": "pink_gold",
    "pink gold": "pink_gold",
    "pink": "pink_gold",
    "rose gold": "pink_gold",
    "ピンクゴールド": "pink_gold",
    "ローズゴールド": "pink_gold",
    "white_gold": "white_gold",
    "white gold": "white_gold",
    "white": "white_gold",
    "ホワイトゴールド": "white_gold",
    "platinum_silver": "platinum_silver",
    "platinum": "platinum_silver",
    "silver": "platinum_silver",
    "プラチナ": "platinum_silver",
    "シルバー": "platinum_silver",
    "銀": "platinum_silver",
}


def _normalize_metal_color(value: str) -> str:
    return _METAL_COLOR_ALIASES.get(value.strip().lower(), value.strip())


def _expand_term_variants(term: str) -> list[str]:
    variants = [term]
    alias = normalize_stone_name(term)
    if alias != term.strip() and alias not in variants:
        variants.append(alias)
    return variants


def _matches_query(product: dict, terms: list[str]) -> int:
    haystack = " ".join(
        [
            product.get("name", ""),
            product.get("short_description", ""),
            product.get("description", ""),
            product.get("motif", ""),
            product.get("stone", ""),
            product.get("style", ""),
            product.get("metal_color", ""),
        ]
    )
    score = 0
    for term in terms:
        if not term:
            continue
        if any(variant in haystack for variant in _expand_term_variants(term)):
            score += 1
    return score


_RELAXATION_LABELS = {
    "metal_color": "金属色",
    "category": "カテゴリ",
    "budget_max_jpy": "予算",
}


def search_products(payload: SearchProductsInput) -> dict:
    products = load_products()
    base_candidates = [p for p in products if p.get("category") != "gift_wrapping"]

    def apply_filters(*, use_category: bool, use_budget: bool, use_metal_color: bool) -> list[dict]:
        result = base_candidates
        if use_category and payload.category and payload.category != "any":
            result = [p for p in result if p.get("category") == payload.category]
        if use_budget and payload.budget_max_jpy is not None:
            result = [p for p in result if int(p["prices"]["price"]) <= payload.budget_max_jpy]
        if use_metal_color and payload.metal_color:
            normalized = _normalize_metal_color(payload.metal_color)
            result = [p for p in result if p.get("metal_color") == normalized]
        return result

    relaxed: list[str] = []
    candidates = apply_filters(use_category=True, use_budget=True, use_metal_color=True)

    if not candidates and payload.metal_color:
        relaxed.append("metal_color")
        candidates = apply_filters(use_category=True, use_budget=True, use_metal_color=False)

    if not candidates and payload.category and payload.category != "any":
        relaxed.append("category")
        candidates = apply_filters(use_category=False, use_budget=True, use_metal_color=False)

    if not candidates and payload.budget_max_jpy is not None:
        relaxed.append("budget_max_jpy")
        candidates = apply_filters(use_category=False, use_budget=False, use_metal_color=False)

    terms = [t for t in re.split(r"[\s,、　]+", payload.query) if t]
    candidates.sort(key=lambda p: _matches_query(p, terms), reverse=True)

    limit = payload.limit or 3
    results = candidates[:limit]

    response = {"count": len(results), "products": results}

    if relaxed:
        relaxed_labels = "・".join(_RELAXATION_LABELS[key] for key in relaxed)
        note = (
            f"指定条件({relaxed_labels})に完全一致する商品がなかったため、"
            "その条件を緩めた代替候補を返しています。在庫切れとは案内せず、"
            "条件を緩めたことわりを一言添えて紹介してください。"
        )
        if "budget_max_jpy" in relaxed:
            note += "予算を超える候補は「少しご予算を超えますが」と断ってから提示してください。"
        response["relaxed_filters"] = relaxed
        response["note"] = note

    return response
