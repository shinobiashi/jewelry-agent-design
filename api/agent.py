import base64
import re
import time
from pathlib import Path

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from config import settings
from logging_utils import log_event
from tools import TOOL_NAMES, TOOLS, call_tool

SYSTEM_INSTRUCTION = (Path(__file__).resolve().parent / "prompts" / "system.md").read_text(encoding="utf-8")

MAX_TOOL_ROUNDS = 8

MAX_RATE_LIMIT_RETRIES = 3
BASE_BACKOFF_SECONDS = 1.0
RATE_LIMIT_REPLY = "ただいま混み合っております。恐れ入りますが、少し待ってからもう一度お送りください。"


def _extract_retry_delay_seconds(exc: genai_errors.APIError) -> float | None:
    details = getattr(exc, "details", None)
    if not isinstance(details, dict):
        return None

    for item in details.get("error", {}).get("details", []):
        if not isinstance(item, dict) or not str(item.get("@type", "")).endswith("RetryInfo"):
            continue
        delay = item.get("retryDelay")
        if isinstance(delay, str) and delay.endswith("s"):
            try:
                return float(delay[:-1])
            except ValueError:
                return None
    return None


def _compute_backoff_delay(attempt: int, exc: genai_errors.APIError) -> float:
    server_delay = _extract_retry_delay_seconds(exc)
    if server_delay is not None:
        return server_delay
    return BASE_BACKOFF_SECONDS * (2**attempt)


def _generate_content_with_retry(client: genai.Client, sleep_fn=None, **kwargs):
    # Resolved at call time (not bound as a default parameter value) so that
    # patching time.sleep in tests actually takes effect.
    sleep = sleep_fn or time.sleep
    attempt = 0
    while True:
        try:
            return client.models.generate_content(**kwargs)
        except genai_errors.ClientError as exc:
            if exc.code != 429 or attempt >= MAX_RATE_LIMIT_RETRIES:
                raise
            sleep(_compute_backoff_delay(attempt, exc))
            attempt += 1


# Safety net: the model is instructed (system.md) to always call tools via
# function calling and never write the call syntax into its reply text, but
# weaker models occasionally leak a pseudo-code line like
# "offer_quick_replies(options=[...])" into otherwise-normal prose even
# while also making the real function call. Strip any such leaked syntax
# before it reaches the customer.
_LEAKED_TOOL_CALL_PATTERN = re.compile(r"\b(?:" + "|".join(re.escape(name) for name in TOOL_NAMES) + r")\s*\([^()]*\)\.?")

# Safety net: system.md also instructs the model to never narrate its own
# process ("（現在、商品をお調べしています）", "※ツールを呼びます。") instead of
# just calling tools silently and replying once it has something to say.
# Reproduced live with weaker models regardless of the instruction, so strip
# it defensively too. Keyed on vocabulary that only makes sense as
# self-narration (a real customer-facing footnote like "（税込）" or
# "※送料無料" never mentions these) to avoid stripping legitimate asides.
_NARRATION_KEYWORDS = [
    "ツール",
    "検索中",
    "処理中",
    "確認中",
    "お調べして",
    "実行します",
    "回答を待つ",
    "内部処理",
    "function call",
]
_NARRATION_KEYWORD_GROUP = "|".join(re.escape(keyword) for keyword in _NARRATION_KEYWORDS)
_NARRATION_PAREN_PATTERN = re.compile(r"[（(][^）()]*(?:" + _NARRATION_KEYWORD_GROUP + r")[^）()]*[）)]")
_NARRATION_LINE_PATTERN = re.compile(r"^[ \t]*※[^\n]*(?:" + _NARRATION_KEYWORD_GROUP + r")[^\n]*$", re.MULTILINE)


def _strip_leaked_tool_call_syntax(text: str) -> str:
    return _LEAKED_TOOL_CALL_PATTERN.sub("", text)


def _strip_stage_direction_narration(text: str) -> str:
    cleaned = _NARRATION_PAREN_PATTERN.sub("", text)
    cleaned = _NARRATION_LINE_PATTERN.sub("", cleaned)
    return cleaned


