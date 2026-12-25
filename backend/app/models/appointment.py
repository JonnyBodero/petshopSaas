import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.time import utc_now
from app.models.base import Base


class Appointment(Base):
    __tablename__ = "appointments"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_appointments_tenant_id_id"),
        ForeignKeyConstraint(
            ["tenant_id", "tutor_id"],
            ["tutors.tenant_id", "tutors.id"],
            ondelete="RESTRICT",
            name="fk_appointments_tenant_tutor",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "pet_id"],
            ["pets.tenant_id", "pets.id"],
            ondelete="RESTRICT",
            name="fk_appointments_tenant_pet",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "service_id"],
            ["services.tenant_id", "services.id"],
            ondelete="RESTRICT",
            name="fk_appointments_tenant_service",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "professional_id"],
            ["users.tenant_id", "users.id"],
            ondelete="RESTRICT",
            name="fk_appointments_tenant_professional",
        ),
        CheckConstraint(
            "status IN ('agendado', 'em_atendimento', 'concluido', 'cancelado')",
            name="status_valid",
        ),
        CheckConstraint("duration_minutes > 0", name="duration_positive"),
        Index(
            "ix_appointments_tenant_professional_start",
            "tenant_id",
            "professional_id",
            "start_at",
        ),
        Index("ix_appointments_tenant_status_start", "tenant_id", "status", "start_at"),
        Index("ix_appointments_tenant_pet_id", "tenant_id", "pet_id"),
        Index("ix_appointments_tenant_tutor_id", "tenant_id", "tutor_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="RESTRICT", name="fk_appointments_tenant_id"),
        nullable=False,
    )
    tutor_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    pet_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    service_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    professional_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="agendado",
        server_default=text("'agendado'"),
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )
