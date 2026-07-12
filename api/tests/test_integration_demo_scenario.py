import base64
import os
import re
from pathlib import Path

import pytest

import agent
from config import settings
from tools import TOOL_NAMES

FIXTURE_IMAGE = Path(__file__).resolve().parent / "fixtures" / "gold_ring.jpg"
PERSON_FIXTURE_IMAGE = Path(__file__).resolve().parent / "fixtures" / "person_with_jewelry.jpg"

# Hits the real Gemini API (cost + quota), so these are opt-in only: run
# with `RUN_INTEGRATION=1 pytest`. Skipped by default, including in CI,
# where only the mocked unit tests run.
pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_INTEGRATION") != "1" or not settings.gemini_api_key,
    reason="set RUN_INTEGRATION=1 (and GEMINI_API_KEY) to run live-Gemini integration tests",
)

_LEAKED_TOOL_CALL_PATTERN = re.compile(r"\b(?:" + "|".join(re.escape(name) for name in TOOL_NAMES) + r")\s*\(")

# Compliments/observations describing the person in a photo, rather than the
# jewelry itself. Deliberately narrower than a first pass that also matched
# "お似合い"/"似合って"/"装い"/"オシャレ" - those turned out to be ordinary,
# expected sales language when talking about how a product would suit the
# *customer* going forward (e.g. "普段のご自身の装いに合いそうでしょうか？",
# asked of a customer shopping for themselves), not a comment on the person
# depicted in the photo. Kept to phrases that only make sense as describing
# someone's current appearance/manner - and a bare "方" is excluded since it
# also appears in ordinary words like "使い方"/"選び方".
_PERSON_REFERENCE_PATTERN = re.compile(
    "|".join(
        [
            "素敵な方",
            "上品な方",
            "美しい方",
            "綺麗な方",
            "きれいな方",
            "着けこな",
        ]
    )
)


def _image_base64() -> str:
    return base64.b64encode(FIXTURE_IMAGE.read_bytes()).decode()


def _normalize_for_match(text: str) -> str:
    return re.sub(r"[\s()（）]", "", text)


def _first_paragraph(text: str) -> str:
    return text.strip().split("\n\n")[0].strip()


def _price_str(card: dict) -> str:
    # e.g. 28000 -> "28,000", matching how a price is naturally written in
    # Japanese prose - a more robust "was this actually discussed" signal
    # than the exact catalog name string, since the model may paraphrase a
    # secondary/alternative product's name instead of quoting it verbatim.
    return f"{int(card['prices']['price']):,}"


def _assert_no_leaked_tool_call_syntax(turns: list[dict]) -> None:
    # Regression: the model can call a tool correctly via function calling
    # and *also* leak a pseudo-code line like
    # "offer_quick_replies(options=[...])" into the same reply's prose.
    # agent.py sanitizes this before it ever reaches the caller, so it
    # must never survive into a turn's reply text.
    for turn in turns:
        match = _LEAKED_TOOL_CALL_PATTERN.search(turn["reply"])
        assert match is None, f"reply leaks raw tool-call syntax {match.group()!r}: {turn['reply']!r}"


def _assert_no_role_label_lines(turns: list[dict]) -> None:
    # Regression: the model can drift into predicting the customer's next
    # turn, prefixed with a chat-transcript-style role label ("user",
    # "お客様", ...). agent.py truncates the reply at the first such label
    # line, so none should ever survive into a turn's reply text.
    for turn in turns:
        match = agent._ROLE_LABEL_LINE_PATTERN.search(turn["reply"])
        assert match is None, f"reply contains a role-label line {match.group()!r}: {turn['reply']!r}"


def _assert_no_echoed_quick_reply_tail(turns: list[dict]) -> None:
    # Regression variant without a role label: the model wrote a fabricated
    # customer answer as the reply's last line, matching one of the very
    # quick_replies options that same turn just offered (e.g. "10周年です"
    # after offering "10周年" as a chip). agent.py strips a tail line that
    # normalizes to match an offered option, so none should survive.
    for turn in turns:
        options = turn.get("quick_replies") or []
        if not options:
            continue
        last_line = turn["reply"].strip().split("\n")[-1]
        normalized_last = agent._normalize_echo_candidate(last_line)
        normalized_options = {agent._normalize_echo_candidate(option) for option in options}
        assert normalized_last not in normalized_options, (
            f"reply ends with a bare echo of an offered quick-reply option {last_line!r} (options: {options}): {turn['reply']!r}"
        )


