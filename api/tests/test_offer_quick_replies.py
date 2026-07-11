import pytest
from pydantic import ValidationError

from tools.offer_quick_replies import OfferQuickRepliesInput, offer_quick_replies


def test_returns_options_as_quick_replies():
    result = offer_quick_replies(OfferQuickRepliesInput(options=["ゴールド系", "シルバー系", "分からない"]))

    assert result == {"quick_replies": ["ゴールド系", "シルバー系", "分からない"]}


def test_single_option_is_rejected():
    with pytest.raises(ValidationError):
        OfferQuickRepliesInput(options=["ゴールド系"])


def test_five_options_is_rejected():
    with pytest.raises(ValidationError):
        OfferQuickRepliesInput(options=["a", "b", "c", "d", "e"])
