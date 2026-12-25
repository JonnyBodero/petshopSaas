from uuid import UUID

from pydantic import Field, field_validator

from app.api.schemas.common import RequestModel, ResponseModel, normalize_email
from app.api.schemas.user import UserResponse
from app.core.time import validate_timezone


class TenantRegisterRequest(RequestModel):
    tenant_name: str = Field(min_length=1, max_length=150)
    timezone: str = Field(default="America/Sao_Paulo", max_length=64)
    admin_name: str = Field(min_length=1, max_length=150)
    admin_email: str = Field(min_length=3, max_length=255)
    admin_password: str = Field(min_length=8, max_length=128)

    @field_validator("tenant_name", "admin_name")
    @classmethod
    def validate_non_empty_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Nome não pode ser vazio.")
        return normalized

    @field_validator("timezone")
    @classmethod
    def validate_timezone_name(cls, value: str) -> str:
        normalized = value.strip()
        validate_timezone(normalized)
        return normalized

    @field_validator("admin_email")
    @classmethod
    def validate_admin_email(cls, value: str) -> str:
        return normalize_email(value)


class TenantUpdateRequest(RequestModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    timezone: str | None = Field(default=None, max_length=64)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("Nome não pode ser vazio.")
        return normalized

    @field_validator("timezone")
    @classmethod
    def validate_timezone_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        validate_timezone(normalized)
        return normalized


class TenantResponse(ResponseModel):
    id: UUID
    name: str
    timezone: str


class TenantRegisterResponse(ResponseModel):
    tenant: TenantResponse
    admin: UserResponse
