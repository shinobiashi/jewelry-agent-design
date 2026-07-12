import gift_store


def test_save_and_get_round_trip(tmp_path):
    gift_store.configure(tmp_path / "gift_sessions.json")

    gift_store.save_gift_page({"gift_id": "abc123", "product_id": 1, "reactions": []})

    assert gift_store.get_gift_page("abc123")["product_id"] == 1


def test_get_unknown_gift_id_returns_none(tmp_path):
    gift_store.configure(tmp_path / "gift_sessions.json")

    assert gift_store.get_gift_page("does-not-exist") is None


def test_add_reaction_appends_and_persists(tmp_path):
    store_path = tmp_path / "gift_sessions.json"
    gift_store.configure(store_path)
    gift_store.save_gift_page({"gift_id": "abc123", "product_id": 1, "reactions": []})

    record = gift_store.add_reaction("abc123", {"reaction_type": "love_it", "message": "嬉しいです"})

    assert record["reactions"] == [{"reaction_type": "love_it", "message": "嬉しいです"}]

    # reload from disk to confirm the write actually persisted, not just the cache
    gift_store.configure(store_path)
    assert gift_store.get_gift_page("abc123")["reactions"][0]["reaction_type"] == "love_it"


def test_add_reaction_to_unknown_gift_id_returns_none(tmp_path):
    gift_store.configure(tmp_path / "gift_sessions.json")

    assert gift_store.add_reaction("does-not-exist", {"reaction_type": "happy"}) is None
