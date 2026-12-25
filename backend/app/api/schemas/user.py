from uuid import UUID

from pydantic import Field, field_validator

from app.api.schemas.common import (
    PaginatedResponse,
    RequestModel,
    ResponseModel,
    normalize_email,
)
from app.models.enums import UserRole


class UserCreateRequest(RequestModel):
    name: str = Field(min_length=1, max_length=150)
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    role: UserRole

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Nome não pode ser vazio.")
        return normalized

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return normalize_email(value)


class UserUpdateRequest(RequestModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    role: UserRole | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("Nome não pode ser vazio.")
        return normalized


class UserResponse(ResponseModel):
    id: UUID
    name: str
    email: str
    role: UserRole
    is_active: bool
    must_change_password: bool


class PasswordResetResponse(ResponseModel):
    user_id: UUID
    temporary_password: str
    must_change_password: bool = True


UserListResponse = PaginatedResponse[UserResponse]
