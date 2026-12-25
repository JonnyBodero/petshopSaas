import uuid
from datetime import timedelta

from sqlalchemy.orm import Session

from app.api.schemas.appointment import (
    AppointmentCreateRequest,
    AppointmentFilters,
    AppointmentPetSummary,
    AppointmentResponse,
    AppointmentServiceSummary,
    AppointmentStatusUpdateRequest,
    AppointmentTutorSummary,
)
from app.core.errors import (
    APPOINTMENT_CONFLICT,
    FORBIDDEN,
    INACTIVE_REFERENCE,
    INVALID_STATUS_TRANSITION,
    AppError,
    not_found,
    validation_error,
)
from app.core.time import (
    local_day_utc_bounds,
    to_local,
    to_local_iso,
    today_in_timezone,
)
from app.models.appointment import Appointment
from app.models.enums import AppointmentStatus, PetSize, UserRole
from app.models.pet import Pet
from app.models.service import Service
from app.models.tutor import Tutor
from app.models.user import User
from app.repositories.appointment_repository import AppointmentRepository
from app.repositories.pet_repository import PetRepository
from app.repositories.tenant_repository import TenantRepository
from app.repositories.tutor_repository import TutorRepository
from app.repositories.user_repository import UserRepository
from app.services.catalog_service import CatalogService

_FORBIDDEN_MESSAGE = "Você não tem permissão para esta operação."

_ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    AppointmentStatus.AGENDADO.value: frozenset(
        {AppointmentStatus.EM_ATENDIMENTO.value, AppointmentStatus.CANCELADO.value}
    ),
    AppointmentStatus.EM_ATENDIMENTO.value: frozenset(
        {AppointmentStatus.CONCLUIDO.value, AppointmentStatus.CANCELADO.value}
    ),
    AppointmentStatus.CONCLUIDO.value: frozenset(),
    AppointmentStatus.CANCELADO.value: frozenset(),
}


def is_valid_appointment_transition(current: str, target: str) -> bool:
    return target in _ALLOWED_TRANSITIONS.get(current, frozenset())


def _forbidden() -> AppError:
    return AppError(403, FORBIDDEN, _FORBIDDEN_MESSAGE)


def _tenant_timezone(db: Session, tenant_id: uuid.UUID) -> str:
    tenant = TenantRepository(db, tenant_id).get_by_id()
    if tenant is None:
        raise not_found()
    return tenant.timezone


def _build_response(
    appointment: Appointment,
    pet: Pet,
    tutor: Tutor,
    service: Service,
    timezone_name: str,
) -> AppointmentResponse:
    return AppointmentResponse(
        id=appointment.id,
        tutor_id=appointment.tutor_id,
        pet_id=appointment.pet_id,
        service_id=appointment.service_id,
        professional_id=appointment.professional_id,
        start_at=to_local_iso(appointment.start_at, timezone_name),
        duration_minutes=appointment.duration_minutes,
        status=AppointmentStatus(appointment.status),
        notes=appointment.notes,
        pet=AppointmentPetSummary(
            id=pet.id,
            name=pet.name,
            species=pet.species,
            breed=pet.breed,
            size=PetSize(pet.size),
        ),
        tutor=AppointmentTutorSummary(
            id=tutor.id,
            name=tutor.name,
            phone=tutor.phone,
        ),
        service=AppointmentServiceSummary(
            id=service.id,
            name=service.name,
        ),
        created_at=to_local_iso(appointment.created_at, timezone_name),
        updated_at=to_local_iso(appointment.updated_at, timezone_name),
    )


