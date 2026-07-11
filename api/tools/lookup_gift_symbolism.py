from typing import Literal

from pydantic import BaseModel

from .catalog import load_gift_symbolism

NAME = "lookup_gift_symbolism"
DESCRIPTION = (
    "ギフトの理由に対応する象徴データ(誕生石・石言葉・記念年の意味など)を確定マスタから取得する。"
    "誕生石や記念年の意味を語る前に必ず呼ぶこと。推測で語ってはいけない。"
)

PARAMETERS_JSON_SCHEMA = {
    "type": "object",
    "properties": {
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
            ],
        },
        "birth_month": {
            "type": "integer",
            "description": "誕生日・出産祝いの場合の対象月(1-12)",
        },
        "anniversary_years": {
            "type": "integer",
            "description": "記念日の場合の周年数",
        },
    },
    "required": ["gift_reason"],
}


class LookupGiftSymbolismInput(BaseModel):
    gift_reason: Literal[
        "birthday",
        "wedding_anniversary",
        "dating_anniversary",
        "birth_celebration",
        "mothers_day",
        "graduation_coming_of_age",
        "proposal_engagement",
        "milestone_celebration",
        "apology_gratitude",
    ]
    birth_month: int | None = None
    anniversary_years: int | None = None


def lookup_gift_symbolism(payload: LookupGiftSymbolismInput) -> dict:
    data = load_gift_symbolism()
    result: dict = {"gift_reason": payload.gift_reason}

    if payload.gift_reason in ("birthday", "birth_celebration") and payload.birth_month:
        result["birthstone"] = next((b for b in data["birthstones"] if b["month"] == payload.birth_month), None)

    if payload.gift_reason == "wedding_anniversary" and payload.anniversary_years:
        exact = next(
            (a for a in data["wedding_anniversaries"] if a["years"] == payload.anniversary_years),
            None,
        )
        if exact:
            result["anniversary"] = exact
        else:
            result["nearest_anniversary"] = min(
                data["wedding_anniversaries"],
                key=lambda a: abs(a["years"] - payload.anniversary_years),
            )

    if payload.gift_reason == "birth_celebration":
        result["motifs"] = data["birth_celebration_motifs"]

    if payload.gift_reason == "graduation_coming_of_age":
        result["motifs"] = data["coming_of_age_graduation_motifs"]

    if len(result) == 1:
        result["note"] = "このギフト理由には確定マスタデータがありません。誕生石・記念年などの事実は語らず、定番・人気デザインを軸に提案してください。"

    return result
