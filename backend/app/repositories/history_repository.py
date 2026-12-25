import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.models import Appointment, Pet, Sale, SaleItem, Service


@dataclass(frozen=True)
class AppointmentHistoryRecord:
    id: uuid.UUID
    occurred_at: datetime
    status: str
    service_name: str
    pet_name: str
    pet_size: str
    price_small: Decimal
    price_medium: Decimal
    price_large: Decimal
    recorded_service_subtotal: Decimal | None


@dataclass(frozen=True)
class SaleHistoryRecord:
    id: uuid.UUID
    occurred_at: datetime
    status: str
    total_amount: Decimal
    item_descriptions: tuple[str, ...]


@dataclass(frozen=True)
class HistoryRecords:
    appointments: tuple[AppointmentHistoryRecord, ...]
    sales: tuple[SaleHistoryRecord, ...]


class HistoryRepository:
    """Consulta fontes de histórico sempre escopadas ao tenant autenticado."""

    def __init__(self, db: Session, tenant_id: uuid.UUID) -> None:
        if not isinstance(tenant_id, uuid.UUID):
            raise ValueError("tenant_id obrigatório para repositórios de tenant.")
        self.db = db
        self.tenant_id = tenant_id

    def for_tutor(self, tutor_id: uuid.UUID) -> HistoryRecords:
        return self._fetch(tutor_id=tutor_id)

    def for_pet(self, pet_id: uuid.UUID) -> HistoryRecords:
        return self._fetch(pet_id=pet_id)

    def _fetch(
        self,
        *,
        tutor_id: uuid.UUID | None = None,
        pet_id: uuid.UUID | None = None,
    ) -> HistoryRecords:
        if (tutor_id is None) == (pet_id is None):
            raise ValueError("Informe exatamente um tutor_id ou pet_id.")

        appointments_statement = (
            select(Appointment, Service, Pet)
            .join(
                Service,
                and_(
                    Service.tenant_id == Appointment.tenant_id,
                    Service.id == Appointment.service_id,
                ),
            )
            .join(
                Pet,
                and_(
                    Pet.tenant_id == Appointment.tenant_id,
                    Pet.id == Appointment.pet_id,
                ),
            )
            .where(Appointment.tenant_id == self.tenant_id)
        )

        via_appointment_sales = (
            select(SaleItem.sale_id.label("sale_id"))
            .join(
                Appointment,
                and_(
                    Appointment.tenant_id == SaleItem.tenant_id,
                    Appointment.id == SaleItem.appointment_id,
                ),
            )
            .where(SaleItem.tenant_id == self.tenant_id)
        )

        if tutor_id is not None:
            appointments_statement = appointments_statement.where(Appointment.tutor_id == tutor_id)
            via_appointment_sales = via_appointment_sales.where(Appointment.tutor_id == tutor_id)
            direct_sale_condition = Sale.tutor_id == tutor_id
        else:
            assert pet_id is not None
            appointments_statement = appointments_statement.where(Appointment.pet_id == pet_id)
            via_appointment_sales = via_appointment_sales.where(Appointment.pet_id == pet_id)
            direct_sale_condition = Sale.pet_id == pet_id

        appointments = list(
            self.db.execute(
                appointments_statement.order_by(Appointment.start_at.asc(), Appointment.id.asc())
            ).all()
        )
        appointment_ids = [row[0].id for row in appointments]

        recorded_subtotals: dict[uuid.UUID, Decimal] = {}
        if appointment_ids:
            subtotal_rows = self.db.execute(
                select(SaleItem.appointment_id, SaleItem.subtotal)
                .where(
                    SaleItem.tenant_id == self.tenant_id,
                    SaleItem.item_type == "service",
                    SaleItem.appointment_id.in_(appointment_ids),
                )
                .order_by(SaleItem.appointment_id.asc(), SaleItem.id.asc())
            ).all()
            for appointment_id, subtotal in subtotal_rows:
                if appointment_id is not None and appointment_id not in recorded_subtotals:
                    recorded_subtotals[appointment_id] = subtotal

        appointment_records = tuple(
            AppointmentHistoryRecord(
                id=appointment.id,
                occurred_at=appointment.start_at,
                status=appointment.status,
                service_name=service.name,
                pet_name=pet.name,
                pet_size=pet.size,
                price_small=service.price_small,
                price_medium=service.price_medium,
                price_large=service.price_large,
                recorded_service_subtotal=recorded_subtotals.get(appointment.id),
            )
            for appointment, service, pet in appointments
        )

        sales = list(
            self.db.scalars(
                select(Sale)
                .where(
                    Sale.tenant_id == self.tenant_id,
                    or_(
                        direct_sale_condition,
                        Sale.id.in_(via_appointment_sales),
                    ),
                )
                .order_by(Sale.created_at.asc(), Sale.id.asc())
            ).all()
        )
        sale_ids = [sale.id for sale in sales]
        descriptions_by_sale: dict[uuid.UUID, list[str]] = {sale_id: [] for sale_id in sale_ids}
        if sale_ids:
            item_rows = self.db.execute(
                select(SaleItem.sale_id, SaleItem.description)
                .where(
                    SaleItem.tenant_id == self.tenant_id,
                    SaleItem.sale_id.in_(sale_ids),
                )
                .order_by(
                    SaleItem.sale_id.asc(),
                    SaleItem.description.asc(),
                    SaleItem.id.asc(),
                )
            ).all()
            for sale_id, description in item_rows:
                descriptions_by_sale[sale_id].append(description)

        sale_records = tuple(
            SaleHistoryRecord(
                id=sale.id,
                occurred_at=sale.created_at,
                status=sale.status,
                total_amount=sale.total_amount,
                item_descriptions=tuple(descriptions_by_sale.get(sale.id, ())),
            )
            for sale in sales
        )
        return HistoryRecords(
            appointments=appointment_records,
            sales=sale_records,
        )
