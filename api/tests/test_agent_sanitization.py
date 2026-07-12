import pytest

from agent import (
    _dedupe_adjacent_segments,
    _dedupe_segment_boundary,
    _filter_reply_segments,
    _sanitize_reply,
    _strip_echoed_quick_reply_option,
    _truncate_at_role_label,
)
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


class TestFilterReplySegments:
    def test_drops_a_short_echoed_label_before_the_real_reply(self):
        # regression: a set_customer_context round can carry a throwaway
        # segment that just echoes the customer's answer as a label.
        segments = [
            "10周年",
            "結婚10周年、誠におめでとうございます。10周年は錫婚式にあたり、近年ではスイートテンダイヤモンドを贈る習慣もございます。",
        ]

        assert _filter_reply_segments(segments) == [segments[1]]

    def test_drops_an_echoed_quick_reply_option_label(self):
        segments = [
            "会話で好みを伝える",
            "承知いたしました。それでは、いくつか質問をさせてくださいね。",
        ]

        assert _filter_reply_segments(segments) == [segments[1]]

    def test_keeps_a_single_short_segment_unconditionally(self):
        # only one segment was ever produced this turn - it IS the reply,
        # not an echo leaking in front of something else.
        segments = ["承知いたしました"]

        assert _filter_reply_segments(segments) == segments

    def test_keeps_a_substantial_earlier_segment_together_with_the_final_one(self):
        segments = [
            "承知いたしました。少々お待ちくださいませ。",
            "お待たせいたしました。ご予算内でおすすめのお品を2点ご紹介いたします。",
        ]

        assert _filter_reply_segments(segments) == segments

    def test_keeps_an_earlier_segment_thats_long_even_without_sentence_punctuation(self):
        long_segment = "ゴールド系で華奢なデザインをお好みとのことで承知いたしました引き続きよろしくお願いいたします"
        assert len(long_segment) >= 30
        segments = [long_segment, "こちらが本文です。"]

        assert _filter_reply_segments(segments) == segments

    def test_drops_multiple_short_echoes_among_several_segments(self):
        segments = ["10周年", "ゴールド系", "本命の提案文です。"]

        assert _filter_reply_segments(segments) == ["本命の提案文です。"]

    def test_empty_and_no_segments_are_unaffected(self):
        assert _filter_reply_segments([]) == []


class TestTruncateAtRoleLabel:
    def test_truncates_at_a_bare_role_label_line(self):
        text = "こちらが本命のご提案です。\n\nuser\nシンプルな一粒ダイヤが良いですね。それにします。"

        cleaned = _truncate_at_role_label(text)

        assert cleaned == "こちらが本命のご提案です。\n\n"
        assert "シンプルな一粒ダイヤ" not in cleaned

    def test_truncates_at_a_bare_role_label_line_with_trailing_colon(self):
        text = "こちらが本命のご提案です。\n\nuser:\nシンプルな一粒ダイヤが良いですね。"

        cleaned = _truncate_at_role_label(text)

        assert cleaned == "こちらが本命のご提案です。\n\n"

    def test_truncates_at_label_colon_dialogue_on_the_same_line(self):
        text = "こちらが本命のご提案です。\n\nuser: シンプルな一粒ダイヤが良いですね。それにします。"

        cleaned = _truncate_at_role_label(text)

        assert cleaned == "こちらが本命のご提案です。\n\n"

    @pytest.mark.parametrize("label", ["user", "assistant", "model", "ユーザー", "お客様", "店員"])
    def test_truncates_for_every_declared_role_label(self, label):
        text = f"本文です。\n\n{label}: 続きの発言"

        cleaned = _truncate_at_role_label(text)

        assert cleaned == "本文です。\n\n"

    def test_is_case_insensitive_for_latin_labels(self):
        text = "本文です。\n\nUSER: シンプルな一粒ダイヤが良いですね。"

        cleaned = _truncate_at_role_label(text)

        assert cleaned == "本文です。\n\n"

    def test_does_not_touch_ordinary_prose_mentioning_customer_mid_sentence(self):
        # "お客様" with no colon and more text on the line is normal
        # customer-facing prose, not a role-label line - must survive.
        text = "お客様のご希望に合わせて、ぴったりのお品をご提案いたします。"

        assert _truncate_at_role_label(text) == text

    def test_does_not_touch_text_with_no_role_label_at_all(self):
        text = "本命のご提案はこちらのペンダントです。価格は28,000円です。"

        assert _truncate_at_role_label(text) == text

    def test_sanitize_reply_applies_role_label_truncation(self):
        text = "本命のご提案はこちらです。\n\nassistant\n次にお客様は「いいですね」と答える。"

        cleaned = _sanitize_reply(text)

        assert cleaned == "本命のご提案はこちらです。"
        assert "次にお客様は" not in cleaned


