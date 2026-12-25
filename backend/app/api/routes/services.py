from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.schemas.common import PaginationParams, pagination_params
from app.api.schemas.service import (
    ServiceCreateRequest,
    ServiceListResponse,
    ServiceResponse,
    ServiceUpdateRequest,
)
from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.enums import UserRole
from app.models.service import Service
from app.models.user import User
from app.services.catalog_service import CatalogService

router = APIRouter(prefix="/api/v1/services", tags=["services"])
_service = CatalogService()
AdminUser = Annotated[User, Depends(require_roles(UserRole.ADMIN.value))]
StaffUser = Annotated[
    User,
    Depends(require_roles(UserRole.ADMIN.value, UserRole.ATTENDANT.value)),
]
Pagination = Annotated[PaginationParams, Depends(pagination_params)]


@router.post("", response_model=ServiceResponse, status_code=201)
def create_service(
    payload: ServiceCreateRequest,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> Service:
    return _service.create_service(db, current_user.tenant_id, payload)


@router.get("", response_model=ServiceListResponse)
def list_services(
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
    pagination: Pagination,
    include_inactive: bool = False,
) -> dict[str, object]:
    items, total = _service.list_services(
        db,
        current_user.tenant_id,
        include_inactive=include_inactive,
        limit=pagination.limit,
        offset=pagination.offset,
        role=current_user.role,
    )
    return {
        "items": items,
        "total": total,
        "limit": pagination.limit,
        "offset": pagination.offset,
    }


@router.get("/{service_id}", response_model=ServiceResponse)
def get_service(
    service_id: UUID,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> Service:
    return _service.get_service(db, current_user.tenant_id, service_id)


@router.patch("/{service_id}", response_model=ServiceResponse)
def update_service(
    service_id: UUID,
    payload: ServiceUpdateRequest,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> Service:
    return _service.update_service(db, current_user.tenant_id, service_id, payload)


@router.post("/{service_id}/deactivate", response_model=ServiceResponse)
def deactivate_service(
    service_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> Service:
    return _service.deactivate_service(db, current_user.tenant_id, service_id)


@router.post("/{service_id}/reactivate", response_model=ServiceResponse)
def reactivate_service(
    service_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> Service:
    return _service.reactivate_service(db, current_user.tenant_id, service_id)
