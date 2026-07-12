from tools import call_tool


def test_valid_args_call_the_underlying_tool():
    result = call_tool("lookup_gift_symbolism", {"gift_reason": "birthday", "birth_month": 7})

    assert result["birthstone"]["name_jp"] == "ルビー"


def test_unknown_tool_name_returns_an_error_dict():
    result = call_tool("not_a_real_tool", {})

    assert result == {"error": "unknown tool: not_a_real_tool"}


def test_invalid_arguments_return_an_error_dict_instead_of_raising():
    # regression: the model sent 5 options to offer_quick_replies, whose
    # schema caps it at 4 (both in the JSON schema shown to the model and
    # in the pydantic model) - a pydantic.ValidationError used to propagate
    # unhandled out of call_tool and crash the whole turn.
    result = call_tool(
        "offer_quick_replies",
        {"options": ["1周年", "3周年", "5周年", "10周年", "その他"]},
    )

    assert "error" in result
    assert "offer_quick_replies" in result["error"]


def test_missing_required_argument_returns_an_error_dict_instead_of_raising():
    result = call_tool("set_customer_context", {"occasion": "gift_partner"})

    assert "error" in result
