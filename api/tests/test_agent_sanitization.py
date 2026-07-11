import pytest

from agent import _strip_leaked_tool_call_syntax
from tools import TOOL_NAMES


def test_no_leak_leaves_text_unchanged():
    text = "奥様のお誕生日、誠におめでとうございます。ぜひお手伝いさせてください。"

    assert _strip_leaked_tool_call_syntax(text) == text


@pytest.mark.parametrize("tool_name", TOOL_NAMES)
def test_strips_leaked_call_for_every_tool_name(tool_name):
    text = f"ご質問ありがとうございます。\n\n{tool_name}(options=['a', 'b'])"

    cleaned = _strip_leaked_tool_call_syntax(text)

    assert tool_name not in cleaned
    assert cleaned == "ご質問ありがとうございます。"


def test_strips_leaked_call_with_no_arguments():
    text = "少々お待ちください。show_3d_model() ご確認ください。"

    cleaned = _strip_leaked_tool_call_syntax(text)

    assert "show_3d_model" not in cleaned


def test_strips_leaked_call_followed_by_trailing_period():
    text = "こちらでご案内します。offer_quick_replies(options=['ゴールド系', 'シルバー系'])."

    cleaned = _strip_leaked_tool_call_syntax(text)

    assert "offer_quick_replies" not in cleaned


def test_strips_multiple_leaked_calls():
    text = "text1 set_customer_context(budget_max_jpy=30000) text2 search_products(query='ring') text3"

    cleaned = _strip_leaked_tool_call_syntax(text)

    assert "set_customer_context" not in cleaned
    assert "search_products" not in cleaned
    assert "text1" in cleaned
    assert "text2" in cleaned
    assert "text3" in cleaned


def test_does_not_touch_prose_mentioning_a_tool_name_without_parens():
    # a tool name appearing in plain prose (no call syntax) should survive;
    # only the "(...)" call-shaped pattern is stripped.
    text = "この商品は present_products の対象です"

    assert _strip_leaked_tool_call_syntax(text) == text
