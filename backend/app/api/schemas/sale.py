from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import Field, StrictInt, field_validator, model_validator

from app.api.schemas.common import Money, RequestModel, ResponseModel
from app.models.enums import PaymentMethod, SaleItemType, SaleStatus


class ProductSaleItemRequest(RequestModel):
    item_type: Literal["product"]
    product_id: UUID
    quantity: StrictInt = Field(gt=0)


class ServiceSaleItemRequest(RequestModel):
    item_type: Literal["service"]
    appointment_id: UUID
    quantity: StrictInt = Field(default=1, ge=1, le=1)

    @field_validator("quantity")
    @classmethod
    def validate_quantity(cls, value: int) -> int:
        if value != 1:
            raise ValueError("Item de serviço deve ter quantidade igual a 1.")
        return value


SaleItemRequest = Annotated[
    ProductSaleItemRequest | ServiceSaleItemRequest,
    Field(discriminator="item_type"),
]


class SaleCreateRequest(RequestModel):
    tutor_id: UUID | None = None
    pet_id: UUID | None = None
    payment_method: PaymentMethod
    items: list[SaleItemRequest] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_unique_items(self) -> Self:
        product_ids: set[UUID] = set()
        appointment_ids: set[UUID] = set()
        for item in self.items:
            if isinstance(item, ProductSaleItemRequest):
                if item.product_id in product_ids:
                    raise ValueError("Produto informado mais de uma vez na mesma venda.")
                product_ids.add(item.product_id)
            else:
                if item.appointment_id in appointment_ids:
                    raise ValueError("Agendamento informado mais de uma vez na mesma venda.")
                appointment_ids.add(item.appointment_id)
        return self


class SaleItemResponse(ResponseModel):
    id: UUID
    item_type: SaleItemType
    product_id: UUID | None
    appointment_id: UUID | None
    description: str
    quantity: int
    unit_price: Money
    subtotal: Money


class SaleResponse(ResponseModel):
    id: UUID
    tutor_id: UUID | None
    pet_id: UUID | None
    payment_method: PaymentMethod
    total_amount: Money
    status: SaleStatus
    created_by_user_id: UUID
    created_at: str
    cancelled_at: str | None
    cancelled_by_user_id: UUID | None
    items: list[SaleItemResponse]