class TestDedupeSegmentBoundary:
    def test_removes_a_repeated_leading_sentence(self):
        prev = "こちらの商品はいかがでしょうか。良い一日をお過ごしいただけますと幸いです。"
        nxt = "良い一日をお過ごしいただけますと幸いです。10周年です、おめでとうございます。"

        result = _dedupe_segment_boundary(prev, nxt)

        assert result == "10周年です、おめでとうございます。"

    def test_leaves_next_segment_untouched_when_there_is_no_overlap(self):
        prev = "こちらの商品はいかがでしょうか。"
        nxt = "ありがとうございます、それでは検索いたします。"

        assert _dedupe_segment_boundary(prev, nxt) == nxt

    def test_leading_or_trailing_whitespace_does_not_prevent_dedup(self):
        prev = "少々お待ちくださいませ。"
        nxt = "\n少々お待ちくださいませ。\nこちらが結果です。"

        result = _dedupe_segment_boundary(prev, nxt)

        assert result == "こちらが結果です。"

    def test_dedupe_adjacent_segments_only_touches_consecutive_pairs(self):
        segments = [
            "1つ目の文です。",
            "1つ目の文です。2つ目の文です。",
            "3つ目の文です。",
        ]

        result = _dedupe_adjacent_segments(segments)

        assert result == ["1つ目の文です。", "2つ目の文です。", "3つ目の文です。"]

    def test_single_segment_is_unaffected(self):
        assert _dedupe_adjacent_segments(["ひとつだけ。"]) == ["ひとつだけ。"]

    def test_empty_list_is_unaffected(self):
        assert _dedupe_adjacent_segments([]) == []


class TestStripEchoedQuickReplyOption:
    def test_strips_last_line_matching_an_option_exactly(self):
        text = "どちらがお好みですか？\n\nゴールド系"

        result = _strip_echoed_quick_reply_option(text, ["ゴールド系", "シルバー系"])

        assert result == "どちらがお好みですか？"

    def test_normalizes_polite_suffix_and_punctuation_before_comparing(self):
        text = "何周年でいらっしゃいますか？\n\n10周年です。"

        result = _strip_echoed_quick_reply_option(text, ["1周年", "5周年", "10周年", "その他"])

        assert result == "何周年でいらっしゃいますか？"

    def test_leaves_text_unchanged_when_last_line_does_not_match_any_option(self):
        text = "ご提案は以上です。ぜひご検討くださいませ。"

        assert _strip_echoed_quick_reply_option(text, ["ゴールド系", "シルバー系"]) == text

    def test_leaves_text_unchanged_when_no_options_were_offered(self):
        text = "本文の末尾です。"

        assert _strip_echoed_quick_reply_option(text, []) == text

    def test_does_not_strip_a_substantial_line_that_merely_contains_option_text(self):
        # only an exact (normalized) match of the *whole* last line is an
        # echo; a real sentence that happens to mention the option text is
        # legitimate content and must survive.
        text = "ゴールド系のジュエリーはこちらの3点がおすすめです。"

        assert _strip_echoed_quick_reply_option(text, ["ゴールド系", "シルバー系"]) == text


def test_bold_adjacent_to_cjk_punctuation_survives_sanitization():
    # regression: "**「ギフトラッピング」**" (a **bold** span immediately
    # flanked by full-width CJK brackets 「」) failed to render as bold in
    # the browser - a known CommonMark emphasis-flanking-rule/CJK-punctuation
    # interaction, fixed on the frontend via the remark-cjk-friendly plugin.
    # This pins that _sanitize_reply itself never touches the raw
    # "**"/punctuation sequence en route, since the frontend fix has nothing
    # to work with if the API mangled it first.
    text = "ご希望でしたら、お掛けする**「ギフトラッピング」**（税込¥800）も承っております。ぜひご検討くださいませ。"

    assert _sanitize_reply(text) == text
