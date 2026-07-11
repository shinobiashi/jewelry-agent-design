import re
from typing import Literal

from pydantic import BaseModel

from .catalog import load_products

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
    return sum(1 for term in terms if term and term in haystack)


def search_products(payload: SearchProductsInput) -> dict:
    products = load_products()

    candidates = [p for p in products if p.get("category") != "gift_wrapping"]

    if payload.category and payload.category != "any":
        candidates = [p for p in candidates if p.get("category") == payload.category]

    if payload.budget_max_jpy is not None:
        candidates = [p for p in candidates if int(p["prices"]["price"]) <= payload.budget_max_jpy]

    if payload.metal_color:
        candidates = [p for p in candidates if p.get("metal_color") == payload.metal_color]

    terms = [t for t in re.split(r"[\s,、　]+", payload.query) if t]
    candidates.sort(key=lambda p: _matches_query(p, terms), reverse=True)

    limit = payload.limit or 3
    results = candidates[:limit]

    return {"count": len(results), "products": results}
