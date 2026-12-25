import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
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


class Sale(Base):
    __tablename__ = "sales"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_sales_tenant_id_id"),
        ForeignKeyConstraint(
            ["tenant_id", "tutor_id"],
            ["tutors.tenant_id", "tutors.id"],
            ondelete="RESTRICT",
            name="fk_sales_tenant_tutor",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "pet_id"],
            ["pets.tenant_id", "pets.id"],
            ondelete="RESTRICT",
            name="fk_sales_tenant_pet",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "created_by_user_id"],
            ["users.tenant_id", "users.id"],
            ondelete="RESTRICT",
            name="fk_sales_tenant_created_by",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "cancelled_by_user_id"],
            ["users.tenant_id", "users.id"],
            ondelete="RESTRICT",
            name="fk_sales_tenant_cancelled_by",
        ),
        CheckConstraint(
            "payment_method IN ('cash', 'pix', 'debit_card', 'credit_card')",
            name="payment_method_valid",
        ),
        CheckConstraint("status IN ('finalizada', 'cancelada')", name="status_valid"),
        CheckConstraint("total_amount >= 0", name="total_amount_non_negative"),
        CheckConstraint("pet_id IS NULL OR tutor_id IS NOT NULL", name="pet_requires_tutor"),
        CheckConstraint(
            "(status = 'cancelada' AND cancelled_at IS NOT NULL "
            "AND cancelled_by_user_id IS NOT NULL) OR "
            "(status = 'finalizada' AND cancelled_at IS NULL "
            "AND cancelled_by_user_id IS NULL)",
            name="cancellation_consistency",
        ),
        Index("ix_sales_tenant_status_created", "tenant_id", "status", "created_at"),
        Index("ix_sales_tenant_tutor_id", "tenant_id", "tutor_id"),
        Index("ix_sales_tenant_pet_id", "tenant_id", "pet_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="RESTRICT", name="fk_sales_tenant_id"),
        nullable=False,
    )
    tutor_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    pet_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    payment_method: Mapped[str] = mapped_column(String(20), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="finalizada",
        server_default=text("'finalizada'"),
    )
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )


class SaleItem(Base):
    __tablename__ = "sale_items"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_sale_items_tenant_id_id"),
        ForeignKeyConstraint(
            ["tenant_id", "sale_id"],
            ["sales.tenant_id", "sales.id"],
            ondelete="RESTRICT",
            name="fk_sale_items_tenant_sale",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "product_id"],
            ["products.tenant_id", "products.id"],
            ondelete="RESTRICT",
            name="fk_sale_items_tenant_product",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "appointment_id"],
            ["appointments.tenant_id", "appointments.id"],
            ondelete="RESTRICT",
            name="fk_sale_items_tenant_appointment",
        ),
        CheckConstraint("item_type IN ('product', 'service')", name="item_type_valid"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("unit_price >= 0", name="unit_price_non_negative"),
        CheckConstraint("subtotal >= 0", name="subtotal_non_negative"),
        CheckConstraint("subtotal = quantity * unit_price", name="subtotal_matches"),
        CheckConstraint(
            "(item_type = 'product' AND product_id IS NOT NULL "
            "AND appointment_id IS NULL) OR "
            "(item_type = 'service' AND appointment_id IS NOT NULL "
            "AND product_id IS NULL AND quantity = 1)",
            name="type_consistency",
        ),
        CheckConstraint("length(btrim(description)) > 0", name="description_not_empty"),
        Index("ix_sale_items_tenant_sale_id", "tenant_id", "sale_id"),
        Index("ix_sale_items_tenant_appointment_id", "tenant_id", "appointment_id"),
        Index("ix_sale_items_tenant_product_id", "tenant_id", "product_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="RESTRICT", name="fk_sale_items_tenant_id"),
        nullable=False,
    )
    sale_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    item_type: Mapped[str] = mapped_column(String(10), nullable=False)
    product_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    appointment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    description: Mapped[str] = mapped_column(String(200), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
