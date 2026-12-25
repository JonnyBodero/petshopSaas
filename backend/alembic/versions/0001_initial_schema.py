"""Esquema inicial do petshopSaas MVP.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-25
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tenants",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column(
            "timezone",
            sa.String(length=64),
            nullable=False,
            server_default=sa.text("'America/Sao_Paulo'"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "length(btrim(name)) > 0", name="ck_tenants_name_not_empty"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_tenants"),
    )

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "must_change_password",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "role IN ('admin', 'attendant', 'professional')",
            name="ck_users_role_valid",
        ),
        sa.CheckConstraint(
            "length(btrim(name)) > 0", name="ck_users_name_not_empty"
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name="fk_users_tenant_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_users_tenant_id_id"),
    )
    op.create_index(
        "ix_users_tenant_role_active",
        "users",
        ["tenant_id", "role", "is_active"],
        unique=False,
    )

    op.create_table(
        "tutors",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("phone", sa.String(length=30), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "length(btrim(name)) > 0", name="ck_tutors_name_not_empty"
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name="fk_tutors_tenant_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_tutors"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_tutors_tenant_id_id"),
    )
    op.create_index(
        "ix_tutors_tenant_id_is_active",
        "tutors",
        ["tenant_id", "is_active"],
        unique=False,
    )
    op.create_index(
        "ix_tutors_tenant_id_name", "tutors", ["tenant_id", "name"], unique=False
    )

    op.create_table(
        "pets",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tutor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("species", sa.String(length=60), nullable=False),
        sa.Column("breed", sa.String(length=80), nullable=True),
        sa.Column("size", sa.String(length=10), nullable=False),
        sa.Column("birth_date", sa.Date(), nullable=True),
        sa.Column("weight_kg", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column("health_notes", sa.Text(), nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "size IN ('small', 'medium', 'large')", name="ck_pets_size_valid"
        ),
        sa.CheckConstraint(
            "weight_kg IS NULL OR weight_kg >= 0",
            name="ck_pets_weight_kg_non_negative",
        ),
        sa.CheckConstraint(
            "length(btrim(name)) > 0", name="ck_pets_name_not_empty"
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name="fk_pets_tenant_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "tutor_id"],
            ["tutors.tenant_id", "tutors.id"],
            name="fk_pets_tenant_tutor",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_pets"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_pets_tenant_id_id"),
    )
    op.create_index(
        "ix_pets_tenant_tutor_active",
        "pets",
        ["tenant_id", "tutor_id", "is_active"],
        unique=False,
    )

    op.create_table(
        "services",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("estimated_duration_minutes", sa.Integer(), nullable=False),
        sa.Column("price_small", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("price_medium", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("price_large", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "estimated_duration_minutes > 0",
            name="ck_services_estimated_duration_positive",
        ),
        sa.CheckConstraint(
            "price_small >= 0", name="ck_services_price_small_non_negative"
        ),
        sa.CheckConstraint(
            "price_medium >= 0", name="ck_services_price_medium_non_negative"
        ),
        sa.CheckConstraint(
            "price_large >= 0", name="ck_services_price_large_non_negative"
        ),
        sa.CheckConstraint(
            "length(btrim(name)) > 0", name="ck_services_name_not_empty"
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name="fk_services_tenant_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_services"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_services_tenant_id_id"),
    )
    op.create_index(
        "ix_services_tenant_id_is_active",
        "services",
        ["tenant_id", "is_active"],
        unique=False,
    )

    op.create_table(
        "products",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("sku", sa.String(length=64), nullable=True),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "stock_quantity",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "minimum_stock",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("price >= 0", name="ck_products_price_non_negative"),
        sa.CheckConstraint(
            "stock_quantity >= 0", name="ck_products_stock_quantity_non_negative"
        ),
        sa.CheckConstraint(
            "minimum_stock >= 0", name="ck_products_minimum_stock_non_negative"
        ),
        sa.CheckConstraint(
            "length(btrim(name)) > 0", name="ck_products_name_not_empty"
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name="fk_products_tenant_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_products"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_products_tenant_id_id"),
        sa.UniqueConstraint("tenant_id", "sku", name="uq_products_tenant_sku"),
    )
    op.create_index(
        "ix_products_tenant_id_is_active",
        "products",
        ["tenant_id", "is_active"],
        unique=False,
    )

    op.create_table(
        "appointments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tutor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("pet_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("service_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("professional_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "start_at", sa.DateTime(timezone=True), nullable=False
        ),
        sa.Column("duration_minutes", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default=sa.text("'agendado'"),
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "status IN ('agendado', 'em_atendimento', 'concluido', 'cancelado')",
            name="ck_appointments_status_valid",
        ),
        sa.CheckConstraint(
            "duration_minutes > 0", name="ck_appointments_duration_positive"
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name="fk_appointments_tenant_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "tutor_id"],
            ["tutors.tenant_id", "tutors.id"],
            name="fk_appointments_tenant_tutor",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "pet_id"],
            ["pets.tenant_id", "pets.id"],
            name="fk_appointments_tenant_pet",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "service_id"],
            ["services.tenant_id", "services.id"],
            name="fk_appointments_tenant_service",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "professional_id"],
            ["users.tenant_id", "users.id"],
            name="fk_appointments_tenant_professional",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_appointments"),
        sa.UniqueConstraint(
            "tenant_id", "id", name="uq_appointments_tenant_id_id"
        ),
    )
    op.create_index(
        "ix_appointments_tenant_professional_start",
        "appointments",
        ["tenant_id", "professional_id", "start_at"],
        unique=False,
    )
    op.create_index(
        "ix_appointments_tenant_status_start",
        "appointments",
        ["tenant_id", "status", "start_at"],
        unique=False,
    )
    op.create_index(
        "ix_appointments_tenant_pet_id",
        "appointments",
        ["tenant_id", "pet_id"],
        unique=False,
    )
    op.create_index(
        "ix_appointments_tenant_tutor_id",
        "appointments",
        ["tenant_id", "tutor_id"],
        unique=False,
    )

    op.create_table(
        "sales",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tutor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("pet_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("payment_method", sa.String(length=20), nullable=False),
        sa.Column("total_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default=sa.text("'finalizada'"),
        ),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "payment_method IN ('cash', 'pix', 'debit_card', 'credit_card')",
            name="ck_sales_payment_method_valid",
        ),
        sa.CheckConstraint(
            "status IN ('finalizada', 'cancelada')",
            name="ck_sales_status_valid",
        ),
        sa.CheckConstraint(
            "total_amount >= 0", name="ck_sales_total_amount_non_negative"
        ),
        sa.CheckConstraint(
            "pet_id IS NULL OR tutor_id IS NOT NULL",
            name="ck_sales_pet_requires_tutor",
        ),
        sa.CheckConstraint(
            "(status = 'cancelada' AND cancelled_at IS NOT NULL "
            "AND cancelled_by_user_id IS NOT NULL) OR "
            "(status = 'finalizada' AND cancelled_at IS NULL "
            "AND cancelled_by_user_id IS NULL)",
            name="ck_sales_cancellation_consistency",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name="fk_sales_tenant_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "tutor_id"],
            ["tutors.tenant_id", "tutors.id"],
            name="fk_sales_tenant_tutor",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "pet_id"],
            ["pets.tenant_id", "pets.id"],
            name="fk_sales_tenant_pet",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "created_by_user_id"],
            ["users.tenant_id", "users.id"],
            name="fk_sales_tenant_created_by",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "cancelled_by_user_id"],
            ["users.tenant_id", "users.id"],
            name="fk_sales_tenant_cancelled_by",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_sales"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_sales_tenant_id_id"),
    )
    op.create_index(
        "ix_sales_tenant_status_created",
        "sales",
        ["tenant_id", "status", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_sales_tenant_tutor_id", "sales", ["tenant_id", "tutor_id"], unique=False
    )
    op.create_index(
        "ix_sales_tenant_pet_id", "sales", ["tenant_id", "pet_id"], unique=False
    )

    op.create_table(
        "sale_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sale_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("item_type", sa.String(length=10), nullable=False),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("appointment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("description", sa.String(length=200), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("subtotal", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.CheckConstraint(
            "item_type IN ('product', 'service')",
            name="ck_sale_items_item_type_valid",
        ),
        sa.CheckConstraint(
            "quantity > 0", name="ck_sale_items_quantity_positive"
        ),
        sa.CheckConstraint(
            "unit_price >= 0", name="ck_sale_items_unit_price_non_negative"
        ),
        sa.CheckConstraint(
            "subtotal >= 0", name="ck_sale_items_subtotal_non_negative"
        ),
        sa.CheckConstraint(
            "subtotal = quantity * unit_price", name="ck_sale_items_subtotal_matches"
        ),
        sa.CheckConstraint(
            "(item_type = 'product' AND product_id IS NOT NULL "
            "AND appointment_id IS NULL) OR "
            "(item_type = 'service' AND appointment_id IS NOT NULL "
            "AND product_id IS NULL AND quantity = 1)",
            name="ck_sale_items_type_consistency",
        ),
        sa.CheckConstraint(
            "length(btrim(description)) > 0",
            name="ck_sale_items_description_not_empty",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name="fk_sale_items_tenant_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "sale_id"],
            ["sales.tenant_id", "sales.id"],
            name="fk_sale_items_tenant_sale",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "product_id"],
            ["products.tenant_id", "products.id"],
            name="fk_sale_items_tenant_product",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "appointment_id"],
            ["appointments.tenant_id", "appointments.id"],
            name="fk_sale_items_tenant_appointment",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_sale_items"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_sale_items_tenant_id_id"),
    )
    op.create_index(
        "ix_sale_items_tenant_sale_id",
        "sale_items",
        ["tenant_id", "sale_id"],
        unique=False,
    )
    op.create_index(
        "ix_sale_items_tenant_appointment_id",
        "sale_items",
        ["tenant_id", "appointment_id"],
        unique=False,
    )
    op.create_index(
        "ix_sale_items_tenant_product_id",
        "sale_items",
        ["tenant_id", "product_id"],
        unique=False,
    )

    op.create_table(
        "stock_movements",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("movement_type", sa.String(length=20), nullable=False),
        sa.Column("quantity_delta", sa.Integer(), nullable=False),
        sa.Column("balance_after", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(length=255), nullable=True),
        sa.Column("sale_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "movement_type IN ('entry', 'adjustment', 'sale_out', 'sale_return')",
            name="ck_stock_movements_movement_type_valid",
        ),
        sa.CheckConstraint(
            "quantity_delta <> 0", name="ck_stock_movements_quantity_delta_non_zero"
        ),
        sa.CheckConstraint(
            "balance_after >= 0",
            name="ck_stock_movements_balance_after_non_negative",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name="fk_stock_movements_tenant_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "product_id"],
            ["products.tenant_id", "products.id"],
            name="fk_stock_movements_tenant_product",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "sale_id"],
            ["sales.tenant_id", "sales.id"],
            name="fk_stock_movements_tenant_sale",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "created_by_user_id"],
            ["users.tenant_id", "users.id"],
            name="fk_stock_movements_tenant_created_by",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_stock_movements"),
        sa.UniqueConstraint(
            "tenant_id", "id", name="uq_stock_movements_tenant_id_id"
        ),
    )
    op.create_index(
        "ix_stock_movements_tenant_product_created",
        "stock_movements",
        ["tenant_id", "product_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_stock_movements_tenant_sale_id",
        "stock_movements",
        ["tenant_id", "sale_id"],
        unique=False,
    )

    op.create_table(
        "financial_entries",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("entry_type", sa.String(length=20), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=True),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source_sale_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "entry_type IN ('revenue', 'reversal', 'expense')",
            name="ck_financial_entries_entry_type_valid",
        ),
        sa.CheckConstraint(
            "amount >= 0", name="ck_financial_entries_amount_non_negative"
        ),
        sa.CheckConstraint(
            "(entry_type = 'expense' AND category IS NOT NULL "
            "AND source_sale_id IS NULL AND amount > 0) OR "
            "(entry_type IN ('revenue', 'reversal') AND source_sale_id IS NOT NULL "
            "AND amount >= 0)",
            name="ck_financial_entries_type_consistency",
        ),
        sa.CheckConstraint(
            "length(btrim(description)) > 0",
            name="ck_financial_entries_description_not_empty",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name="fk_financial_entries_tenant_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "source_sale_id"],
            ["sales.tenant_id", "sales.id"],
            name="fk_financial_entries_tenant_source_sale",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "created_by_user_id"],
            ["users.tenant_id", "users.id"],
            name="fk_financial_entries_tenant_created_by",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_financial_entries"),
        sa.UniqueConstraint(
            "tenant_id", "id", name="uq_financial_entries_tenant_id_id"
        ),
    )
    op.create_index(
        "uq_financial_entries_tenant_sale_type",
        "financial_entries",
        ["tenant_id", "source_sale_id", "entry_type"],
        unique=True,
        postgresql_where=sa.text("source_sale_id IS NOT NULL"),
    )
    op.create_index(
        "ix_financial_entries_tenant_occurred_at",
        "financial_entries",
        ["tenant_id", "occurred_at"],
        unique=False,
    )
    op.create_index(
        "ix_financial_entries_tenant_type_occurred_at",
        "financial_entries",
        ["tenant_id", "entry_type", "occurred_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("financial_entries")
    op.drop_table("stock_movements")
    op.drop_table("sale_items")
    op.drop_table("sales")
    op.drop_table("appointments")
    op.drop_table("products")
    op.drop_table("services")
    op.drop_table("pets")
    op.drop_table("tutors")
    op.drop_table("users")
    op.drop_table("tenants")
