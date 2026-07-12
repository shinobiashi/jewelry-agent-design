import base64
import io
import time
import uuid
from typing import Literal

import qrcode
from pydantic import BaseModel

from config import settings
from gift_store import save_gift_page

from .catalog import load_products

NAME = "create_gift_page"
DESCRIPTION = (
    "顧客が商品の購入を確定させたら呼ぶ。受取人向けのギフトストーリーページを生成し、"
    "同梱用のQRコードとURLを発行する。1回の購入につき1回だけ呼ぶこと。"
)

PARAMETERS_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "product_id": {"type": "integer", "description": "購入が確定した商品のID"},
        "reason_text": {
            "type": "string",
            "description": (
                "この商品が選ばれた理由。提案時に本文で語った誕生石・記念年・スタイルの理由をそのまま"
                "1〜2文で再利用する。推測や新しい情報を書き足さない。"
            ),
        },
        "reason_type": {
            "type": "string",
            "enum": ["birthstone", "anniversary", "style_match", "other"],
            "description": (
                "提案根拠の分類。誕生石が理由の中心なら birthstone、記念年なら anniversary、"
                "スタイル一致が中心なら style_match、それ以外は other。"
            ),
        },
        "buyer_message": {
            "type": "string",
            "description": (
                "贈り主から受取人へのメッセージ。顧客が口頭で伝えた文面があればそのまま使う。"
                "特に指定がなければ、これまでの会話から短く温かい一文を店員として書く。"
            ),
        },
    },
    "required": ["product_id", "reason_text", "reason_type", "buyer_message"],
}


class CreateGiftPageInput(BaseModel):
    product_id: int
    reason_text: str
    reason_type: Literal["birthstone", "anniversary", "style_match", "other"]
    buyer_message: str


def _generate_qr_data_uri(url: str) -> str:
    image = qrcode.make(url)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def create_gift_page(payload: CreateGiftPageInput) -> dict:
    product = next((p for p in load_products() if p["id"] == payload.product_id), None)
    if product is None:
        return {"error": f"product_id {payload.product_id} not found"}

    gift_id = uuid.uuid4().hex[:12]
    gift_url = f"{settings.frontend_base_url.rstrip('/')}/gift/{gift_id}"

    record = {
        "gift_id": gift_id,
        "created_at": time.time(),
        "product_id": product["id"],
        "product_name": product["name"],
        "product_image": product["images"][0]["src"] if product.get("images") else None,
        "product_price": product["prices"]["price"],
        "glb_url": product.get("glb_url"),
        "reason_text": payload.reason_text,
        "reason_type": payload.reason_type,
        "buyer_message": payload.buyer_message,
        "reactions": [],
    }
    save_gift_page(record)

    return {
        "gift_id": gift_id,
        "gift_url": gift_url,
        "qr_code_data_uri": _generate_qr_data_uri(gift_url),
        "product_id": product["id"],
        "product_name": product["name"],
        "reason_type": payload.reason_type,
    }
