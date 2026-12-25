from decimal import Decimal
from uuid import UUID

from pydantic import Field, StrictInt, field_validator

from app.api.schemas.common import (
    Money,
    NonNegativeMoney,
    PaginatedResponse,
    RequestModel,
    ResponseModel,
)

MAX_DURATION_MINUTES = 2_147_483_647


class ServiceCreateRequest(RequestModel):
    name: str = Field(min_length=1, max_length=120)
    estimated_duration_minutes: StrictInt = Field(gt=0, le=MAX_DURATION_MINUTES)
    price_small: NonNegativeMoney
    price_medium: NonNegativeMoney
    price_large: NonNegativeMoney

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Nome não pode ser vazio.")
        return normalized


class ServiceUpdateRequest(RequestModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    estimated_duration_minutes: StrictInt | None = Field(
        default=None, gt=0, le=MAX_DURATION_MINUTES
    )
    price_small: NonNegativeMoney | None = None
    price_medium: NonNegativeMoney | None = None
    price_large: NonNegativeMoney | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("Nome não pode ser vazio.")
        normalized = value.strip()
        if not normalized:
            raise ValueError("Nome não pode ser vazio.")
        return normalized

    @field_validator("estimated_duration_minutes")
    @classmethod
    def validate_duration(cls, value: int | None) -> int:
        if value is None:
            raise ValueError("Duração estimada é obrigatória.")
        return value

    @field_validator("price_small", "price_medium", "price_large")
    @classmethod
    def validate_prices(cls, value: Decimal | None) -> Decimal:
        if value is None:
            raise ValueError("Preço é obrigatório.")
        return value


class ServiceResponse(ResponseModel):
    id: UUID
    name: str
    estimated_duration_minutes: int
    price_small: Money
    price_medium: Money
    price_large: Money
    is_active: bool


ServiceListResponse = PaginatedResponse[ServiceResponse]
