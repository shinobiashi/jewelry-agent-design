from fastapi.testclient import TestClient

import gift_store
from main import app

client = TestClient(app)


def test_get_gift_page_returns_stored_record(tmp_path):
    gift_store.configure(tmp_path / "gift_sessions.json")
    gift_store.save_gift_page(
        {
            "gift_id": "abc123",
            "product_id": 2,
            "product_name": "誕生石ペンダント ルビー(7月)",
            "reason_text": "7月の誕生石ルビーです。",
            "reason_type": "birthstone",
            "buyer_message": "おめでとう",
            "reactions": [],
        }
    )

    response = client.get("/gift-page/abc123")

    assert response.status_code == 200
    assert response.json()["product_name"] == "誕生石ペンダント ルビー(7月)"


def test_get_gift_page_404_for_unknown_id(tmp_path):
    gift_store.configure(tmp_path / "gift_sessions.json")

    response = client.get("/gift-page/does-not-exist")

    assert response.status_code == 404


def test_post_gift_reaction_records_and_returns_ok(tmp_path):
    gift_store.configure(tmp_path / "gift_sessions.json")
    gift_store.save_gift_page({"gift_id": "abc123", "product_id": 2, "reason_type": "birthstone", "reactions": []})

    response = client.post(
        "/gift-reaction",
        json={"gift_id": "abc123", "reaction_type": "love_it", "message": "とても嬉しいです"},
    )

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert gift_store.get_gift_page("abc123")["reactions"][0]["reaction_type"] == "love_it"


def test_post_gift_reaction_404_for_unknown_id(tmp_path):
    gift_store.configure(tmp_path / "gift_sessions.json")

    response = client.post("/gift-reaction", json={"gift_id": "does-not-exist", "reaction_type": "happy"})

    assert response.status_code == 404
