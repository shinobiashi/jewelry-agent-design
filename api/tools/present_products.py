from pydantic import BaseModel, Field

from .catalog import load_products

NAME = "present_products"
DESCRIPTION = (
    "search_products の候補から、実際に本文で提案する商品を確定してチャットUIのカードに表示する。"
    "本文で言及していない商品のカードが出るのを防ぐため、商品を紹介する最終応答の直前に必ず呼び、"
    "本文で触れる商品の product_id・理由・本命かどうかだけを指定すること。"
    "これはカード表示専用のツールで、本文の代わりにはならない。商品名・価格・提案理由は"
    "必ず本文の文章として書いてから呼ぶこと。reason は本文を書かずに済ませるための場所ではない。"
)

PARAMETERS_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "products": {
            "type": "array",
            "minItems": 1,
            "maxItems": 3,
            "items": {
                "type": "object",
                "properties": {
                    "product_id": {"type": "integer"},
                    "reason": {
                        "type": "string",
                        "description": "この商品を選んだ理由(本文と同じ趣旨で1文)",
                    },
                    "is_primary": {
                        "type": "boolean",
                        "description": "本命の1点なら true、代替案なら false",
                    },
                },
                "required": ["product_id", "reason", "is_primary"],
            },
        }
    },
    "required": ["products"],
}


class PresentedProduct(BaseModel):
    product_id: int
    reason: str
    is_primary: bool


class PresentProductsInput(BaseModel):
    products: list[PresentedProduct] = Field(min_length=1, max_length=3)


def present_products(payload: PresentProductsInput) -> dict:
    catalog = {p["id"]: p for p in load_products()}

    presented = []
    missing_ids = []
    for item in payload.products:
        product = catalog.get(item.product_id)
        if product is None:
            missing_ids.append(item.product_id)
            continue
        presented.append({**product, "reason": item.reason, "is_primary": item.is_primary})

    result: dict = {"count": len(presented), "products": presented}
    if missing_ids:
        result["error"] = f"unknown product_id(s): {missing_ids}"

    return result
