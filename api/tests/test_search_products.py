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
