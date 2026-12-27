import re
from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import Field, ValidationInfo, field_validator

from app.api.schemas.common import (
    PaginatedResponse,
    RequestModel,
    ResponseModel,
    format_money,
)
from app.models.enums import PetSize

_WEIGHT_PATTERN = re.compile(r"^\d+(?:[.,]\d{1,2})?$")
MAX_WEIGHT_KG = Decimal("9999.99")


def _parse_optional_weight(value: object) -> Decimal | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, str):
        raise ValueError("Peso deve ser informado como string decimal.")
    normalized = value.strip()
    if not _WEIGHT_PATTERN.fullmatch(normalized):
        raise ValueError("Peso inválido. Informe um valor não negativo com até duas casas.")
    amount = Decimal(normalized.replace(",", "."))
    if amount > MAX_WEIGHT_KG:
        raise ValueError("Peso fora do limite permitido.")
    return amount.quantize(Decimal("0.01"))


def _clean_optional_text(value: str | None, *, max_length: int | None = None) -> str | None:
    if value is None:
        return None
    normalized = value.strip()
    if not normalized:
        return None
    if max_length is not None and len(normalized) > max_length:
        raise ValueError("Texto excede o tamanho máximo permitido.")
    return normalized


class PetCreateRequest(RequestModel):
    name: str = Field(min_length=1, max_length=120)
    species_id: UUID | None = None
    species: str | None = Field(default=None, validate_default=True, max_length=60)
    breed: str | None = Field(default=None, max_length=80)
    breed_id: UUID | None = None
    size: PetSize
    birth_date: date | None = None
    weight_kg: Decimal | None = None
    health_notes: str | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Nome não pode ser vazio.")
        return normalized

    @field_validator("species", mode="before")
    @classmethod
    def validate_species(cls, value: object, info: ValidationInfo) -> str | None:
        if value is None:
            if info.data.get("species_id") is None:
                raise ValueError("Espécie não pode ser vazia.")
            return None
        if not isinstance(value, str):
            raise ValueError("Espécie inválida.")
        normalized = value.strip()
        if not normalized:
            raise ValueError("Espécie não pode ser vazia.")
        return normalized

    @field_validator("breed")
    @classmethod
    def validate_breed(cls, value: str | None) -> str | None:
        return _clean_optional_text(value, max_length=80)

    @field_validator("weight_kg", mode="before")
    @classmethod
    def validate_weight_kg(cls, value: object) -> Decimal | None:
        return _parse_optional_weight(value)

    @field_validator("health_notes")
    @classmethod
    def validate_health_notes(cls, value: str | None) -> str | None:
        return _clean_optional_text(value)


class PetUpdateRequest(RequestModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    species: str | None = Field(default=None, min_length=1, max_length=60)
    species_id: UUID | None = None
    breed: str | None = Field(default=None, max_length=80)
    breed_id: UUID | None = None
    size: PetSize | None = None
    birth_date: date | None = None
    weight_kg: Decimal | None = None
    health_notes: str | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("Nome não pode ser vazio.")
        normalized = value.strip()
        if not normalized:
            raise ValueError("Nome não pode ser vazio.")
        return normalized

    @field_validator("species")
    @classmethod
    def validate_species(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("Espécie não pode ser vazia.")
        normalized = value.strip()
        if not normalized:
            raise ValueError("Espécie não pode ser vazia.")
        return normalized

    @field_validator("species_id")
    @classmethod
    def validate_species_id(cls, value: UUID | None) -> UUID:
        if value is None:
            raise ValueError("Espécie é obrigatória.")
        return value

    @field_validator("breed")
    @classmethod
    def validate_breed(cls, value: str | None) -> str | None:
        return _clean_optional_text(value, max_length=80)

    @field_validator("size")
    @classmethod
    def validate_size(cls, value: PetSize | None) -> PetSize:
        if value is None:
            raise ValueError("Porte é obrigatório.")
        return value

    @field_validator("weight_kg", mode="before")
    @classmethod
    def validate_weight_kg(cls, value: object) -> Decimal | None:
        return _parse_optional_weight(value)

    @field_validator("health_notes")
    @classmethod
    def validate_health_notes(cls, value: str | None) -> str | None:
        return _clean_optional_text(value)


class PetResponse(ResponseModel):
    id: UUID
    tutor_id: UUID
    name: str
    species: str
    species_id: UUID
    breed: str | None
    breed_id: UUID | None
    size: PetSize
    birth_date: date | None
    weight_kg: str | None = None
    health_notes: str | None
    is_active: bool

    @field_validator("weight_kg", mode="before")
    @classmethod
    def format_weight_kg(cls, value: object) -> str | None:
        if value is None:
            return None
        amount = value if isinstance(value, Decimal) else Decimal(str(value))
        return format_money(amount)


PetListResponse = PaginatedResponse[PetResponse]
