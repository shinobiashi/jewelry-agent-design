import pytest
from pydantic import ValidationError

from tools.save_style_profile import SaveStyleProfileInput, save_style_profile


def test_photo_source_round_trip():
    payload = SaveStyleProfileInput(
        source="photo",
        metal_color="yellow_gold",
        style="delicate_minimal",
        confidence=0.8,
    )

    result = save_style_profile(payload)

    assert result["source"] == "photo"
    assert result["confidence"] == 0.8


def test_conversation_source_with_unknowns():
    payload = SaveStyleProfileInput(source="conversation", metal_color="unknown", style="unknown")

    result = save_style_profile(payload)

    assert result["metal_color"] == "unknown"
    assert "motif" not in result


def test_invalid_metal_color_raises():
    with pytest.raises(ValidationError):
        SaveStyleProfileInput(source="photo", metal_color="rose_gold", style="unknown")
