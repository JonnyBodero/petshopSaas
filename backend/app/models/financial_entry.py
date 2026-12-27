import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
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


class FinancialEntry(Base):
    __tablename__ = "financial_entries"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_financial_entries_tenant_id_id"),
        ForeignKeyConstraint(
            ["tenant_id", "source_sale_id"],
            ["sales.tenant_id", "sales.id"],
            ondelete="RESTRICT",
            name="fk_financial_entries_tenant_source_sale",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "description_id"],
            ["expense_descriptions.tenant_id", "expense_descriptions.id"],
            ondelete="RESTRICT",
            name="fk_financial_entries_tenant_description",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "category_id"],
            ["expense_categories.tenant_id", "expense_categories.id"],
            ondelete="RESTRICT",
            name="fk_financial_entries_tenant_category",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "created_by_user_id"],
            ["users.tenant_id", "users.id"],
            ondelete="RESTRICT",
            name="fk_financial_entries_tenant_created_by",
        ),
        CheckConstraint(
            "entry_type IN ('revenue', 'reversal', 'expense')",
            name="entry_type_valid",
        ),
        CheckConstraint("amount >= 0", name="amount_non_negative"),
        CheckConstraint(
            "(entry_type = 'expense' AND category IS NOT NULL "
            "AND source_sale_id IS NULL AND amount > 0) OR "
            "(entry_type IN ('revenue', 'reversal') AND source_sale_id IS NOT NULL "
            "AND amount >= 0)",
            name="type_consistency",
        ),
        CheckConstraint("length(btrim(description)) > 0", name="description_not_empty"),
        Index(
            "uq_financial_entries_tenant_sale_type",
            "tenant_id",
            "source_sale_id",
            "entry_type",
            unique=True,
            postgresql_where=text("source_sale_id IS NOT NULL"),
        ),
        Index("ix_financial_entries_tenant_occurred_at", "tenant_id", "occurred_at"),
        Index(
            "ix_financial_entries_tenant_type_occurred_at",
            "tenant_id",
            "entry_type",
            "occurred_at",
        ),
        Index("ix_financial_entries_tenant_description_id", "tenant_id", "description_id"),
        Index("ix_financial_entries_tenant_category_id", "tenant_id", "category_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="RESTRICT", name="fk_financial_entries_tenant_id"),
        nullable=False,
    )
    entry_type: Mapped[str] = mapped_column(String(20), nullable=False)
    description_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    category_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    category: Mapped[str | None] = mapped_column(String(80), nullable=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source_sale_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )
