from tools.search_products import SearchProductsInput, search_products


def test_budget_boundary_exact_price_is_included():
    # product id 1 (snake pendant) costs exactly 29800
    result = search_products(SearchProductsInput(query="ペンダント", budget_max_jpy=29800, limit=10))

    assert any(p["id"] == 1 for p in result["products"])


def test_budget_boundary_one_yen_under_excludes_product():
    result = search_products(SearchProductsInput(query="ペンダント", budget_max_jpy=29799, limit=10))

    assert all(p["id"] != 1 for p in result["products"])


def test_category_filter_returns_only_that_category():
    result = search_products(SearchProductsInput(query="", category="ring", limit=10))

    assert result["count"] > 0
    assert all(p["category"] == "ring" for p in result["products"])


def test_gift_wrapping_excluded_from_normal_search():
    result = search_products(SearchProductsInput(query="", limit=10))

    assert all(p["category"] != "gift_wrapping" for p in result["products"])


def test_limit_is_respected():
    result = search_products(SearchProductsInput(query="", limit=2))

    assert result["count"] == 2
    assert len(result["products"]) == 2


def test_metal_color_filter():
    result = search_products(SearchProductsInput(query="", metal_color="platinum_silver", limit=10))

    assert result["count"] > 0
    assert all(p["metal_color"] == "platinum_silver" for p in result["products"])


def test_metal_color_accepts_natural_language_synonyms():
    # regression: the model naturally says "ゴールド"/"gold" rather than the
    # internal enum token "yellow_gold" (save_style_profile's metal_color),
    # which used to silently return 0 results and made the agent claim the
    # item was out of stock.
    for value in ["ゴールド", "gold", "イエローゴールド", "Yellow Gold", "金"]:
        result = search_products(SearchProductsInput(query="", metal_color=value, limit=10))

        assert result["count"] > 0, f"metal_color={value!r} unexpectedly returned 0 results"
        assert all(p["metal_color"] == "yellow_gold" for p in result["products"])
        assert "relaxed_filters" not in result


def test_zero_results_falls_back_by_relaxing_category():
    # the catalog has no "bracelet" products, so an exact-filter search would
    # return 0 results; the tool should relax the category and say so rather
    # than silently returning nothing (which reads as "out of stock").
    result = search_products(SearchProductsInput(query="", category="bracelet", limit=10))

    assert result["count"] > 0
    assert result["relaxed_filters"] == ["category"]
    assert "note" in result


def test_zero_results_falls_back_by_relaxing_budget_last():
    result = search_products(SearchProductsInput(query="", budget_max_jpy=3000, limit=10))

    assert result["count"] > 0
    assert result["relaxed_filters"] == ["budget_max_jpy"]
    assert "少しご予算を超えますが" in result["note"]


def test_zero_results_relaxes_metal_color_before_other_filters():
    result = search_products(SearchProductsInput(query="", category="ring", metal_color="存在しない色", limit=10))

    assert result["count"] > 0
    assert result["relaxed_filters"] == ["metal_color"]
    assert all(p["category"] == "ring" for p in result["products"])


def test_query_stone_name_matches_in_english_or_japanese():
    # the ruby pendant's catalog text is Japanese ("ルビー"); an English
    # query term must still surface it via the bilingual gem-name alias.
    result_en = search_products(SearchProductsInput(query="ruby pendant", limit=10))
    result_jp = search_products(SearchProductsInput(query="ルビー ペンダント", limit=10))

    assert result_en["products"][0]["id"] == 2
    assert result_jp["products"][0]["id"] == 2


def test_ruby_pendant_matches_the_canonical_demo_scenario():
    # the ruby birthstone pendant is curated to satisfy the demo scenario
    # (wife's July birthday, yellow-gold/delicate style, budget 30000) on a
    # single product, so gift-meaning and style preference never conflict.
    result = search_products(SearchProductsInput(query="ルビー", metal_color="yellow_gold", budget_max_jpy=30000, limit=10))

    assert any(p["id"] == 2 for p in result["products"])
    assert "relaxed_filters" not in result
