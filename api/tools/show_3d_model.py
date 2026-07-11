from pydantic import BaseModel

from .catalog import load_products

NAME = "show_3d_model"
DESCRIPTION = "商品の3Dモデル(GLB)をチャットUI上のビューアに表示する。顧客が候補に興味を示したら積極的に使う。"

PARAMETERS_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "product_id": {"type": "integer"},
        "highlight": {
            "type": "string",
            "description": "注目してほしいポイント(例: 'エメラルドの透過表現' 'チェーンの留め具')",
        },
    },
    "required": ["product_id"],
}


class ShowThreeDModelInput(BaseModel):
    product_id: int
    highlight: str | None = None


def show_3d_model(payload: ShowThreeDModelInput) -> dict:
    product = next((p for p in load_products() if p["id"] == payload.product_id), None)
    if product is None:
        return {"error": f"product_id {payload.product_id} not found"}

    return {
        "product_id": product["id"],
        "name": product["name"],
        "glb_url": product.get("glb_url"),
        "highlight": payload.highlight,
    }
