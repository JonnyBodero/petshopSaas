import uuid
from datetime import datetime

from sqlalchemy import Select, and_, exists, func, select

from app.core.time import utc_now
from app.models.appointment import Appointment
from app.models.pet import Pet
from app.models.service import Service
from app.models.tutor import Tutor
from app.models.user import User
from app.repositories.base import BaseRepository


class AppointmentRepository(BaseRepository[Appointment]):
    model = Appointment

    def lock_by_ids(self, appointment_ids: list[uuid.UUID] | set[uuid.UUID]) -> list[Appointment]:
        ordered_ids = sorted(set(appointment_ids))
        if not ordered_ids:
            return []
        statement = (
            select(Appointment)
            .where(
                Appointment.tenant_id == self.tenant_id,
                Appointment.id.in_(ordered_ids),
            )
            .order_by(Appointment.id.asc())
            .with_for_update()
        )
        return list(self.db.scalars(statement).all())

    def create(
        self,
        *,
        tutor_id: uuid.UUID,
        pet_id: uuid.UUID,
        service_id: uuid.UUID,
        professional_id: uuid.UUID,
        start_at: datetime,
        duration_minutes: int,
        status: str = "agendado",
        notes: str | None = None,
    ) -> Appointment:
        appointment = Appointment(
            id=uuid.uuid4(),
            tenant_id=self.tenant_id,
            tutor_id=tutor_id,
            pet_id=pet_id,
            service_id=service_id,
            professional_id=professional_id,
            start_at=start_at,
            duration_minutes=duration_minutes,
            status=status,
            notes=notes,
        )
        self.db.add(appointment)
        self.db.flush()
        return appointment

    def lock_professional(self, professional_id: uuid.UUID) -> User | None:
        statement = (
            select(User)
            .where(User.tenant_id == self.tenant_id, User.id == professional_id)
            .with_for_update()
        )
        return self.db.scalars(statement).first()

    def find_conflict(
        self,
        *,
        professional_id: uuid.UUID,
        start_at: datetime,
        end_at: datetime,
        exclude_appointment_id: uuid.UUID | None = None,
    ) -> Appointment | None:
        appointment_end = Appointment.start_at + func.make_interval(
            0, 0, 0, 0, 0, Appointment.duration_minutes
        )
        statement = (
            select(Appointment)
            .where(
                Appointment.tenant_id == self.tenant_id,
                Appointment.professional_id == professional_id,
                Appointment.status != "cancelado",
                Appointment.start_at < end_at,
                appointment_end > start_at,
            )
            .order_by(Appointment.start_at.asc(), Appointment.id.asc())
            .limit(1)
        )
        if exclude_appointment_id is not None:
            statement = statement.where(Appointment.id != exclude_appointment_id)
        return self.db.scalars(statement).first()

    def _detail_statement(
        self,
    ) -> Select[tuple[Appointment, Pet, Tutor, Service]]:
        return (
            select(Appointment, Pet, Tutor, Service)
            .join(
                Pet,
                and_(
                    Pet.tenant_id == Appointment.tenant_id,
                    Pet.id == Appointment.pet_id,
                ),
            )
            .join(
                Tutor,
                and_(
                    Tutor.tenant_id == Appointment.tenant_id,
                    Tutor.id == Appointment.tutor_id,
                ),
            )
            .join(
                Service,
                and_(
                    Service.tenant_id == Appointment.tenant_id,
                    Service.id == Appointment.service_id,
                ),
            )
            .where(Appointment.tenant_id == self.tenant_id)
        )

    def get_detail(
        self,
        appointment_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> tuple[Appointment, Pet, Tutor, Service] | None:
        statement = self._detail_statement().where(Appointment.id == appointment_id)
        if for_update:
            statement = statement.with_for_update(of=Appointment)
        row = self.db.execute(statement).first()
        if row is None:
            return None
        return (row[0], row[1], row[2], row[3])

    def list_with_summaries(
        self,
        *,
        start_from: datetime,
        start_to: datetime,
        professional_id: uuid.UUID | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[tuple[Appointment, Pet, Tutor, Service]], int]:
        statement = self._detail_statement().where(
            Appointment.start_at >= start_from,
            Appointment.start_at < start_to,
        )
        if professional_id is not None:
            statement = statement.where(Appointment.professional_id == professional_id)
        if status is not None:
            statement = statement.where(Appointment.status == status)

        total = int(self.db.scalar(select(func.count()).select_from(statement.subquery())) or 0)
        page = (
            statement.order_by(Appointment.start_at.asc(), Appointment.id.asc())
            .limit(limit)
            .offset(offset)
        )
        rows = self.db.execute(page).all()
        return [(row[0], row[1], row[2], row[3]) for row in rows], total

    def update_status(self, appointment: Appointment, status: str) -> Appointment:
        if appointment.tenant_id != self.tenant_id:
            raise ValueError("Agendamento fora do tenant informado.")
        appointment.status = status
        appointment.updated_at = utc_now()
        self.db.flush()
        return appointment

    def update_details(
        self,
        appointment: Appointment,
        *,
        changes: dict[str, object],
    ) -> Appointment:
        if appointment.tenant_id != self.tenant_id:
            raise ValueError("Agendamento fora do tenant informado.")
        editable = {"pet_id", "professional_id", "start_at", "notes"}
        for field, value in changes.items():
            if field not in editable:
                raise ValueError("Campo de agendamento não editável.")
            setattr(appointment, field, value)
        appointment.updated_at = utc_now()
        self.db.flush()
        return appointment

    def has_open_appointments_for_professional(self, professional_id: uuid.UUID) -> bool:
        statement = select(
            exists().where(
                Appointment.tenant_id == self.tenant_id,
                Appointment.professional_id == professional_id,
                Appointment.status.not_in(["concluido", "cancelado"]),
            )
        )
        return bool(self.db.scalar(statement))
