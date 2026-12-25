import re
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator

from app.api.schemas.common import PaginatedResponse, RequestModel, ResponseModel

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _clean_optional_text(value: str | None, *, max_length: int | None = None) -> str | None:
    if value is None:
        return None
    normalized = value.strip()
    if not normalized:
        return None
    if max_length is not None and len(normalized) > max_length:
        raise ValueError("Texto excede o tamanho máximo permitido.")
    return normalized


def _clean_optional_email(value: str | None) -> str | None:
    normalized = _clean_optional_text(value, max_length=255)
    if normalized is None:
        return None
    if not _EMAIL_PATTERN.fullmatch(normalized):
        raise ValueError("E-mail inválido.")
    return normalized


class TutorCreateRequest(RequestModel):
    name: str = Field(min_length=1, max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    email: str | None = Field(default=None, max_length=255)
    notes: str | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Nome não pode ser vazio.")
        return normalized

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        return _clean_optional_text(value, max_length=30)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        return _clean_optional_email(value)

    @field_validator("notes")
    @classmethod
    def validate_notes(cls, value: str | None) -> str | None:
        return _clean_optional_text(value)


class TutorUpdateRequest(RequestModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    email: str | None = Field(default=None, max_length=255)
    notes: str | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("Nome não pode ser vazio.")
        normalized = value.strip()
        if not normalized:
            raise ValueError("Nome não pode ser vazio.")
        return normalized

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        return _clean_optional_text(value, max_length=30)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        return _clean_optional_email(value)

    @field_validator("notes")
    @classmethod
    def validate_notes(cls, value: str | None) -> str | None:
        return _clean_optional_text(value)


class TutorResponse(ResponseModel):
    id: UUID
    name: str
    phone: str | None
    email: str | None
    notes: str | None
    is_active: bool


class HistoryItem(ResponseModel):
    type: Literal["appointment", "sale"]
    id: UUID
    occurred_at: str
    description: str
    status: str
    amount: str | None


TutorListResponse = PaginatedResponse[TutorResponse]
HistoryListResponse = PaginatedResponse[HistoryItem]
