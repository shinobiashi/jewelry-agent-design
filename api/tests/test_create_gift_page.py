import gift_store
from tools.create_gift_page import CreateGiftPageInput, create_gift_page


def test_creates_gift_page_and_persists_record(tmp_path):
    gift_store.configure(tmp_path / "gift_sessions.json")

    result = create_gift_page(
        CreateGiftPageInput(
            product_id=2,
            reason_text="7月の誕生石ルビーを、お好みのイエローゴールドで仕立てた一品です。",
            reason_type="birthstone",
            buyer_message="お誕生日おめでとう。いつもありがとう。",
        )
    )

    assert result["gift_id"]
    assert result["gift_url"].endswith(f"/gift/{result['gift_id']}")
    assert result["qr_code_data_uri"].startswith("data:image/png;base64,")
    assert result["product_id"] == 2
    assert result["reason_type"] == "birthstone"

    stored = gift_store.get_gift_page(result["gift_id"])
    assert stored["product_name"] == "誕生石ペンダント ルビー(7月)"
    assert stored["buyer_message"] == "お誕生日おめでとう。いつもありがとう。"
    assert stored["reactions"] == []


def test_unknown_product_id_returns_error(tmp_path):
    gift_store.configure(tmp_path / "gift_sessions.json")

    result = create_gift_page(
        CreateGiftPageInput(
            product_id=9999,
            reason_text="x",
            reason_type="other",
            buyer_message="x",
        )
    )

    assert "error" in result
