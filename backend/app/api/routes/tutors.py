from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.schemas.common import PaginationParams, pagination_params
from app.api.schemas.pet import (
    PetCreateRequest,
    PetListResponse,
    PetResponse,
)
from app.api.schemas.tutor import (
    HistoryListResponse,
    TutorCreateRequest,
    TutorListResponse,
    TutorResponse,
    TutorUpdateRequest,
)
from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.enums import UserRole
from app.models.pet import Pet
from app.models.tutor import Tutor
from app.models.user import User
from app.services.pet_service import PetService
from app.services.tutor_service import TutorService

router = APIRouter(prefix="/api/v1/tutors", tags=["tutors"])
_tutor_service = TutorService()
_pet_service = PetService()
StaffUser = Annotated[
    User,
    Depends(require_roles(UserRole.ADMIN.value, UserRole.ATTENDANT.value)),
]
Pagination = Annotated[PaginationParams, Depends(pagination_params)]


@router.post("", response_model=TutorResponse, status_code=201)
def create_tutor(
    payload: TutorCreateRequest,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> Tutor:
    return _tutor_service.create_tutor(db, current_user.tenant_id, payload)


@router.get("", response_model=TutorListResponse)
def list_tutors(
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
    pagination: Pagination,
    q: str | None = None,
    include_inactive: bool = False,
) -> dict[str, object]:
    items, total = _tutor_service.list_tutors(
        db,
        current_user.tenant_id,
        q=q,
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


@router.get("/{tutor_id}/history", response_model=HistoryListResponse)
def get_tutor_history(
    tutor_id: UUID,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
    pagination: Pagination,
) -> dict[str, object]:
    items, total = _tutor_service.get_tutor_history(
        db,
        current_user.tenant_id,
        tutor_id,
        limit=pagination.limit,
        offset=pagination.offset,
    )
    return {
        "items": items,
        "total": total,
        "limit": pagination.limit,
        "offset": pagination.offset,
    }


@router.post("/{tutor_id}/pets", response_model=PetResponse, status_code=201)
def create_pet(
    tutor_id: UUID,
    payload: PetCreateRequest,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> Pet:
    return _pet_service.create_pet(db, current_user.tenant_id, tutor_id, payload)


@router.get("/{tutor_id}/pets", response_model=PetListResponse)
def list_pets(
    tutor_id: UUID,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
    pagination: Pagination,
    include_inactive: bool = False,
) -> dict[str, object]:
    items, total = _pet_service.list_pets(
        db,
        current_user.tenant_id,
        tutor_id,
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


@router.post("/{tutor_id}/deactivate", response_model=TutorResponse)
def deactivate_tutor(
    tutor_id: UUID,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> Tutor:
    return _tutor_service.deactivate_tutor(db, current_user.tenant_id, tutor_id)


@router.post("/{tutor_id}/reactivate", response_model=TutorResponse)
def reactivate_tutor(
    tutor_id: UUID,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> Tutor:
    return _tutor_service.reactivate_tutor(db, current_user.tenant_id, tutor_id)


@router.get("/{tutor_id}", response_model=TutorResponse)
def get_tutor(
    tutor_id: UUID,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> Tutor:
    return _tutor_service.get_tutor(db, current_user.tenant_id, tutor_id)


@router.patch("/{tutor_id}", response_model=TutorResponse)
def update_tutor(
    tutor_id: UUID,
    payload: TutorUpdateRequest,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> Tutor:
    return _tutor_service.update_tutor(db, current_user.tenant_id, tutor_id, payload)
