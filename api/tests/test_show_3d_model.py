from tools.show_3d_model import ShowThreeDModelInput, show_3d_model


def test_existing_product_returns_glb_url():
    result = show_3d_model(ShowThreeDModelInput(product_id=1, highlight="エメラルドの透過表現"))

    assert result["glb_url"] == "https://example.com/models/snake-pendant.glb"
    assert result["highlight"] == "エメラルドの透過表現"


def test_unknown_product_returns_error():
    result = show_3d_model(ShowThreeDModelInput(product_id=999))

    assert "error" in result
