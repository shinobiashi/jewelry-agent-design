import pytest

from agent import _sanitize_reply
from tools import TOOL_NAMES


def test_no_leak_leaves_text_unchanged():
    text = "奥様のお誕生日、誠におめでとうございます。ぜひお手伝いさせてください。"

    assert _sanitize_reply(text) == text


@pytest.mark.parametrize("tool_name", TOOL_NAMES)
def test_strips_leaked_call_for_every_tool_name(tool_name):
    text = f"ご質問ありがとうございます。\n\n{tool_name}(options=['a', 'b'])"

    cleaned = _sanitize_reply(text)

    assert tool_name not in cleaned
    assert cleaned == "ご質問ありがとうございます。"


def test_strips_leaked_call_with_no_arguments():
    text = "少々お待ちください。show_3d_model() ご確認ください。"

    cleaned = _sanitize_reply(text)

    assert "show_3d_model" not in cleaned


def test_strips_leaked_call_followed_by_trailing_period():
    text = "こちらでご案内します。offer_quick_replies(options=['ゴールド系', 'シルバー系'])."

    cleaned = _sanitize_reply(text)

    assert "offer_quick_replies" not in cleaned


def test_strips_multiple_leaked_calls():
    text = "text1 set_customer_context(budget_max_jpy=30000) text2 search_products(query='ring') text3"

    cleaned = _sanitize_reply(text)

    assert "set_customer_context" not in cleaned
    assert "search_products" not in cleaned
    assert "text1" in cleaned
    assert "text2" in cleaned
    assert "text3" in cleaned


def test_does_not_touch_prose_mentioning_a_tool_name_without_parens():
    # a tool name appearing in plain prose (no call syntax) should survive;
    # only the "(...)" call-shaped pattern is stripped.
    text = "この商品は present_products の対象です"

    assert _sanitize_reply(text) == text


def test_strips_parenthetical_process_narration():
    text = "ただいまご希望に合うお品を探しております。\n\n（現在、商品をお調べしています）\n\nもう少々お待ちくださいませ。"

    cleaned = _sanitize_reply(text)

    assert "お調べしています" not in cleaned
    assert "ただいまご希望に合うお品を探しております。" in cleaned
    assert "もう少々お待ちくださいませ。" in cleaned


def test_strips_narration_about_waiting_for_a_reply():
    text = "ゴールド系とシルバー系、どちらがお好みですか？\n\n（と回答を待つ形になります）"

    cleaned = _sanitize_reply(text)

    assert "回答を待つ形になります" not in cleaned
    assert "ゴールド系とシルバー系、どちらがお好みですか？" in cleaned


def test_strips_standalone_asterisk_tool_narration_line():
    text = "ご確認のほどよろしくお願いいたします。\n\n※ツールを呼びます。"

    cleaned = _sanitize_reply(text)

    assert "ツールを呼びます" not in cleaned
    assert "ご確認のほどよろしくお願いいたします。" in cleaned


def test_reproduced_leak_from_live_model_is_cleaned_but_keeps_the_real_question():
    # captured verbatim from a live reproduction against the weaker model.
    text = (
        "ご自身へのご褒美ですね。素敵なお品物選びをお手伝いさせていただきます。\n\n"
        "お写真拝見いたしました。イエローゴールドの地金に、鮮やかな赤色の石があしらわれた、"
        "クラシックで上品なネックレスですね。\n\n"
        "このお好みに合わせて、いくつかお品物をお探しいたしますね。少々お待ちいただけますでしょうか。\n\n"
        "（と回答を待つ形になります）\n\n"
        "※ツールを呼びます。\n\n"
        "ご回答をお待ちしております。"
    )

    cleaned = _sanitize_reply(text)

    assert "回答を待つ形になります" not in cleaned
    assert "ツールを呼びます" not in cleaned
    # customer-facing content on either side of the leaked lines survives
    assert "少々お待ちいただけますでしょうか。" in cleaned
    assert "ご回答をお待ちしております。" in cleaned


def test_does_not_strip_legitimate_parenthetical_footnotes():
    # real customer-facing asides must survive - only self-narration about
    # the assistant's own process/tooling should be stripped.
    text = "誕生石ペンダント ルビー（7月） - ¥28,000（税込）\n\n※送料は全国一律無料です。"

    assert _sanitize_reply(text) == text