# Safety net: the model can drift into predicting the rest of the
# conversation - writing a fictitious customer reply after its own turn,
# introduced with a chat-transcript-style role label ("user", "ユーザー",
# "お客様", ...). Once such a label line appears, everything from it onward
# is fabricated dialogue, not something to show the customer - cut the
# reply off right before it. Scoped tightly to (a) a line that is *only*
# the label (optionally with a trailing colon) or (b) a line starting with
# the label, a colon, and dialogue, so ordinary prose that merely mentions
# "お客様" mid-sentence (with no colon, and more text around it) is left
# untouched.
_ROLE_LABELS = ["user", "assistant", "model", "ユーザー", "お客様", "店員"]
_ROLE_LABEL_GROUP = "|".join(re.escape(label) for label in _ROLE_LABELS)
_ROLE_LABEL_LINE_PATTERN = re.compile(
    rf"^[ \t]*(?:{_ROLE_LABEL_GROUP})[ \t]*[:：]?[ \t]*$"
    rf"|^[ \t]*(?:{_ROLE_LABEL_GROUP})[ \t]*[:：][ \t]*\S.*$",
    re.IGNORECASE | re.MULTILINE,
)


def _truncate_at_role_label(text: str) -> str:
    match = _ROLE_LABEL_LINE_PATTERN.search(text)
    if match is None:
        return text
    return text[: match.start()]


def _sanitize_reply(text: str) -> str:
    cleaned = _truncate_at_role_label(text)
    cleaned = _strip_leaked_tool_call_syntax(cleaned)
    cleaned = _strip_stage_direction_narration(cleaned)
    cleaned = re.sub(r"[ \t]+\n", "\n", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


# Safety net: even without a role label, the model can append a fabricated
# customer answer as the reply's last line - and that fabricated answer
# tends to match one of the very quick_replies options just offered (e.g.
# "10周年です" after offering "10周年" as a chip). Trim it off when the last
# line, once normalized, matches an offered option. Politeness suffixes
# ("です"/"でした"/"ですね") and trailing punctuation are normalized away
# first so "10周年" and "10周年です。" compare equal.
_POLITE_SUFFIX_PATTERN = re.compile(r"(です|でした|ですね)$")
_TRAILING_PUNCTUATION_PATTERN = re.compile(r"[。！？]+$")


def _normalize_echo_candidate(text: str) -> str:
    normalized = text.strip()
    normalized = _TRAILING_PUNCTUATION_PATTERN.sub("", normalized)
    normalized = _POLITE_SUFFIX_PATTERN.sub("", normalized)
    normalized = _TRAILING_PUNCTUATION_PATTERN.sub("", normalized)
    return normalized.strip()


def _strip_echoed_quick_reply_option(text: str, quick_reply_options: list[str]) -> str:
    if not quick_reply_options:
        return text

    lines = text.split("\n")
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        return text

    normalized_options = {_normalize_echo_candidate(option) for option in quick_reply_options}
    normalized_last_line = _normalize_echo_candidate(lines[-1])
    if not normalized_last_line or normalized_last_line not in normalized_options:
        return text

    lines.pop()
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines)


# Safety net: a round that only calls a record/lookup tool (e.g.
# set_customer_context) can also carry a short throwaway text segment where
# the model echoes back the customer's answer as a label ("10周年", "会話で
# 好みを伝える") instead of writing nothing. Concatenating every segment
# verbatim then leaks that echo in front of the real reply. A genuine reply
# segment either ends in sentence-final punctuation or is long enough to be
# actual prose; a bare echoed label is neither.
_SENTENCE_END_CHARS = "。？！"
_MIN_SUBSTANTIAL_SEGMENT_LENGTH = 30


def _is_substantial_segment(segment: str) -> bool:
    stripped = segment.strip()
    if any(char in stripped for char in _SENTENCE_END_CHARS):
        return True
    return len(stripped) >= _MIN_SUBSTANTIAL_SEGMENT_LENGTH


def _filter_reply_segments(segments: list[str]) -> list[str]:
    if len(segments) <= 1:
        # A single short segment is a legitimate short reply on its own
        # (e.g. a plain "はい、承知いたしました。"), not an echoed label
        # leaking in front of something else - never drop it.
        return segments

    *earlier, last = segments
    return [*(s for s in earlier if _is_substantial_segment(s)), last]


# Safety net: when a follow-up round does happen (a data tool forced it, or
# the UI-sync-only break above doesn't apply), the model has been observed
# repeating its own previous sentence verbatim before drifting into new
# (and sometimes hallucinated) content. Trim that repeated lead-in off the
# next segment before joining, using the previous segment's last sentence
# as the thing to look for.
_SENTENCE_SPLIT_PATTERN = re.compile(r"(?<=[。！？])")


