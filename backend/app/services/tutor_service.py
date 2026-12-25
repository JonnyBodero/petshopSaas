import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Literal

from sqlalchemy.orm import Session

from app.api.schemas.common import format_money
from app.api.schemas.tutor import (
    HistoryItem,
    TutorCreateRequest,
    TutorUpdateRequest,
)
from app.core.errors import AppError, not_found
from app.core.time import to_local_iso
from app.models.tutor import Tutor
from app.repositories.history_repository import (
    AppointmentHistoryRecord,
    HistoryRecords,
    SaleHistoryRecord,
)
from app.repositories.tenant_repository import TenantRepository
from app.repositories.tutor_repository import TutorRepository


@dataclass(frozen=True)
class _HistoryEvent:
    type: Literal["appointment", "sale"]
    id: uuid.UUID
    occurred_at: datetime
    description: str
    status: str
    amount: Decimal | None


def _appointment_amount(record: AppointmentHistoryRecord) -> Decimal | None:
    if record.recorded_service_subtotal is not None:
        return record.recorded_service_subtotal
    if record.status != "concluido":
        return None
    if record.pet_size == "small":
        return record.price_small
    if record.pet_size == "medium":
        return record.price_medium
    if record.pet_size == "large":
        return record.price_large
    return None


def _sale_description(record: SaleHistoryRecord) -> str:
    descriptions = [description for description in record.item_descriptions if description]
    return ", ".join(descriptions) if descriptions else "Venda"


def build_history_page(
    records: HistoryRecords,
    *,
    timezone_name: str,
    limit: int,
    offset: int,
) -> tuple[list[HistoryItem], int]:
    events: list[_HistoryEvent] = []
    for appointment in records.appointments:
        events.append(
            _HistoryEvent(
                type="appointment",
                id=appointment.id,
                occurred_at=appointment.occurred_at,
                description=f"{appointment.service_name} — {appointment.pet_name}",
                status=appointment.status,
                amount=_appointment_amount(appointment),
            )
        )
    for sale in records.sales:
        events.append(
            _HistoryEvent(
                type="sale",
                id=sale.id,
                occurred_at=sale.occurred_at,
                description=_sale_description(sale),
                status=sale.status,
                amount=sale.total_amount,
            )
        )

    events.sort(key=lambda event: (event.occurred_at, event.id), reverse=True)
    total = len(events)
    page = events[offset : offset + limit]
    return (
        [
            HistoryItem(
                type=event.type,
                id=event.id,
                occurred_at=to_local_iso(event.occurred_at, timezone_name),
                description=event.description,
                status=event.status,
                amount=(format_money(event.amount) if event.amount is not None else None),
            )
            for event in page
        ],
        total,
    )


class TutorService:
    def create_tutor(self, db: Session, tenant_id: uuid.UUID, payload: TutorCreateRequest) -> Tutor:
        repo = TutorRepository(db, tenant_id)
        try:
            tutor = repo.create(
                name=payload.name,
                phone=payload.phone,
                email=payload.email,
                notes=payload.notes,
            )
            db.commit()
        except Exception:
            db.rollback()
            raise
        return tutor

    def list_tutors(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        *,
        q: str | None,
        include_inactive: bool,
        limit: int,
        offset: int,
    ) -> tuple[list[Tutor], int]:
        return TutorRepository(db, tenant_id).list_tutors(
            q=q,
            include_inactive=include_inactive,
            limit=limit,
            offset=offset,
        )

    def get_tutor(self, db: Session, tenant_id: uuid.UUID, tutor_id: uuid.UUID) -> Tutor:
        return TutorRepository(db, tenant_id).require_by_id(tutor_id)

    def update_tutor(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        tutor_id: uuid.UUID,
        payload: TutorUpdateRequest,
    ) -> Tutor:
        repo = TutorRepository(db, tenant_id)
        try:
            tutor = repo.get_by_id(tutor_id)
            if tutor is None:
                raise not_found()
            changes = payload.model_dump(exclude_unset=True)
            if changes:
                repo.update(tutor, changes=changes)
            db.commit()
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return tutor

    def deactivate_tutor(self, db: Session, tenant_id: uuid.UUID, tutor_id: uuid.UUID) -> Tutor:
        repo = TutorRepository(db, tenant_id)
        try:
            tutor = repo.require_by_id(tutor_id)
            repo.deactivate(tutor)
            db.commit()
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return tutor

    def reactivate_tutor(self, db: Session, tenant_id: uuid.UUID, tutor_id: uuid.UUID) -> Tutor:
        repo = TutorRepository(db, tenant_id)
        try:
            tutor = repo.require_by_id(tutor_id)
            repo.reactivate(tutor)
            db.commit()
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return tutor

    def get_tutor_history(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        tutor_id: uuid.UUID,
        *,
        limit: int,
        offset: int,
    ) -> tuple[list[HistoryItem], int]:
        repo = TutorRepository(db, tenant_id)
        repo.require_by_id(tutor_id)
        tenant = TenantRepository(db, tenant_id).get_by_id()
        if tenant is None:
            raise not_found()
        return build_history_page(
            repo.get_history(tutor_id),
            timezone_name=tenant.timezone,
            limit=limit,
            offset=offset,
        )
