import pytest
from pydantic import ValidationError

from tools.set_customer_context import SetCustomerContextInput, set_customer_context


def test_minimal_required_fields():
    result = set_customer_context(SetCustomerContextInput(occasion="gift_partner", budget_max_jpy=30000))

    assert result == {"occasion": "gift_partner", "budget_max_jpy": 30000}


def test_full_fields_round_trip():
    payload = SetCustomerContextInput(
        occasion="gift_partner",
        recipient_relation="妻",
        gift_reason="birthday",
        recipient_birth_month=7,
        budget_max_jpy=30000,
        budget_min_jpy=20000,
        notes="金属アレルギーあり",
    )

    result = set_customer_context(payload)

    assert result["recipient_relation"] == "妻"
    assert result["recipient_birth_month"] == 7
    assert result["notes"] == "金属アレルギーあり"


def test_missing_budget_max_raises():
    with pytest.raises(ValidationError):
        SetCustomerContextInput(occasion="self_reward")


def test_birth_month_out_of_range_raises():
    with pytest.raises(ValidationError):
        SetCustomerContextInput(occasion="gift_partner", budget_max_jpy=10000, recipient_birth_month=13)
