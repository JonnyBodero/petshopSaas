from decimal import Decimal
from uuid import UUID

from pydantic import Field, StrictInt, ValidationInfo, field_validator

from app.api.schemas.common import (
    Money,
    NonNegativeMoney,
    PaginatedResponse,
    RequestModel,
    ResponseModel,
)


def _clean_required_text(value: str | None, message: str) -> str:
    if value is None:
        raise ValueError(message)
    normalized = value.strip()
    if not normalized:
        raise ValueError(message)
    return normalized


def _clean_optional_sku(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = value.strip()
    if not normalized:
        return None
    if len(normalized) > 64:
        raise ValueError("SKU deve ter no máximo 64 caracteres.")
    return normalized


class ProductCreateRequest(RequestModel):
    name_id: UUID | None = None
    name: str | None = Field(default=None, validate_default=True, max_length=150)
    sku: str | None = None
    category: str | None = Field(default=None, max_length=80)
    category_id: UUID | None = None
    price: NonNegativeMoney
    stock_quantity: StrictInt = Field(default=0, ge=0)
    minimum_stock: StrictInt = Field(default=0, ge=0)
    unit_id: UUID | None = None
    unit: str | None = Field(default=None, max_length=20)
    pack_quantity: StrictInt = Field(default=1, ge=1)

    @field_validator("name", mode="before")
    @classmethod
    def validate_name(cls, value: object, info: ValidationInfo) -> str | None:
        if value is None:
            if info.data.get("name_id") is None:
                raise ValueError("Nome não pode ser vazio.")
            return None
        if not isinstance(value, str):
            raise ValueError("Nome inválido.")
        return _clean_required_text(value, "Nome não pode ser vazio.")

    @field_validator("sku")
    @classmethod
    def validate_sku(cls, value: str | None) -> str | None:
        return _clean_optional_sku(value)

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _clean_required_text(value, "Categoria não pode ser vazia.")

    @field_validator("unit")
    @classmethod
    def validate_unit(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _clean_required_text(value, "Unidade não pode ser vazia.")


class ProductUpdateRequest(RequestModel):
    name_id: UUID | None = None
    name: str | None = Field(default=None, max_length=150)
    sku: str | None = None
    category: str | None = Field(default=None, max_length=80)
    category_id: UUID | None = None
    price: NonNegativeMoney | None = None
    minimum_stock: StrictInt | None = Field(default=None, ge=0)
    unit_id: UUID | None = None
    unit: str | None = Field(default=None, max_length=20)
    pack_quantity: StrictInt | None = Field(default=None, ge=1)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str:
        return _clean_required_text(value, "Nome não pode ser vazio.")

    @field_validator("name_id")
    @classmethod
    def validate_name_id(cls, value: UUID | None) -> UUID:
        if value is None:
            raise ValueError("Nome é obrigatório.")
        return value

    @field_validator("sku")
    @classmethod
    def validate_sku(cls, value: str | None) -> str | None:
        return _clean_optional_sku(value)

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str | None) -> str:
        return _clean_required_text(value, "Categoria não pode ser vazia.")

    @field_validator("category_id")
    @classmethod
    def validate_category_id(cls, value: UUID | None) -> UUID:
        if value is None:
            raise ValueError("Categoria é obrigatória.")
        return value

    @field_validator("unit")
    @classmethod
    def validate_unit(cls, value: str | None) -> str:
        return _clean_required_text(value, "Unidade não pode ser vazia.")

    @field_validator("unit_id")
    @classmethod
    def validate_unit_id(cls, value: UUID | None) -> UUID:
        if value is None:
            raise ValueError("Unidade é obrigatória.")
        return value

    @field_validator("price")
    @classmethod
    def validate_price(cls, value: Decimal | None) -> Decimal:
        if value is None:
            raise ValueError("Preço é obrigatório.")
        return value

    @field_validator("minimum_stock")
    @classmethod
    def validate_minimum_stock(cls, value: int | None) -> int:
        if value is None:
            raise ValueError("Estoque mínimo é obrigatório.")
        return value

    @field_validator("pack_quantity")
    @classmethod
    def validate_pack_quantity(cls, value: int | None) -> int:
        if value is None:
            raise ValueError("Quantidade por embalagem é obrigatória.")
        return value


class ProductResponse(ResponseModel):
    id: UUID
    name_id: UUID
    name: str
    sku: str | None
    category: str
    category_id: UUID
    price: Money
    stock_quantity: int
    minimum_stock: int
    is_active: bool
    low_stock: bool
    unit_id: UUID
    unit: str
    pack_quantity: int


ProductListResponse = PaginatedResponse[ProductResponse]
