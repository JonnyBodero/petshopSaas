import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.time import utc_now
from app.models.base import Base


class Service(Base):
    __tablename__ = "services"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_services_tenant_id_id"),
        CheckConstraint("estimated_duration_minutes > 0", name="estimated_duration_positive"),
        CheckConstraint("price_small >= 0", name="price_small_non_negative"),
        CheckConstraint("price_medium >= 0", name="price_medium_non_negative"),
        CheckConstraint("price_large >= 0", name="price_large_non_negative"),
        CheckConstraint("length(btrim(name)) > 0", name="name_not_empty"),
        Index("ix_services_tenant_id_is_active", "tenant_id", "is_active"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="RESTRICT", name="fk_services_tenant_id"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    estimated_duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    price_small: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    price_medium: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    price_large: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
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
