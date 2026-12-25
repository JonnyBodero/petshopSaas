import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.errors import (
    AUTHENTICATION_REQUIRED,
    FORBIDDEN,
    INVALID_TOKEN,
    PASSWORD_CHANGE_REQUIRED,
    AppError,
    validation_error,
)
from app.core.security import TokenError, decode_access_token
from app.models.user import User
from app.repositories.user_repository import UserRepository

_bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class TenantContext:
    tenant_id: uuid.UUID
    user_id: uuid.UUID
    role: str


def reject_client_tenant_id(request: Request) -> None:
    query_keys = {key.lower() for key in request.query_params.keys()}
    header_keys = {key.lower() for key in request.headers.keys()}
    forbidden_headers = {"tenant_id", "tenant-id", "x-tenant-id", "x-tenant_id"}
    if "tenant_id" in query_keys or header_keys & forbidden_headers:
        raise validation_error(
            "Dados inválidos.",
            [
                {
                    "field": "tenant_id",
                    "message": "tenant_id não deve ser informado pelo cliente.",
                }
            ],
        )


def get_authenticated_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise AppError(401, AUTHENTICATION_REQUIRED, "Autenticação necessária.")

    try:
        payload = decode_access_token(credentials.credentials, settings.jwt_secret)
        user_id = uuid.UUID(str(payload["sub"]))
        tenant_id = uuid.UUID(str(payload["tenant_id"]))
        token_role = str(payload["role"])
    except (TokenError, ValueError, TypeError):
        raise AppError(401, INVALID_TOKEN, "Token inválido ou expirado.") from None

    user = UserRepository(db, tenant_id).get_by_id(user_id)
    if user is None or not user.is_active or user.tenant_id != tenant_id or user.role != token_role:
        raise AppError(401, INVALID_TOKEN, "Token inválido ou expirado.")
    return user


def get_current_user(
    user: Annotated[User, Depends(get_authenticated_user)],
) -> User:
    if user.must_change_password:
        raise AppError(
            403,
            PASSWORD_CHANGE_REQUIRED,
            "Troca de senha obrigatória antes de acessar este recurso.",
        )
    return user


def require_roles(*roles: str) -> Callable[..., User]:
    allowed = frozenset(roles)

    def role_dependency(
        current_user: Annotated[User, Depends(get_current_user)],
    ) -> User:
        if current_user.role not in allowed:
            raise AppError(403, FORBIDDEN, "Você não tem permissão para esta operação.")
        return current_user

    return role_dependency


def get_tenant_context(
    current_user: Annotated[User, Depends(get_current_user)],
) -> TenantContext:
    return TenantContext(
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
        role=current_user.role,
    )
