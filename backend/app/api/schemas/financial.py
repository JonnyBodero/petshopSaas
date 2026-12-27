from dataclasses import dataclass
from datetime import date as DateType
from uuid import UUID

from pydantic import Field, field_validator

from app.api.schemas.common import (
    Money,
    PaginatedResponse,
    PositiveMoney,
    RequestModel,
    ResponseModel,
)
from app.models.enums import FinancialEntryType


def _clean_required_text(value: str, message: str) -> str:
    normalized = value.strip()
    if not normalized:
        raise ValueError(message)
    return normalized


class ExpenseCreateRequest(RequestModel):
    description_id: UUID | None = None
    category_id: UUID | None = None
    description: str | None = Field(default=None, max_length=255)
    category: str | None = Field(default=None, max_length=80)
    amount: PositiveMoney
    date: DateType

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = _clean_required_text(value, "Descrição não pode ser vazia.")
        if len(normalized) > 255:
            raise ValueError("Descrição deve ter no máximo 255 caracteres.")
        return normalized

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = _clean_required_text(value, "Categoria não pode ser vazia.")
        if len(normalized) > 80:
            raise ValueError("Categoria deve ter no máximo 80 caracteres.")
        return normalized


class FinancialEntryResponse(ResponseModel):
    id: UUID
    entry_type: FinancialEntryType
    description_id: UUID | None
    description: str
    category_id: UUID | None
    category: str | None
    amount: Money
    occurred_at: str
    source_sale_id: UUID | None
    created_by_user_id: UUID
    created_at: str


FinancialEntryListResponse = PaginatedResponse[FinancialEntryResponse]


class FinancialSummaryResponse(ResponseModel):
    start_date: DateType
    end_date: DateType
    total_revenue: Money
    total_expense: Money
    balance: Money


@dataclass(frozen=True)
class FinancialFilters:
    start_date: DateType
    end_date: DateType
    entry_type: FinancialEntryType | None = None
    limit: int = 50
    offset: int = 0
