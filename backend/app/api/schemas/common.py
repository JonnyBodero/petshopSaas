import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Annotated

from fastapi import Query
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, PlainSerializer

TWO_PLACES = Decimal("0.01")
MAX_MONEY = Decimal("9999999999.99")

_MONEY_PATTERN = re.compile(r"^-?\d+\.\d{2}$")
_PT_BR_MONEY_PATTERN = re.compile(r"^-?(?:\d+|\d{1,3}(?:\.\d{3})+),\d{1,2}$")
_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def parse_money(value: object) -> Decimal:
    if isinstance(value, bool):
        raise ValueError("Valor monetário inválido.")
    if isinstance(value, float):
        raise ValueError("Valor monetário deve ser informado como string decimal.")
    if isinstance(value, Decimal):
        amount = value
    elif isinstance(value, str):
        if value != value.strip():
            raise ValueError(
                "Valor monetário inválido. Informe uma string decimal com duas casas."
            )
        raw = value
        if "," in raw:
            if not _PT_BR_MONEY_PATTERN.fullmatch(raw):
                raise ValueError(
                    "Valor monetário inválido. Informe um valor decimal (ex.: 189,90)."
                )
            try:
                amount = Decimal(raw.replace(".", "").replace(",", "."))
            except InvalidOperation as exc:
                raise ValueError("Valor monetário inválido.") from exc
        else:
            if not _MONEY_PATTERN.fullmatch(raw):
                raise ValueError(
                    "Valor monetário inválido. Informe uma string decimal com duas casas."
                )
            try:
                amount = Decimal(raw)
            except InvalidOperation as exc:
                raise ValueError("Valor monetário inválido.") from exc
    else:
        raise ValueError("Valor monetário deve ser informado como string decimal.")

    if not amount.is_finite():
        raise ValueError("Valor monetário inválido.")
    if abs(amount) > MAX_MONEY:
        raise ValueError("Valor monetário fora do limite permitido.")
    return amount.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def format_money(value: Decimal) -> str:
    if not isinstance(value, Decimal):
        raise TypeError("Valor monetário deve ser Decimal.")
    if not value.is_finite():
        raise ValueError("Valor monetário inválido.")
    quantized = value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    if quantized == 0:
        quantized = Decimal("0.00")
    return f"{quantized:.2f}"


def normalize_email(value: str) -> str:
    email = value.strip().lower()
    if len(email) > 255 or not _EMAIL_PATTERN.fullmatch(email):
        raise ValueError("E-mail inválido.")
    return email


Money = Annotated[
    Decimal,
    BeforeValidator(parse_money),
    PlainSerializer(format_money, return_type=str, when_used="always"),
]
NonNegativeMoney = Annotated[Money, Field(ge=Decimal("0"))]
PositiveMoney = Annotated[Money, Field(gt=Decimal("0"))]


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ResponseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


@dataclass(frozen=True)
class PaginationParams:
    limit: int
    offset: int


def pagination_params(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> PaginationParams:
    return PaginationParams(limit=limit, offset=offset)


class PaginatedResponse[ItemT](BaseModel):
    items: list[ItemT]
    total: int
    limit: int
    offset: int
