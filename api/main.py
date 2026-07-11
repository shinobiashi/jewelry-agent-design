from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from agent import run_turn
from config import settings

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


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> dict:
    return run_turn(request.session_id, request.message, request.image_base64)
