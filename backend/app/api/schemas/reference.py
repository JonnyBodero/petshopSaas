from uuid import UUID

from pydantic import Field, field_validator

from app.api.schemas.common import PaginatedResponse, RequestModel, ResponseModel


def _clean_name(value: str) -> str:
    normalized = value.strip()
    if not normalized:
        raise ValueError("Nome não pode ser vazio.")
    return normalized


class ReferenceCreateRequest(RequestModel):
    name: str = Field(min_length=1, max_length=80)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _clean_name(value)


class ReferenceUpdateRequest(RequestModel):
    name: str = Field(min_length=1, max_length=80)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _clean_name(value)


class ProductNameCreateRequest(RequestModel):
    name: str = Field(min_length=1, max_length=150)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _clean_name(value)


class ProductNameUpdateRequest(RequestModel):
    name: str = Field(min_length=1, max_length=150)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _clean_name(value)


class ExpenseCategoryCreateRequest(RequestModel):
    name: str = Field(min_length=1, max_length=80)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _clean_name(value)


class ExpenseCategoryUpdateRequest(RequestModel):
    name: str = Field(min_length=1, max_length=80)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _clean_name(value)


class ExpenseDescriptionCreateRequest(RequestModel):
    name: str = Field(min_length=1, max_length=255)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _clean_name(value)


class ExpenseDescriptionUpdateRequest(RequestModel):
    name: str = Field(min_length=1, max_length=255)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _clean_name(value)


class ProductReferenceResponse(ResponseModel):
    id: UUID
    name: str
    is_active: bool


ProductCategoryListResponse = PaginatedResponse[ProductReferenceResponse]
ProductUnitListResponse = PaginatedResponse[ProductReferenceResponse]
ProductNameListResponse = PaginatedResponse[ProductReferenceResponse]
ExpenseDescriptionListResponse = PaginatedResponse[ProductReferenceResponse]
ExpenseCategoryListResponse = PaginatedResponse[ProductReferenceResponse]


class SpeciesResponse(ResponseModel):
    id: UUID
    name: str
    is_active: bool


class SpeciesCreateRequest(RequestModel):
    name: str = Field(min_length=1, max_length=60)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _clean_name(value)


class SpeciesUpdateRequest(RequestModel):
    name: str = Field(min_length=1, max_length=60)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _clean_name(value)


SpeciesListResponse = PaginatedResponse[SpeciesResponse]


class BreedCreateRequest(RequestModel):
    species_id: UUID
    name: str = Field(min_length=1, max_length=80)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _clean_name(value)


class BreedUpdateRequest(RequestModel):
    name: str = Field(min_length=1, max_length=80)
    species_id: UUID | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _clean_name(value)


class BreedResponse(ResponseModel):
    id: UUID
    species_id: UUID
    name: str
    is_active: bool


BreedListResponse = PaginatedResponse[BreedResponse]
