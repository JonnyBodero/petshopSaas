from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.schemas.tenant import (
    TenantRegisterRequest,
    TenantRegisterResponse,
    TenantResponse,
    TenantUpdateRequest,
)
from app.api.schemas.user import UserResponse
from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.enums import UserRole
from app.models.user import User
from app.services.tenant_service import TenantService

router = APIRouter(prefix="/api/v1", tags=["tenants"])
_service = TenantService()
AdminUser = Annotated[User, Depends(require_roles(UserRole.ADMIN.value))]


@router.post(
    "/tenants/register",
    response_model=TenantRegisterResponse,
    status_code=201,
)
def register_tenant(
    payload: TenantRegisterRequest,
    db: Annotated[Session, Depends(get_db)],
) -> TenantRegisterResponse:
    tenant, admin = _service.register(db, payload)
    return TenantRegisterResponse(
        tenant=TenantResponse.model_validate(tenant),
        admin=UserResponse.model_validate(admin),
    )


@router.get("/tenant", response_model=TenantResponse)
def get_tenant(
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> TenantResponse:
    tenant = _service.get_tenant(db, current_user.tenant_id)
    return TenantResponse.model_validate(tenant)


@router.patch("/tenant", response_model=TenantResponse)
def update_tenant(
    payload: TenantUpdateRequest,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> TenantResponse:
    tenant = _service.update_tenant(db, current_user.tenant_id, payload)
    return TenantResponse.model_validate(tenant)
