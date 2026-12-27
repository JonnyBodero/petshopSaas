"""Catálogos auxiliares de nomes de produto e despesas financeiras.

Revision ID: 0003_expense_product_aux
Revises: 0002_auxiliary_catalogs
Create Date: 2026-12-27
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0003_expense_product_aux"
down_revision: str | None = "0002_auxiliary_catalogs"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def _create_timestamp_columns() -> list[sa.Column]:
    return [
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
    ]


def _create_reference_table(name: str, max_length: int) -> None:
    op.create_table(
        name,
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=max_length), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        *_create_timestamp_columns(),
        sa.CheckConstraint(
            "length(btrim(name)) > 0", name=f"ck_{name}_name_not_empty"
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name=f"fk_{name}_tenant_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=f"pk_{name}"),
        sa.UniqueConstraint("tenant_id", "id", name=f"uq_{name}_tenant_id_id"),
        sa.UniqueConstraint("tenant_id", "name", name=f"uq_{name}_tenant_name"),
    )
    op.create_index(f"ix_{name}_tenant_active", name, ["tenant_id", "is_active"])


def upgrade() -> None:
    _create_reference_table("product_names", 150)
    _create_reference_table("expense_descriptions", 255)
    _create_reference_table("expense_categories", 80)

    op.add_column(
        "products",
        sa.Column("name_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "financial_entries",
        sa.Column("description_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "financial_entries",
        sa.Column("category_id", postgresql.UUID(as_uuid=True), nullable=True),
    )

    bind = op.get_bind()

    product_name_ids: dict[tuple[uuid.UUID, str], uuid.UUID] = {}
    products = bind.execute(
        sa.text("SELECT id, tenant_id, name FROM products")
    ).mappings().all()
    for product in products:
        name = (product["name"] or "").strip() or "Produto sem nome"
        key = (product["tenant_id"], name.casefold())
        name_id = product_name_ids.get(key)
        if name_id is None:
            name_id = uuid.uuid4()
            bind.execute(
                sa.text(
                    "INSERT INTO product_names (id, tenant_id, name) "
                    "VALUES (:id, :tenant_id, :name)"
                ),
                {"id": name_id, "tenant_id": product["tenant_id"], "name": name},
            )
            product_name_ids[key] = name_id
        bind.execute(
            sa.text("UPDATE products SET name_id = :name_id WHERE id = :id"),
            {"name_id": name_id, "id": product["id"]},
        )

    description_ids: dict[tuple[uuid.UUID, str], uuid.UUID] = {}
    category_ids: dict[tuple[uuid.UUID, str], uuid.UUID] = {}
    expenses = bind.execute(
        sa.text(
            "SELECT id, tenant_id, description, category "
            "FROM financial_entries WHERE entry_type = 'expense'"
        )
    ).mappings().all()
    for entry in expenses:
        description = (entry["description"] or "").strip() or "Despesa"
        desc_key = (entry["tenant_id"], description.casefold())
        description_id = description_ids.get(desc_key)
        if description_id is None:
            description_id = uuid.uuid4()
            bind.execute(
                sa.text(
                    "INSERT INTO expense_descriptions (id, tenant_id, name) "
                    "VALUES (:id, :tenant_id, :name)"
                ),
                {
                    "id": description_id,
                    "tenant_id": entry["tenant_id"],
                    "name": description,
                },
            )
            description_ids[desc_key] = description_id

        category_name = (entry["category"] or "").strip()
        category_id: uuid.UUID | None = None
        if category_name:
            cat_key = (entry["tenant_id"], category_name.casefold())
            category_id = category_ids.get(cat_key)
            if category_id is None:
                category_id = uuid.uuid4()
                bind.execute(
                    sa.text(
                        "INSERT INTO expense_categories (id, tenant_id, name) "
                        "VALUES (:id, :tenant_id, :name)"
                    ),
                    {
                        "id": category_id,
                        "tenant_id": entry["tenant_id"],
                        "name": category_name,
                    },
                )
                category_ids[cat_key] = category_id

        bind.execute(
            sa.text(
                "UPDATE financial_entries SET description_id = :description_id, "
                "category_id = :category_id WHERE id = :id"
            ),
            {
                "description_id": description_id,
                "category_id": category_id,
                "id": entry["id"],
            },
        )

    op.alter_column("products", "name_id", nullable=False)
    op.create_foreign_key(
        "fk_products_tenant_name",
        "products",
        "product_names",
        ["tenant_id", "name_id"],
        ["tenant_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_financial_entries_tenant_description",
        "financial_entries",
        "expense_descriptions",
        ["tenant_id", "description_id"],
        ["tenant_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_financial_entries_tenant_category",
        "financial_entries",
        "expense_categories",
        ["tenant_id", "category_id"],
        ["tenant_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_index("ix_products_tenant_name_id", "products", ["tenant_id", "name_id"])
    op.create_index(
        "ix_financial_entries_tenant_description_id",
        "financial_entries",
        ["tenant_id", "description_id"],
    )
    op.create_index(
        "ix_financial_entries_tenant_category_id",
        "financial_entries",
        ["tenant_id", "category_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_financial_entries_tenant_category_id", table_name="financial_entries"
    )
    op.drop_index(
        "ix_financial_entries_tenant_description_id", table_name="financial_entries"
    )
    op.drop_index("ix_products_tenant_name_id", table_name="products")
    op.drop_constraint(
        "fk_financial_entries_tenant_category", "financial_entries", type_="foreignkey"
    )
    op.drop_constraint(
        "fk_financial_entries_tenant_description", "financial_entries", type_="foreignkey"
    )
    op.drop_constraint("fk_products_tenant_name", "products", type_="foreignkey")
    op.drop_column("financial_entries", "category_id")
    op.drop_column("financial_entries", "description_id")
    op.drop_column("products", "name_id")
    op.drop_index("ix_expense_categories_tenant_active", table_name="expense_categories")
    op.drop_table("expense_categories")
    op.drop_index("ix_expense_descriptions_tenant_active", table_name="expense_descriptions")
    op.drop_table("expense_descriptions")
    op.drop_index("ix_product_names_tenant_active", table_name="product_names")
    op.drop_table("product_names")
