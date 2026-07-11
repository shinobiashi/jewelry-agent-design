from typing import Literal

from pydantic import BaseModel

NAME = "save_style_profile"
DESCRIPTION = (
    "顧客の好みのスタイル属性を保存する。入力経路は2つ: "
    "(a)アップロードされた手持ちジュエリー写真の解析直後、"
    "(b)写真がない場合の会話ヒアリングで好みが把握できた時点。"
    "写真そのものは保存しない(属性のみ保持し破棄)。"
)

PARAMETERS_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "source": {
            "type": "string",
            "enum": ["photo", "conversation"],
            "description": "プロファイルの入力経路。写真解析なら photo、会話ヒアリングなら conversation",
        },
        "metal_color": {
            "type": "string",
            "enum": ["yellow_gold", "pink_gold", "white_gold", "platinum_silver", "mixed", "unknown"],
        },
        "style": {
            "type": "string",
            "enum": ["delicate_minimal", "bold_statement", "classic_elegant", "casual", "vintage", "unknown"],
        },
        "motif": {
            "type": "string",
            "description": "モチーフ傾向(nature / animal / geometric / heart / none など)",
        },
        "stone": {
            "type": "string",
            "description": "石の傾向(diamond / colored_gem / pearl / none など)",
        },
        "chain_type": {
            "type": "string",
            "description": "チェーンの種類(azuki / venetian / omega / unknown)",
        },
        "size_impression": {
            "type": "string",
            "enum": ["small_delicate", "medium", "large_statement", "unknown"],
            "description": "サイズ感・ボリューム感の好み",
        },
        "confidence": {
            "type": "number",
            "description": "抽出の確信度 0.0-1.0。低い場合は顧客に口頭確認する",
        },
    },
    "required": ["source", "metal_color", "style"],
}


class SaveStyleProfileInput(BaseModel):
    source: Literal["photo", "conversation"]
    metal_color: Literal["yellow_gold", "pink_gold", "white_gold", "platinum_silver", "mixed", "unknown"]
    style: Literal["delicate_minimal", "bold_statement", "classic_elegant", "casual", "vintage", "unknown"]
    motif: str | None = None
    stone: str | None = None
    chain_type: str | None = None
    size_impression: Literal["small_delicate", "medium", "large_statement", "unknown"] | None = None
    confidence: float | None = None


def save_style_profile(payload: SaveStyleProfileInput) -> dict:
    return payload.model_dump(mode="json", exclude_none=True)
