from datetime import date as DateType
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.schemas.appointment import (
    AppointmentCreateRequest,
    AppointmentFilters,
    AppointmentListResponse,
    AppointmentResponse,
    AppointmentStatusUpdateRequest,
    AppointmentUpdateRequest,
)
from app.api.schemas.common import PaginationParams, pagination_params
from app.core.database import get_db
from app.core.dependencies import require_roles
from app.core.errors import validation_error
from app.models.enums import AppointmentStatus, UserRole
from app.models.user import User
from app.services.appointment_service import AppointmentService

router = APIRouter(prefix="/api/v1/appointments", tags=["appointments"])
_service = AppointmentService()
SchedulerUser = Annotated[
    User,
    Depends(require_roles(UserRole.ADMIN.value, UserRole.ATTENDANT.value)),
]
AppointmentUser = Annotated[
    User,
    Depends(
        require_roles(
            UserRole.ADMIN.value,
            UserRole.ATTENDANT.value,
            UserRole.PROFESSIONAL.value,
        )
    ),
]
Pagination = Annotated[PaginationParams, Depends(pagination_params)]


@router.post("", response_model=AppointmentResponse, status_code=201)
def create_appointment(
    payload: AppointmentCreateRequest,
    current_user: SchedulerUser,
    db: Annotated[Session, Depends(get_db)],
) -> AppointmentResponse:
    return _service.create_appointment(db, current_user.tenant_id, payload)


@router.get("", response_model=AppointmentListResponse)
def list_appointments(
    current_user: AppointmentUser,
    db: Annotated[Session, Depends(get_db)],
    pagination: Pagination,
    data_inicial: DateType | None = None,
    data_final: DateType | None = None,
    date: DateType | None = None,
    professional_id: UUID | None = None,
    profissional: UUID | None = None,
    status: AppointmentStatus | None = None,
) -> dict[str, object]:
    if (
        professional_id is not None
        and profissional is not None
        and professional_id != profissional
    ):
        raise validation_error(
            "Profissional informado de forma divergente.",
            [{"field": "profissional", "message": "Valores divergentes."}],
        )
    professional_filter = (
        professional_id if professional_id is not None else profissional
    )
    start_date = data_inicial if data_inicial is not None else date
    filters = AppointmentFilters(
        start_date=start_date,
        end_date=data_final,
        professional_id=professional_filter,
        status=status,
        limit=pagination.limit,
        offset=pagination.offset,
    )
    items, total = _service.list_appointments(db, current_user.tenant_id, current_user, filters)
    return {
        "items": items,
        "total": total,
        "limit": pagination.limit,
        "offset": pagination.offset,
    }


@router.get("/{appointment_id}", response_model=AppointmentResponse)
def get_appointment(
    appointment_id: UUID,
    current_user: AppointmentUser,
    db: Annotated[Session, Depends(get_db)],
) -> AppointmentResponse:
    return _service.get_appointment(db, current_user.tenant_id, appointment_id, current_user)


@router.patch("/{appointment_id}/status", response_model=AppointmentResponse)
def update_appointment_status(
    appointment_id: UUID,
    payload: AppointmentStatusUpdateRequest,
    current_user: AppointmentUser,
    db: Annotated[Session, Depends(get_db)],
) -> AppointmentResponse:
    return _service.update_appointment_status(
        db,
        current_user.tenant_id,
        appointment_id,
        payload,
        current_user,
    )


@router.patch("/{appointment_id}", response_model=AppointmentResponse)
def update_appointment(
    appointment_id: UUID,
    payload: AppointmentUpdateRequest,
    current_user: SchedulerUser,
    db: Annotated[Session, Depends(get_db)],
) -> AppointmentResponse:
    return _service.update_appointment(
        db,
        current_user.tenant_id,
        appointment_id,
        payload,
        current_user,
    )
