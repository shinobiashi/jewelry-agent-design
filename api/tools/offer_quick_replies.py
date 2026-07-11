from pydantic import BaseModel, Field

NAME = "offer_quick_replies"
DESCRIPTION = (
    "顧客に二択〜三択で選んでもらう質問をする際、選択肢をチャットUI上にチップとして表示するために呼ぶ。"
    "質問文そのものは通常のテキスト応答で伝え、本ツールは選択肢のリストのみを渡す。自由記述で答えてほしい質問には呼ばない。"
)

PARAMETERS_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "options": {
            "type": "array",
            "items": {"type": "string"},
            "description": "選択肢のラベル(2〜4個。例: ['ゴールド系', 'シルバー系', '分からない'])",
        }
    },
    "required": ["options"],
}


class OfferQuickRepliesInput(BaseModel):
    options: list[str] = Field(min_length=2, max_length=4)


def offer_quick_replies(payload: OfferQuickRepliesInput) -> dict:
    return {"quick_replies": payload.options}
