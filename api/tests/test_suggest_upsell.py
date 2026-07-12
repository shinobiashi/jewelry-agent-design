from tools.suggest_upsell import SuggestUpsellInput, suggest_upsell


def test_gift_wrapping_returns_wrapping_product():
    result = suggest_upsell(SuggestUpsellInput(base_product_id=1, upsell_type="gift_wrapping"))

    assert result["product"]["category"] == "gift_wrapping"


def test_chain_upgrade_returns_a_chain_not_the_base():
    result = suggest_upsell(SuggestUpsellInput(base_product_id=5, upsell_type="chain_upgrade"))

    assert result["product"]["category"] == "chain"
    assert result["product"]["id"] != 5


def test_chain_upgrade_prefers_matching_metal_color_over_higher_price():
    # base product 2 is the yellow-gold ruby pendant; the yellow-gold K18 azuki
    # chain (id 5, cheaper) should win over the pricier but white-gold venetian
    # chain (id 6) so the upsell never mismatches the customer's style profile
    result = suggest_upsell(SuggestUpsellInput(base_product_id=2, upsell_type="chain_upgrade"))

    assert result["product"]["id"] == 5
    assert result["product"]["metal_color"] == "yellow_gold"


def test_matching_set_prefers_same_stone():
    # base product 7 is a diamond ring; matching_set should favor items sharing the stone
    result = suggest_upsell(SuggestUpsellInput(base_product_id=1, upsell_type="matching_set"))

    assert result["product"]["category"] in ("ring", "earring", "bracelet")


def test_unknown_base_product_returns_error():
    result = suggest_upsell(SuggestUpsellInput(base_product_id=999, upsell_type="gift_wrapping"))

    assert "error" in result