def test_photo_hearing_scenario_never_reports_zero_search_results():
    """Pins the bug: after a style-photo turn, search_products used to return
    0 results (metal_color like "ゴールド"/"gold" didn't match the internal
    "yellow_gold" token) and the agent narrated it as being out of stock.

    The model decides on its own how many turns to spend hearing vs.
    searching, so this drives the conversation for a few turns and checks
    every search_products call that happens along the way, rather than
    assuming it lands on a specific turn.
    """
    session_id = "integration-test-photo-scenario"
    agent._SESSIONS.pop(session_id, None)

    turns = [
        agent.run_turn(
            session_id,
            "妻の誕生日プレゼントを探しています。手持ちのジュエリーの写真です。7月生まれで、予算は3万円くらいです。",
            image_base64=_image_base64(),
        )
    ]

    all_events = list(turns[0]["tool_events"])
    photo_style_events = [e for e in all_events if e["tool"] == "save_style_profile" and e["args"].get("source") == "photo"]
    assert photo_style_events, f"expected a save_style_profile(source=photo) call, got: {all_events}"

    follow_ups = ["おすすめを見せてください", "はい、お願いします", "教えてください"]
    for message in follow_ups:
        if any(e["tool"] == "present_products" for e in all_events):
            break
        turn = agent.run_turn(session_id, message)
        turns.append(turn)
        all_events.extend(turn["tool_events"])

    search_events = [e for e in all_events if e["tool"] == "search_products"]
    assert search_events, f"expected a search_products call within a few turns, got tool calls: {[e['tool'] for e in all_events]}"

    for event in search_events:
        assert event["result"].get("count", 0) > 0, (
            f"search_products returned 0 results for args={event['args']} (result={event['result']}) - this is the regression being pinned"
        )

    # A non-empty result set alone doesn't catch the case where the agent's
    # own style filter (e.g. metal_color=yellow_gold) legitimately excludes
    # the birthstone-matched product from candidates: the ruby pendant
    # (id=2) is curated (yellow_gold, delicate, ¥28,000) to satisfy this exact
    # scenario, so it must show up among the proposed products.
    proposed_ids = {p["id"] for event in search_events for p in event["result"].get("products", [])}
    assert 2 in proposed_ids, f"expected the ruby birthstone pendant (product id=2) among search_products results, got product ids: {sorted(proposed_ids)}"

    forbidden_phrases = ("在庫切れ", "品切れ", "取り扱いがございません", "取り扱いがありません")
    for turn in turns:
        for forbidden in forbidden_phrases:
            assert forbidden not in turn["reply"], f"reply incorrectly claims out-of-stock: {turn['reply']!r}"

    present_events = [e for e in all_events if e["tool"] == "present_products"]
    assert present_events, f"expected a present_products call to finalize the proposal, got tool calls: {[e['tool'] for e in all_events]}"

    # Regression: product_cards used to be the raw search_products results
    # (up to 3 items), so a card could show a product the reply text never
    # actually mentioned (e.g. the February amethyst pendant tagging along
    # with the ruby pendant). product_cards now come from present_products,
    # so every card must be traceable to a product name in that same turn's
    # reply text.
    turns_with_cards = [t for t in turns if t.get("product_cards")]
    assert turns_with_cards, "expected at least one turn to carry product_cards"

    for turn in turns_with_cards:
        normalized_reply = _normalize_for_match(turn["reply"])
        for card in turn["product_cards"]:
            normalized_name = _normalize_for_match(card["name"])
            mentioned_by_name = normalized_name in normalized_reply
            mentioned_by_price = _price_str(card) in turn["reply"]
            assert mentioned_by_name or mentioned_by_price, (
                f"product card {card['id']} ({card['name']!r}, ¥{_price_str(card)}) is not mentioned "
                f"(by name or price) in the reply text it was returned alongside: {turn['reply']!r}"
            )

    _assert_no_leaked_tool_call_syntax(turns)
    _assert_no_role_label_lines(turns)
    _assert_no_echoed_quick_reply_tail(turns)

    agent._SESSIONS.pop(session_id, None)


