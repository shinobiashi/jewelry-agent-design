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
