import time
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from agent import run_turn
from config import settings
from gift_store import add_reaction, get_gift_page
from logging_utils import log_event

app = FastAPI(title="Jewelry Concierge Agent API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    session_id: str
    message: str
    image_base64: str | None = None


class ChatResponse(BaseModel):
    reply: str
    tool_events: list[dict]
    quick_replies: list[str] | None = None
    product_cards: list[dict] | None = None
    model_url: str | None = None
    gift_page: dict | None = None


class GiftReactionRequest(BaseModel):
    gift_id: str
    reaction_type: Literal["love_it", "happy", "size_concern"]
    message: str | None = None


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> dict:
    return run_turn(request.session_id, request.message, request.image_base64)


@app.get("/gift-page/{gift_id}")
def get_gift_page_endpoint(gift_id: str) -> dict:
    record = get_gift_page(gift_id)
    if record is None:
        raise HTTPException(status_code=404, detail="gift page not found")
    return record


@app.post("/gift-reaction")
def post_gift_reaction(request: GiftReactionRequest) -> dict:
    record = add_reaction(
        request.gift_id,
        {
            "reaction_type": request.reaction_type,
            "message": request.message,
            "reacted_at": time.time(),
        },
    )
    if record is None:
        raise HTTPException(status_code=404, detail="gift page not found")

    log_event(
        {
            "message": "gift_reaction",
            "gift_id": request.gift_id,
            "product_id": record.get("product_id"),
            "reason_type": record.get("reason_type"),
            "reaction_type": request.reaction_type,
            "has_message": bool(request.message),
        }
    )

    return {"status": "ok"}
