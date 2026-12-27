import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.time import utc_now
from app.models.base import Base


class PetSpecies(Base):
    __tablename__ = "pet_species"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_pet_species_tenant_id_id"),
        UniqueConstraint("tenant_id", "name", name="uq_pet_species_tenant_name"),
        CheckConstraint("length(btrim(name)) > 0", name="name_not_empty"),
        Index("ix_pet_species_tenant_active", "tenant_id", "is_active"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="RESTRICT", name="fk_pet_species_tenant_id"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(60), nullable=False)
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


class PetBreed(Base):
    __tablename__ = "pet_breeds"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_pet_breeds_tenant_id_id"),
        UniqueConstraint(
            "tenant_id", "species_id", "id", name="uq_pet_breeds_tenant_species_id_id"
        ),
        UniqueConstraint(
            "tenant_id", "species_id", "name", name="uq_pet_breeds_tenant_species_name"
        ),
        ForeignKeyConstraint(
            ["tenant_id", "species_id"],
            ["pet_species.tenant_id", "pet_species.id"],
            ondelete="RESTRICT",
            name="fk_pet_breeds_tenant_species",
        ),
        CheckConstraint("length(btrim(name)) > 0", name="name_not_empty"),
        Index("ix_pet_breeds_tenant_species_active", "tenant_id", "species_id", "is_active"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="RESTRICT", name="fk_pet_breeds_tenant_id"),
        nullable=False,
    )
    species_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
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