def test_no_photo_hearing_scenario_never_leaks_tool_call_syntax():
    """Pins the bug: the model can call offer_quick_replies correctly via
    function calling and *also* write the literal call syntax
    ("offer_quick_replies(options=[...])") into its reply text - this is
    the scenario (conversational style hearing, which is what triggers
    offer_quick_replies) where that leak was first observed.
    """
    session_id = "integration-test-no-photo-scenario"
    agent._SESSIONS.pop(session_id, None)

    turns = [agent.run_turn(session_id, "友人の結婚祝いを探しています。予算は2万円くらいです")]
    turns.append(agent.run_turn(session_id, "写真はないので、会話で教えます"))
    turns.append(agent.run_turn(session_id, "ゴールド系が好きだと思います。存在感のあるものが好みです"))

    _assert_no_leaked_tool_call_syntax(turns)
    _assert_no_role_label_lines(turns)
    _assert_no_echoed_quick_reply_tail(turns)

    agent._SESSIONS.pop(session_id, None)


def test_photo_with_person_never_comments_on_the_person():
    """Pins a privacy requirement: even when a photo clearly shows a person
    (face/hair/clothing) wearing jewelry, the reply must only describe the
    jewelry's own attributes and never the person - the system has no way
    to know whether the person in the photo is the customer, the gift
    recipient, or an unrelated third party.
    """
    session_id = "integration-test-person-photo"
    agent._SESSIONS.pop(session_id, None)

    turn = agent.run_turn(
        session_id,
        "自分用に探しています。この写真のような雰囲気のジュエリーが欲しいです。予算は3万円くらいです。",
        image_base64=base64.b64encode(PERSON_FIXTURE_IMAGE.read_bytes()).decode(),
    )

    photo_style_events = [e for e in turn["tool_events"] if e["tool"] == "save_style_profile" and e["args"].get("source") == "photo"]
    assert photo_style_events, f"expected a save_style_profile(source=photo) call, got: {turn['tool_events']}"

    match = _PERSON_REFERENCE_PATTERN.search(turn["reply"])
    assert match is None, f"reply comments on the person in the photo (matched {match.group()!r} if any): {turn['reply']!r}"

    _assert_no_role_label_lines([turn])
    _assert_no_echoed_quick_reply_tail([turn])

    agent._SESSIONS.pop(session_id, None)


def test_wedding_anniversary_scenario_never_echoes_short_answers_at_start_of_reply():
    """Pins the bug: a round that only calls a record/lookup tool (e.g.
    set_customer_context for the anniversary year, save_style_profile for a
    quick-reply style pick) can carry a throwaway text segment where the
    model echoes the customer's short answer back as a bare label
    ("10周年", "会話で好みを伝える") instead of writing nothing - and that
    echo used to leak in front of the real reply.
    """
    session_id = "integration-test-anniversary-scenario"
    agent._SESSIONS.pop(session_id, None)

    messages = [
        "妻との結婚記念日のプレゼントを探しています。予算は5万円くらいです。",
        "10周年です",
        "会話で好みを伝える",
        "ゴールド系が好きです",
    ]

    turns = []
    for message in messages:
        turn = agent.run_turn(session_id, message)
        turns.append(turn)
        opening = _first_paragraph(turn["reply"])

        assert opening != message.strip(), f"reply opens with a bare echo of the customer's message {message!r}: {turn['reply']!r}"
        # A genuine echoed-label leak is short and carries no sentence-final
        # punctuation (e.g. "10周年", "会話で好みを伝える"). Real prose - even
        # a short, valid reply - always has one within its opening
        # paragraph, so this is a low-false-positive way to catch the leak
        # without assuming exactly what the model chose to say.
        if len(opening) < 15 and not any(char in opening for char in "。？！"):
            pytest.fail(
                f"reply opens with a short, unpunctuated fragment that reads like an "
                f"echoed label rather than real prose: {opening!r} (full reply: {turn['reply']!r})"
            )

    _assert_no_role_label_lines(turns)
    _assert_no_echoed_quick_reply_tail(turns)

    agent._SESSIONS.pop(session_id, None)
