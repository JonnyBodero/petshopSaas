import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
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


class Pet(Base):
    __tablename__ = "pets"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_pets_tenant_id_id"),
        ForeignKeyConstraint(
            ["tenant_id", "tutor_id"],
            ["tutors.tenant_id", "tutors.id"],
            ondelete="RESTRICT",
            name="fk_pets_tenant_tutor",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "species_id"],
            ["pet_species.tenant_id", "pet_species.id"],
            ondelete="RESTRICT",
            name="fk_pets_tenant_species",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "species_id", "breed_id"],
            ["pet_breeds.tenant_id", "pet_breeds.species_id", "pet_breeds.id"],
            ondelete="RESTRICT",
            name="fk_pets_tenant_species_breed",
        ),
        CheckConstraint("size IN ('small', 'medium', 'large')", name="size_valid"),
        CheckConstraint("weight_kg IS NULL OR weight_kg >= 0", name="weight_kg_non_negative"),
        CheckConstraint("length(btrim(name)) > 0", name="name_not_empty"),
        Index("ix_pets_tenant_tutor_active", "tenant_id", "tutor_id", "is_active"),
        Index("ix_pets_tenant_species", "tenant_id", "species_id"),
        Index("ix_pets_tenant_breed", "tenant_id", "breed_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="RESTRICT", name="fk_pets_tenant_id"),
        nullable=False,
    )
    tutor_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    species_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    species: Mapped[str] = mapped_column(String(60), nullable=False)
    breed_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    breed: Mapped[str | None] = mapped_column(String(80), nullable=True)
    size: Mapped[str] = mapped_column(String(10), nullable=False)
    birth_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    health_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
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
