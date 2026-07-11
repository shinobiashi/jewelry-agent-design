from typing import Literal

from pydantic import BaseModel, Field

NAME = "set_customer_context"
DESCRIPTION = "ヒアリングで得た顧客の購買コンテキストを保存する。用途と予算が判明した時点で必ず呼ぶ。"

PARAMETERS_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "occasion": {
            "type": "string",
            "enum": [
                "gift_partner",
                "gift_family",
                "gift_friend",
                "self_reward",
                "anniversary",
                "other",
            ],
            "description": "購入の用途",
        },
        "recipient_relation": {
            "type": "string",
            "description": "贈る相手との関係(妻・母・友人など)。自分用なら 'self'",
        },
        "gift_reason": {
            "type": "string",
            "enum": [
                "birthday",
                "wedding_anniversary",
                "dating_anniversary",
                "birth_celebration",
                "mothers_day",
                "graduation_coming_of_age",
                "proposal_engagement",
                "milestone_celebration",
                "apology_gratitude",
                "none",
            ],
            "description": "ギフトを贈る理由。提案の意味付けの核になるため必ず聞く。自分用なら 'none'",
        },
        "recipient_birth_month": {
            "type": "integer",
            "description": "相手の誕生月(1-12)。誕生日ギフトまたは出産祝いのとき聞く。誕生石提案に使う",
        },
        "anniversary_years": {
            "type": "integer",
            "description": "結婚・交際記念日の場合の周年数。記念年ジュエリー(10周年=スイートテン等)の提案に使う",
        },
        "budget_min_jpy": {"type": "integer"},
        "budget_max_jpy": {"type": "integer"},
        "notes": {
            "type": "string",
            "description": "その他ヒアリングで得た情報(相手の年代、好きな色、金属アレルギー等)",
        },
    },
    "required": ["occasion", "budget_max_jpy"],
}


class SetCustomerContextInput(BaseModel):
    occasion: Literal["gift_partner", "gift_family", "gift_friend", "self_reward", "anniversary", "other"]
    recipient_relation: str | None = None
    gift_reason: (
        Literal[
            "birthday",
            "wedding_anniversary",
            "dating_anniversary",
            "birth_celebration",
            "mothers_day",
            "graduation_coming_of_age",
            "proposal_engagement",
            "milestone_celebration",
            "apology_gratitude",
            "none",
        ]
        | None
    ) = None
    recipient_birth_month: int | None = Field(default=None, ge=1, le=12)
    anniversary_years: int | None = None
    budget_min_jpy: int | None = None
    budget_max_jpy: int
    notes: str | None = None


def set_customer_context(payload: SetCustomerContextInput) -> dict:
    return payload.model_dump(mode="json", exclude_none=True)