class AppointmentService:
    def __init__(self) -> None:
        self._catalog_service = CatalogService()

    def create_appointment(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        payload: AppointmentCreateRequest,
    ) -> AppointmentResponse:
        repo = AppointmentRepository(db, tenant_id)
        tutor_repo = TutorRepository(db, tenant_id)
        pet_repo = PetRepository(db, tenant_id)
        user_repo = UserRepository(db, tenant_id)

        try:
            tutor = tutor_repo.get_by_id(payload.tutor_id)
            if tutor is None:
                raise not_found()
            pet = pet_repo.get_by_id(payload.pet_id)
            if pet is None:
                raise not_found()
            professional = user_repo.get_by_id(payload.professional_id)
            if professional is None:
                raise not_found()

            if not tutor.is_active:
                raise AppError(
                    422,
                    INACTIVE_REFERENCE,
                    "Tutor inativo não pode ser usado em novos agendamentos.",
                )
            if not pet.is_active:
                raise AppError(
                    422,
                    INACTIVE_REFERENCE,
                    "Pet inativo não pode ser usado em novos agendamentos.",
                )
            if pet.tutor_id != tutor.id:
                raise validation_error("Pet não pertence ao tutor informado.")

            service = self._catalog_service.require_active_service_for_booking(
                db, tenant_id, payload.service_id
            )

            if not professional.is_active:
                raise AppError(
                    422,
                    INACTIVE_REFERENCE,
                    "Profissional inativo não pode ser usado em novos agendamentos.",
                )
            if professional.role != UserRole.PROFESSIONAL.value:
                raise validation_error("O usuário informado não é um profissional.")

            timezone_name = _tenant_timezone(db, tenant_id)

            locked_professional = repo.lock_professional(professional.id)
            if locked_professional is None:
                raise not_found()
            if not locked_professional.is_active:
                raise AppError(
                    422,
                    INACTIVE_REFERENCE,
                    "Profissional inativo não pode ser usado em novos agendamentos.",
                )
            if locked_professional.role != UserRole.PROFESSIONAL.value:
                raise validation_error("O usuário informado não é um profissional.")

            duration_minutes = service.estimated_duration_minutes
            start_at = payload.start_at
            end_at = start_at + timedelta(minutes=duration_minutes)
            conflict = repo.find_conflict(
                professional_id=locked_professional.id,
                start_at=start_at,
                end_at=end_at,
            )
            if conflict is not None:
                conflict_time = to_local(conflict.start_at, timezone_name).strftime(
                    "%d/%m/%Y às %H:%M"
                )
                requested_time = to_local(start_at, timezone_name).strftime("%d/%m/%Y às %H:%M")
                raise AppError(
                    409,
                    APPOINTMENT_CONFLICT,
                    (
                        f"Conflito de agenda: o profissional {locked_professional.name} "
                        f"já possui agendamento em {conflict_time}; o horário solicitado "
                        f"{requested_time} está em conflito."
                    ),
                )

            appointment = repo.create(
                tutor_id=tutor.id,
                pet_id=pet.id,
                service_id=service.id,
                professional_id=locked_professional.id,
                start_at=start_at,
                duration_minutes=duration_minutes,
                status=AppointmentStatus.AGENDADO.value,
                notes=payload.notes,
            )
            response = _build_response(appointment, pet, tutor, service, timezone_name)
            db.commit()
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return response

    def list_appointments(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        current_user: User,
        filters: AppointmentFilters,
    ) -> tuple[list[AppointmentResponse], int]:
        timezone_name = _tenant_timezone(db, tenant_id)
        today = today_in_timezone(timezone_name)

        if current_user.role == UserRole.PROFESSIONAL.value:
            if filters.professional_id is not None and filters.professional_id != current_user.id:
                raise _forbidden()
            if filters.date is not None and filters.date != today:
                raise _forbidden()
            selected_date = today
            professional_filter: uuid.UUID | None = current_user.id
        elif current_user.role in {
            UserRole.ADMIN.value,
            UserRole.ATTENDANT.value,
        }:
            selected_date = filters.date if filters.date is not None else today
            professional_filter = filters.professional_id
        else:
            raise _forbidden()

        start_from, start_to = local_day_utc_bounds(selected_date, timezone_name)
        status_filter = filters.status.value if filters.status is not None else None
        rows, total = AppointmentRepository(db, tenant_id).list_with_summaries(
            start_from=start_from,
            start_to=start_to,
            professional_id=professional_filter,
            status=status_filter,
            limit=filters.limit,
            offset=filters.offset,
        )
        responses = [
            _build_response(appointment, pet, tutor, service, timezone_name)
            for appointment, pet, tutor, service in rows
        ]
        return responses, total

    def get_appointment(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        appointment_id: uuid.UUID,
        current_user: User,
    ) -> AppointmentResponse:
        row = AppointmentRepository(db, tenant_id).get_detail(appointment_id)
        if row is None:
            raise not_found()
        appointment, pet, tutor, service = row

        if current_user.role == UserRole.PROFESSIONAL.value:
            if appointment.professional_id != current_user.id:
                raise _forbidden()
        elif current_user.role not in {
            UserRole.ADMIN.value,
            UserRole.ATTENDANT.value,
        }:
            raise _forbidden()

        timezone_name = _tenant_timezone(db, tenant_id)
        return _build_response(appointment, pet, tutor, service, timezone_name)

    def update_appointment_status(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        appointment_id: uuid.UUID,
        payload: AppointmentStatusUpdateRequest,
        current_user: User,
    ) -> AppointmentResponse:
        repo = AppointmentRepository(db, tenant_id)
        try:
            row = repo.get_detail(appointment_id, for_update=True)
            if row is None:
                raise not_found()
            appointment, pet, tutor, service = row

            if current_user.role == UserRole.PROFESSIONAL.value:
                if appointment.professional_id != current_user.id:
                    raise _forbidden()
            elif current_user.role not in {
                UserRole.ADMIN.value,
                UserRole.ATTENDANT.value,
            }:
                raise _forbidden()

            target_status = payload.status.value
            if not is_valid_appointment_transition(appointment.status, target_status):
                raise AppError(
                    422,
                    INVALID_STATUS_TRANSITION,
                    (
                        "Transição de status inválida: não é possível alterar "
                        f"de '{appointment.status}' para '{target_status}'."
                    ),
                )

            repo.update_status(appointment, target_status)
            timezone_name = _tenant_timezone(db, tenant_id)
            response = _build_response(appointment, pet, tutor, service, timezone_name)
            db.commit()
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return response
