from typing import Literal

from pydantic import BaseModel

from .catalog import load_products

NAME = "suggest_upsell"
DESCRIPTION = (
    "顧客が購入意思を示した商品に対し、相性の良い追加商品を1点だけ取得する。1会話につき1回まで。手持ちスタイルプロファイルがあれば組み合わせ根拠に使う。"
)

PARAMETERS_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "base_product_id": {"type": "integer"},
        "upsell_type": {
            "type": "string",
            "enum": ["layering", "matching_set", "chain_upgrade", "gift_wrapping"],
            "description": "layering=重ね付け, matching_set=セット提案, chain_upgrade=チェーン変更, gift_wrapping=ラッピング",
        },
    },
    "required": ["base_product_id"],
}


class SuggestUpsellInput(BaseModel):
    base_product_id: int
    upsell_type: Literal["layering", "matching_set", "chain_upgrade", "gift_wrapping"]


_REASONS = {
    "gift_wrapping": "大切な贈り物にふさわしい、専用ボックスでのラッピングをおすすめします。",
    "chain_upgrade": "より上質なチェーンへのアップグレードで、ペンダントの魅力をさらに引き立てます。",
    "layering": "重ね付けをすることで、お手持ちのアイテムとの印象の違いを楽しんでいただけます。",
    "matching_set": "同じ石・雰囲気のアイテムでセットにすると、統一感のあるコーディネートになります。",
}


def suggest_upsell(payload: SuggestUpsellInput) -> dict:
    products = load_products()
    base = next((p for p in products if p["id"] == payload.base_product_id), None)
    if base is None:
        return {"error": f"base_product_id {payload.base_product_id} not found"}

    candidate: dict | None = None

    if payload.upsell_type == "gift_wrapping":
        candidate = next((p for p in products if p["category"] == "gift_wrapping"), None)

    elif payload.upsell_type == "chain_upgrade":
        chains = sorted(
            (p for p in products if p["category"] == "chain" and p["id"] != base["id"]),
            key=lambda p: (p.get("metal_color") == base.get("metal_color"), int(p["prices"]["price"])),
            reverse=True,
        )
        candidate = chains[0] if chains else None

    elif payload.upsell_type == "layering":
        necklaces = [p for p in products if p["category"] == "necklace" and p["id"] != base["id"]]
        necklaces.sort(key=lambda p: p.get("style") == base.get("style"), reverse=True)
        candidate = necklaces[0] if necklaces else None

    elif payload.upsell_type == "matching_set":
        sets = [p for p in products if p["category"] in ("ring", "earring", "bracelet") and p["id"] != base["id"]]
        sets.sort(
            key=lambda p: (
                p.get("stone") == base.get("stone"),
                p.get("style") == base.get("style"),
            ),
            reverse=True,
        )
        candidate = sets[0] if sets else None

    if candidate is None:
        return {"error": f"no suitable upsell candidate for upsell_type={payload.upsell_type}"}

    return {
        "upsell_type": payload.upsell_type,
        "reason": _REASONS[payload.upsell_type],
        "product": candidate,
    }
