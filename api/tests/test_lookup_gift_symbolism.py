import pytest

from tools.lookup_gift_symbolism import LookupGiftSymbolismInput, lookup_gift_symbolism

EXPECTED_BIRTHSTONES = {
    1: "ガーネット",
    2: "アメジスト",
    3: "アクアマリン",
    4: "ダイヤモンド",
    5: "エメラルド",
    6: "パール(真珠)",
    7: "ルビー",
    8: "ペリドット",
    9: "サファイア",
    10: "オパール",
    11: "トパーズ",
    12: "ターコイズ",
}


@pytest.mark.parametrize("month", range(1, 13))
def test_birthstone_covers_all_twelve_months(month):
    result = lookup_gift_symbolism(LookupGiftSymbolismInput(gift_reason="birthday", birth_month=month))

    assert result["birthstone"]["month"] == month
    assert result["birthstone"]["name_jp"] == EXPECTED_BIRTHSTONES[month]
    assert result["birthstone"]["meaning"]


def test_birth_celebration_returns_birthstone_and_motifs():
    result = lookup_gift_symbolism(LookupGiftSymbolismInput(gift_reason="birth_celebration", birth_month=7))

    assert result["birthstone"]["name_jp"] == "ルビー"
    assert len(result["motifs"]) > 0


def test_wedding_anniversary_exact_year_10_mentions_sweet_ten():
    result = lookup_gift_symbolism(LookupGiftSymbolismInput(gift_reason="wedding_anniversary", anniversary_years=10))

    assert result["anniversary"]["name_jp"] == "錫婚式(アルミ婚式)"
    assert "スイートテン" in result["anniversary"]["note"]


def test_wedding_anniversary_unlisted_year_returns_nearest_not_hallucinated():
    result = lookup_gift_symbolism(LookupGiftSymbolismInput(gift_reason="wedding_anniversary", anniversary_years=12))

    assert "anniversary" not in result
    assert result["nearest_anniversary"]["years"] == 10


def test_graduation_coming_of_age_returns_motifs():
    result = lookup_gift_symbolism(LookupGiftSymbolismInput(gift_reason="graduation_coming_of_age"))

    assert len(result["motifs"]) > 0


def test_reason_without_master_data_returns_note_to_avoid_hallucination():
    result = lookup_gift_symbolism(LookupGiftSymbolismInput(gift_reason="apology_gratitude"))

    assert "birthstone" not in result
    assert "anniversary" not in result
    assert "note" in result
