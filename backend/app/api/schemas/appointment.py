from dataclasses import dataclass
from datetime import UTC, datetime
from datetime import date as DateType
from uuid import UUID

from pydantic import field_validator

from app.api.schemas.common import PaginatedResponse, RequestModel, ResponseModel
from app.models.enums import AppointmentStatus, PetSize


def _clean_optional_notes(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = value.strip()
    return normalized or None


class AppointmentCreateRequest(RequestModel):
    tutor_id: UUID
    pet_id: UUID
    service_id: UUID
    professional_id: UUID
    start_at: datetime
    notes: str | None = None

    @field_validator("start_at")
    @classmethod
    def validate_start_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Data/hora de início deve conter timezone.")
        return value.astimezone(UTC)

    @field_validator("notes")
    @classmethod
    def validate_notes(cls, value: str | None) -> str | None:
        return _clean_optional_notes(value)


class AppointmentStatusUpdateRequest(RequestModel):
    status: AppointmentStatus


@dataclass(frozen=True)
class AppointmentFilters:
    date: DateType | None = None
    professional_id: UUID | None = None
    status: AppointmentStatus | None = None
    limit: int = 50
    offset: int = 0


class AppointmentPetSummary(ResponseModel):
    id: UUID
    name: str
    species: str
    breed: str | None
    size: PetSize


class AppointmentTutorSummary(ResponseModel):
    id: UUID
    name: str
    phone: str | None


class AppointmentServiceSummary(ResponseModel):
    id: UUID
    name: str


class AppointmentResponse(ResponseModel):
    id: UUID
    tutor_id: UUID
    pet_id: UUID
    service_id: UUID
    professional_id: UUID
    start_at: str
    duration_minutes: int
    status: AppointmentStatus
    notes: str | None
    pet: AppointmentPetSummary
    tutor: AppointmentTutorSummary
    service: AppointmentServiceSummary
    created_at: str
    updated_at: str


AppointmentListResponse = PaginatedResponse[AppointmentResponse]
