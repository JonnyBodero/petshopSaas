from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.schemas.common import PaginationParams, pagination_params
from app.api.schemas.user import (
    PasswordResetResponse,
    UserCreateRequest,
    UserListResponse,
    UserResponse,
    UserUpdateRequest,
)
from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.enums import UserRole
from app.models.user import User
from app.services.user_service import UserService

router = APIRouter(prefix="/api/v1/users", tags=["users"])
_service = UserService()
AdminUser = Annotated[User, Depends(require_roles(UserRole.ADMIN.value))]
Pagination = Annotated[PaginationParams, Depends(pagination_params)]


@router.post("", response_model=UserResponse, status_code=201)
def create_user(
    payload: UserCreateRequest,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> User:
    return _service.create_user(db, current_user.tenant_id, payload)


@router.get("", response_model=UserListResponse)
def list_users(
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
    pagination: Pagination,
    include_inactive: bool = False,
) -> dict[str, object]:
    items, total = _service.list_users(
        db,
        current_user.tenant_id,
        include_inactive=include_inactive,
        limit=pagination.limit,
        offset=pagination.offset,
    )
    return {
        "items": items,
        "total": total,
        "limit": pagination.limit,
        "offset": pagination.offset,
    }


@router.get("/{user_id}", response_model=UserResponse)
def get_user(
    user_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> User:
    return _service.get_user(db, current_user.tenant_id, user_id)


@router.patch("/{user_id}", response_model=UserResponse)
def update_user(
    user_id: UUID,
    payload: UserUpdateRequest,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> User:
    return _service.update_user(db, current_user.tenant_id, user_id, payload)


@router.post("/{user_id}/deactivate", response_model=UserResponse)
def deactivate_user(
    user_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> User:
    return _service.deactivate_user(db, current_user.tenant_id, user_id)


@router.post("/{user_id}/reactivate", response_model=UserResponse)
def reactivate_user(
    user_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> User:
    return _service.reactivate_user(db, current_user.tenant_id, user_id)


@router.delete("/{user_id}")
def delete_user(
    user_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    _service.guard_user_deletion(db, current_user.tenant_id, user_id)


@router.post("/{user_id}/reset-password", response_model=PasswordResetResponse)
def reset_password(
    user_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> PasswordResetResponse:
    user, temporary_password = _service.reset_password(db, current_user.tenant_id, user_id)
    return PasswordResetResponse(
        user_id=user.id,
        temporary_password=temporary_password,
        must_change_password=True,
    )
