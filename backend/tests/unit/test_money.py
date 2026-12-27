from decimal import Decimal

import pytest
from pydantic import BaseModel, ValidationError

from app.api.schemas.common import (
    Money,
    NonNegativeMoney,
    PositiveMoney,
    format_money,
    parse_money,
)


class MoneyModel(BaseModel):
    amount: Money


class NonNegativeModel(BaseModel):
    amount: NonNegativeMoney


class PositiveModel(BaseModel):
    amount: PositiveMoney


def test_money_accepts_decimal_string_and_serializes_two_places() -> None:
    model = MoneyModel(amount="129.90")
    assert model.amount == Decimal("129.90")
    assert model.model_dump()["amount"] == "129.90"
    assert model.model_dump(mode="json")["amount"] == "129.90"
    assert '"129.90"' in model.model_dump_json()


def test_money_serializes_integer_and_internal_decimal_values_with_two_places() -> None:
    model = MoneyModel(amount=Decimal("10"))
    assert model.amount == Decimal("10.00")
    assert model.model_dump()["amount"] == "10.00"

    model = MoneyModel(amount=Decimal("2.345"))
    assert model.amount == Decimal("2.35")
    assert model.model_dump()["amount"] == "2.35"


def test_parse_money_rounds_half_up_only_for_decimal_values() -> None:
    assert parse_money("0.00") == Decimal("0.00")
    assert parse_money(Decimal("0.005")) == Decimal("0.01")
    assert parse_money(Decimal("2.345")) == Decimal("2.35")
    assert parse_money(Decimal("-0.004")) == Decimal("0.00")


@pytest.mark.parametrize(
    "invalid_value",
    [
        12.5,
        0.1,
        10,
        True,
        None,
        "",
        "12",
        "12.5",
        "12.345",
        "1e2",
        "NaN",
        "Infinity",
        "-",
        " 12.34 ",
    ],
)
def test_money_rejects_float_integer_and_invalid_string_formats(
    invalid_value: object,
) -> None:
    with pytest.raises(ValidationError):
        MoneyModel(amount=invalid_value)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("12,50", Decimal("12.50")),
        ("189,90", Decimal("189.90")),
        ("1.234,56", Decimal("1234.56")),
        ("0,00", Decimal("0.00")),
    ],
)
def test_money_accepts_pt_br_comma_without_float_precision_loss(
    value: str, expected: Decimal
) -> None:
    parsed = MoneyModel(amount=value).amount
    assert isinstance(parsed, Decimal)
    assert parsed == expected
    assert MoneyModel(amount=value).model_dump()["amount"] == f"{expected:.2f}"


def test_money_rejects_values_above_numeric_12_2_limit() -> None:
    assert MoneyModel(amount="9999999999.99").amount == Decimal("9999999999.99")
    with pytest.raises(ValidationError):
        MoneyModel(amount="10000000000.00")


def test_non_negative_and_positive_money_constraints() -> None:
    assert NonNegativeModel(amount="0.00").amount == Decimal("0.00")
    with pytest.raises(ValidationError):
        NonNegativeModel(amount="-0.01")

    assert PositiveModel(amount="0.01").amount == Decimal("0.01")
    with pytest.raises(ValidationError):
        PositiveModel(amount="0.00")
    with pytest.raises(ValidationError):
        PositiveModel(amount="-1.00")


def test_format_money_handles_zero_negative_zero_and_rounding() -> None:
    assert format_money(Decimal("0")) == "0.00"
    assert format_money(Decimal("-0.00")) == "0.00"
    assert format_money(Decimal("12.3")) == "12.30"
    assert format_money(Decimal("12.345")) == "12.35"
