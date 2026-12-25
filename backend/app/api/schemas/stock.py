from typing import Literal, Self
from uuid import UUID

from pydantic import Field, StrictInt, field_validator, model_validator

from app.api.schemas.common import PaginatedResponse, RequestModel, ResponseModel
from app.models.enums import StockMovementType


class StockMovementCreateRequest(RequestModel):
    movement_type: Literal["entry", "adjustment"]
    quantity_delta: StrictInt
    reason: str = Field(max_length=255)

    @field_validator("reason")
    @classmethod
    def validate_reason(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Motivo não pode ser vazio.")
        if len(normalized) > 255:
            raise ValueError("Motivo deve ter no máximo 255 caracteres.")
        return normalized

    @model_validator(mode="after")
    def validate_quantity_delta(self) -> Self:
        if self.movement_type == "entry" and self.quantity_delta <= 0:
            raise ValueError("Movimentação de entrada exige quantidade maior que zero.")
        if self.movement_type == "adjustment" and self.quantity_delta == 0:
            raise ValueError("Ajuste de estoque exige quantidade diferente de zero.")
        return self


class StockMovementResponse(ResponseModel):
    id: UUID
    product_id: UUID
    movement_type: StockMovementType
    quantity_delta: int
    balance_after: int
    reason: str | None
    sale_id: UUID | None
    created_by_user_id: UUID
    created_at: str


StockMovementListResponse = PaginatedResponse[StockMovementResponse]