def _last_sentence(text: str) -> str:
    stripped = text.strip()
    if not stripped:
        return ""
    parts = [p for p in _SENTENCE_SPLIT_PATTERN.split(stripped) if p.strip()]
    return parts[-1].strip() if parts else stripped


def _dedupe_segment_boundary(prev: str, nxt: str) -> str:
    last_sentence = _last_sentence(prev)
    stripped_next = nxt.lstrip()
    if last_sentence and stripped_next.startswith(last_sentence):
        return stripped_next[len(last_sentence) :].lstrip()
    return nxt


def _dedupe_adjacent_segments(segments: list[str]) -> list[str]:
    if len(segments) <= 1:
        return segments

    deduped = [segments[0]]
    for segment in segments[1:]:
        deduped.append(_dedupe_segment_boundary(deduped[-1], segment))
    return deduped


# Structural fix: offer_quick_replies/present_products/show_3d_model exist
# only to sync the UI (chips/cards/3D viewer) - the model never needs to see
# their function response and write more text. Asking for another
# generation round after one anyway is exactly where the model has been
# observed drifting into hallucinating the rest of the conversation
# (repeating its own last sentence, then fabricating the customer's next
# reply). If every tool called this round is one of these AND the model
# already has real reply text, stop after this round instead of looping.
# A round that also calls a data tool (set_customer_context,
# lookup_gift_symbolism, save_style_profile, search_products,
# suggest_upsell) still needs a follow-up round to act on that result, so
# the loop continues as before.
_UI_SYNC_ONLY_TOOLS = {"offer_quick_replies", "present_products", "show_3d_model", "create_gift_page"}


def _is_ui_sync_only_round(called_tool_names: set[str]) -> bool:
    return bool(called_tool_names) and called_tool_names <= _UI_SYNC_ONLY_TOOLS


class SessionState:
    def __init__(self) -> None:
        self.history: list[types.Content] = []
        self.customer_context: dict = {}
        self.style_profile: dict = {}


_SESSIONS: dict[str, SessionState] = {}
_client: genai.Client | None = None


def get_client() -> genai.Client:
    global _client
    if _client is None:
        _client = genai.Client(api_key=settings.gemini_api_key)
    return _client


def get_session(session_id: str) -> SessionState:
    return _SESSIONS.setdefault(session_id, SessionState())


def _sniff_image_mime_type(image_bytes: bytes) -> str:
    if image_bytes.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if image_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if image_bytes.startswith(b"RIFF") and image_bytes[8:12] == b"WEBP":
        return "image/webp"
    if image_bytes.startswith(b"GIF87a") or image_bytes.startswith(b"GIF89a"):
        return "image/gif"
    return "image/jpeg"


def _build_user_parts(message: str, image_base64: str | None) -> list[types.Part]:
    parts: list[types.Part] = []
    if message:
        parts.append(types.Part.from_text(text=message))
    if image_base64:
        image_bytes = base64.b64decode(image_base64)
        parts.append(types.Part.from_bytes(data=image_bytes, mime_type=_sniff_image_mime_type(image_bytes)))
    return parts


def _extract_quick_replies(tool_events: list[dict]) -> list[str] | None:
    for event in reversed(tool_events):
        replies = event["result"].get("quick_replies")
        if replies:
            return replies
    return None


def _extract_product_cards(tool_events: list[dict]) -> list[dict] | None:
    # present_products (not the raw search_products results) is the source
    # of truth for cards, so the UI never shows an item the reply text
    # doesn't actually mention.
    for event in reversed(tool_events):
        if event["tool"] == "present_products":
            return event["result"].get("products")
    return None


def _extract_model_url(tool_events: list[dict]) -> str | None:
    for event in reversed(tool_events):
        if event["tool"] == "show_3d_model":
            return event["result"].get("glb_url")
    return None


def _extract_gift_page(tool_events: list[dict]) -> dict | None:
    for event in reversed(tool_events):
        if event["tool"] != "create_gift_page":
            continue
        result = event["result"]
        if "error" in result:
            return None
        return {
            "gift_id": result.get("gift_id"),
            "gift_url": result.get("gift_url"),
            "qr_code_data_uri": result.get("qr_code_data_uri"),
        }
    return None


