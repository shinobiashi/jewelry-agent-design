from typing import Literal

from pydantic import BaseModel

from .catalog import load_gift_symbolism, normalize_stone_name

NAME = "lookup_gift_symbolism"
DESCRIPTION = (
    "ギフトの理由に対応する象徴データ(誕生石・石言葉・記念年の意味など)を確定マスタから取得する。"
    "誕生石や記念年の意味を語る前に必ず呼ぶこと。推測で語ってはいけない。"
    "特定の石(商品に使われている石など)の石言葉だけを確認したいときは、"
    "stone_name だけを指定して呼んでもよい(誕生月と無関係に、マスタに収録された石なら引ける)。"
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
        "stone_name": {
            "type": "string",
            "description": "石言葉を確認したい石の名前(日本語または英語、例: 'ルビー' / 'ruby')。商品に使われている石の意味を語る前の確認などに使う。",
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
    stone_name: str | None = None


def _find_stone_by_name(data: dict, stone_name: str) -> dict | None:
    normalized = normalize_stone_name(stone_name)

    for birthstone in data["birthstones"]:
        candidates = [birthstone["name_jp"], birthstone["name_en"]]
        if any(normalized in candidate or candidate in normalized for candidate in candidates):
            return {
                "name_jp": birthstone["name_jp"],
                "name_en": birthstone["name_en"],
                "meaning": birthstone["meaning"],
            }
        for alt in birthstone.get("alternative_stones", []):
            candidates = [alt["name_jp"], alt["name_en"]]
            if any(normalized in candidate or candidate in normalized for candidate in candidates):
                return alt

    return None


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

    if payload.stone_name:
        stone = _find_stone_by_name(data, payload.stone_name)
        if stone:
            result["stone"] = stone
        else:
            result["stone_note"] = (
                f"'{payload.stone_name}' はマスタに収録されていません。この石の石言葉・意味には触れず、質感やデザイン・輝きなど見た目の魅力で語ってください。"
            )

    if len(result) == 1:
        result["note"] = "このギフト理由には確定マスタデータがありません。誕生石・記念年などの事実は語らず、定番・人気デザインを軸に提案してください。"

    return result
