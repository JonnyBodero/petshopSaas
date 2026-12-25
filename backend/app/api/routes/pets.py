from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.schemas.common import PaginationParams, pagination_params
from app.api.schemas.pet import PetResponse, PetUpdateRequest
from app.api.schemas.tutor import HistoryListResponse
from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.enums import UserRole
from app.models.pet import Pet
from app.models.user import User
from app.services.pet_service import PetService

router = APIRouter(prefix="/api/v1/pets", tags=["pets"])
_service = PetService()
StaffUser = Annotated[
    User,
    Depends(require_roles(UserRole.ADMIN.value, UserRole.ATTENDANT.value)),
]
Pagination = Annotated[PaginationParams, Depends(pagination_params)]


@router.get("/{pet_id}/history", response_model=HistoryListResponse)
def get_pet_history(
    pet_id: UUID,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
    pagination: Pagination,
) -> dict[str, object]:
    items, total = _service.get_pet_history(
        db,
        current_user.tenant_id,
        pet_id,
        limit=pagination.limit,
        offset=pagination.offset,
    )
    return {
        "items": items,
        "total": total,
        "limit": pagination.limit,
        "offset": pagination.offset,
    }


@router.post("/{pet_id}/deactivate", response_model=PetResponse)
def deactivate_pet(
    pet_id: UUID,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> Pet:
    return _service.deactivate_pet(db, current_user.tenant_id, pet_id)


@router.post("/{pet_id}/reactivate", response_model=PetResponse)
def reactivate_pet(
    pet_id: UUID,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> Pet:
    return _service.reactivate_pet(db, current_user.tenant_id, pet_id)


@router.get("/{pet_id}", response_model=PetResponse)
def get_pet(
    pet_id: UUID,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> Pet:
    return _service.get_pet(db, current_user.tenant_id, pet_id)


@router.patch("/{pet_id}", response_model=PetResponse)
def update_pet(
    pet_id: UUID,
    payload: PetUpdateRequest,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> Pet:
    return _service.update_pet(db, current_user.tenant_id, pet_id, payload)