def run_turn(session_id: str, message: str, image_base64: str | None = None) -> dict:
    session = get_session(session_id)
    client = get_client()

    history_checkpoint = len(session.history)
    session.history.append(types.Content(role="user", parts=_build_user_parts(message, image_base64)))

    tool_events: list[dict] = []
    # Gemini sometimes writes the substantive reply in the same turn as a
    # function call (e.g. it narrates the proposal, then calls
    # present_products to sync the UI cards, all in one message). Collect
    # text from every round rather than only the final tool-call-free one,
    # or that narration is silently dropped and only a short trailing
    # follow-up survives as the reply.
    reply_segments: list[str] = []

    try:
        for _ in range(MAX_TOOL_ROUNDS):
            response = _generate_content_with_retry(
                client,
                model=settings.gemini_model,
                contents=session.history,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    tools=TOOLS,
                    # Belt-and-suspenders against the model drifting into
                    # writing the customer's next turn for them: stop
                    # generation outright if it starts one. _sanitize_reply
                    # still catches labels this doesn't (e.g. "user:" with
                    # no leading newline, or other role labels).
                    stop_sequences=["\nuser\n", "\nuser:"],
                ),
            )
            candidate = response.candidates[0]
            session.history.append(candidate.content)

            segment = response.text or ""
            if segment:
                reply_segments.append(segment)

            # candidate.content.parts can be None (e.g. an empty/blocked
            # response) even though finish_reason looks normal.
            parts = candidate.content.parts or []
            function_calls = [part.function_call for part in parts if part.function_call]

            if not function_calls:
                break

            function_response_parts = []
            for fc in function_calls:
                args = dict(fc.args or {})
                started_at = time.monotonic()
                result = call_tool(fc.name, args)
                latency_ms = int((time.monotonic() - started_at) * 1000)

                log_event(
                    {
                        "message": "tool_call",
                        "session_id": session_id,
                        "tool": fc.name,
                        "args": args,
                        "latency_ms": latency_ms,
                        "result_count": result.get("count") if isinstance(result, dict) else None,
                        "gift_id": result.get("gift_id") if isinstance(result, dict) else None,
                        "reason_type": result.get("reason_type") if isinstance(result, dict) else None,
                        "error": result.get("error") if isinstance(result, dict) else None,
                    }
                )

                if fc.name == "set_customer_context":
                    session.customer_context.update(result)
                elif fc.name == "save_style_profile":
                    session.style_profile.update(result)

                tool_events.append({"tool": fc.name, "args": args, "result": result, "latency_ms": latency_ms})
                function_response_parts.append(types.Part.from_function_response(name=fc.name, response=result))

            session.history.append(types.Content(role="user", parts=function_response_parts))

            called_tool_names = {fc.name for fc in function_calls}
            if _is_ui_sync_only_round(called_tool_names) and any(_is_substantial_segment(s) for s in reply_segments):
                break
        else:
            if not reply_segments:
                reply_segments.append("申し訳ございません、うまく応答をまとめられませんでした。もう一度お伝えいただけますか?")
    except genai_errors.ClientError as exc:
        # Roll back to before this turn so a retry doesn't send a corrupted
        # history (an unanswered user turn followed by another user turn).
        del session.history[history_checkpoint:]
        if exc.code == 429:
            # Retries inside _generate_content_with_retry were exhausted.
            # Degrade gracefully instead of surfacing a 500 to the customer.
            return {
                "reply": RATE_LIMIT_REPLY,
                "tool_events": [],
                "quick_replies": None,
                "product_cards": None,
                "model_url": None,
            }
        raise
    except Exception:
        del session.history[history_checkpoint:]
        raise

    segments = _filter_reply_segments(_dedupe_adjacent_segments(reply_segments))
    reply_text = _sanitize_reply("\n\n".join(segments))
    quick_replies = _extract_quick_replies(tool_events)
    reply_text = _strip_echoed_quick_reply_option(reply_text, quick_replies or [])

    return {
        "reply": reply_text,
        "tool_events": tool_events,
        "quick_replies": quick_replies,
        "product_cards": _extract_product_cards(tool_events),
        "model_url": _extract_model_url(tool_events),
        "gift_page": _extract_gift_page(tool_events),
    }
