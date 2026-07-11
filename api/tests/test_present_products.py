import pytest
from pydantic import ValidationError

from tools.present_products import PresentedProduct, PresentProductsInput, present_products


def test_presents_only_the_specified_products_with_reason_and_primary_flag():
    payload = PresentProductsInput(
        products=[
            PresentedProduct(product_id=2, reason="7月の誕生石ルビーで、お好みのイエローゴールド", is_primary=True),
            PresentedProduct(product_id=5, reason="重ね付け用のチェーン", is_primary=False),
        ]
    )

    result = present_products(payload)

    assert result["count"] == 2
    ids = [p["id"] for p in result["products"]]
    assert ids == [2, 5]

    primary = result["products"][0]
    assert primary["reason"] == "7月の誕生石ルビーで、お好みのイエローゴールド"
    assert primary["is_primary"] is True
    # the underlying catalog fields (name/prices/images...) must still be present
    assert primary["name"] == "誕生石ペンダント ルビー(7月)"
    assert "prices" in primary


def test_unknown_product_id_is_reported_and_excluded():
    payload = PresentProductsInput(products=[PresentedProduct(product_id=9999, reason="test", is_primary=True)])

    result = present_products(payload)

    assert result["count"] == 0
    assert "9999" in result["error"]


def test_rejects_more_than_three_products():
    with pytest.raises(ValidationError):
        PresentProductsInput(products=[PresentedProduct(product_id=i, reason="x", is_primary=False) for i in range(1, 5)])
