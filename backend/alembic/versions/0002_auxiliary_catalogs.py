"""Tabelas auxiliares multi-tenant, embalagem e vínculos de pets.

Revision ID: 0002_auxiliary_catalogs
Revises: 0001_initial_schema
Create Date: 2026-12-26
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0002_auxiliary_catalogs"
down_revision: str | None = "0001_initial_schema"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

DEFAULT_PRODUCT_UNITS = ("un", "kg", "g", "L", "ml", "cx", "pct")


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
    _create_reference_table("product_categories", 80)
    _create_reference_table("product_units", 20)
    _create_reference_table("pet_species", 60)

    op.create_table(
        "pet_breeds",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("species_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        *_create_timestamp_columns(),
        sa.CheckConstraint(
            "length(btrim(name)) > 0", name="ck_pet_breeds_name_not_empty"
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name="fk_pet_breeds_tenant_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "species_id"],
            ["pet_species.tenant_id", "pet_species.id"],
            name="fk_pet_breeds_tenant_species",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_pet_breeds"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_pet_breeds_tenant_id_id"),
        sa.UniqueConstraint(
            "tenant_id",
            "species_id",
            "id",
            name="uq_pet_breeds_tenant_species_id_id",
        ),
        sa.UniqueConstraint(
            "tenant_id",
            "species_id",
            "name",
            name="uq_pet_breeds_tenant_species_name",
        ),
    )
    op.create_index(
        "ix_pet_breeds_tenant_species_active",
        "pet_breeds",
        ["tenant_id", "species_id", "is_active"],
    )

    op.add_column(
        "products",
        sa.Column("category_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "products",
        sa.Column("unit_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "products",
        sa.Column(
            "pack_quantity",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
        ),
    )
    op.create_check_constraint(
        "ck_products_pack_quantity_positive",
        "products",
        "pack_quantity > 0",
    )

    op.add_column(
        "pets",
        sa.Column("species_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "pets",
        sa.Column("breed_id", postgresql.UUID(as_uuid=True), nullable=True),
    )

    bind = op.get_bind()
    tenant_ids = list(bind.execute(sa.text("SELECT id FROM tenants")).scalars())

    unit_ids: dict[tuple[uuid.UUID, str], uuid.UUID] = {}
    for tenant_id in tenant_ids:
        for unit_name in DEFAULT_PRODUCT_UNITS:
            unit_id = uuid.uuid4()
            bind.execute(
                sa.text(
                    "INSERT INTO product_units (id, tenant_id, name) "
                    "VALUES (:id, :tenant_id, :name)"
                ),
                {"id": unit_id, "tenant_id": tenant_id, "name": unit_name},
            )
            unit_ids[(tenant_id, unit_name.casefold())] = unit_id

    category_ids: dict[tuple[uuid.UUID, str], uuid.UUID] = {}
    products = bind.execute(
        sa.text("SELECT id, tenant_id, category FROM products")
    ).mappings().all()
    for product in products:
        category_name = (product["category"] or "").strip() or "Sem categoria"
        category_key = (product["tenant_id"], category_name.casefold())
        category_id = category_ids.get(category_key)
        if category_id is None:
            category_id = uuid.uuid4()
            bind.execute(
                sa.text(
                    "INSERT INTO product_categories (id, tenant_id, name) "
                    "VALUES (:id, :tenant_id, :name)"
                ),
                {
                    "id": category_id,
                    "tenant_id": product["tenant_id"],
                    "name": category_name,
                },
            )
            category_ids[category_key] = category_id
        default_unit_id = unit_ids[(product["tenant_id"], "un")]
        bind.execute(
            sa.text(
                "UPDATE products SET category_id = :category_id, unit_id = :unit_id "
                "WHERE id = :id"
            ),
            {
                "category_id": category_id,
                "unit_id": default_unit_id,
                "id": product["id"],
            },
        )

    species_ids: dict[tuple[uuid.UUID, str], uuid.UUID] = {}
    breed_ids: dict[tuple[uuid.UUID, str, str], uuid.UUID] = {}
    pets = bind.execute(
        sa.text("SELECT id, tenant_id, species, breed FROM pets")
    ).mappings().all()
    for pet in pets:
        species_name = (pet["species"] or "").strip() or "Não informada"
        species_key = (pet["tenant_id"], species_name.casefold())
        species_id = species_ids.get(species_key)
        if species_id is None:
            species_id = uuid.uuid4()
            bind.execute(
                sa.text(
                    "INSERT INTO pet_species (id, tenant_id, name) "
                    "VALUES (:id, :tenant_id, :name)"
                ),
                {
                    "id": species_id,
                    "tenant_id": pet["tenant_id"],
                    "name": species_name,
                },
            )
            species_ids[species_key] = species_id

        breed_name = (pet["breed"] or "").strip()
        breed_id: uuid.UUID | None = None
        if breed_name:
            breed_key = (pet["tenant_id"], species_name.casefold(), breed_name.casefold())
            breed_id = breed_ids.get(breed_key)
            if breed_id is None:
                breed_id = uuid.uuid4()
                bind.execute(
                    sa.text(
                        "INSERT INTO pet_breeds (id, tenant_id, species_id, name) "
                        "VALUES (:id, :tenant_id, :species_id, :name)"
                    ),
                    {
                        "id": breed_id,
                        "tenant_id": pet["tenant_id"],
                        "species_id": species_id,
                        "name": breed_name,
                    },
                )
                breed_ids[breed_key] = breed_id

        bind.execute(
            sa.text(
                "UPDATE pets SET species_id = :species_id, breed_id = :breed_id "
                "WHERE id = :id"
            ),
            {
                "species_id": species_id,
                "breed_id": breed_id,
                "id": pet["id"],
            },
        )

    op.alter_column("products", "category_id", nullable=False)
    op.alter_column("products", "unit_id", nullable=False)
    op.alter_column("pets", "species_id", nullable=False)

    op.create_foreign_key(
        "fk_products_tenant_category",
        "products",
        "product_categories",
        ["tenant_id", "category_id"],
        ["tenant_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_products_tenant_unit",
        "products",
        "product_units",
        ["tenant_id", "unit_id"],
        ["tenant_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_pets_tenant_species",
        "pets",
        "pet_species",
        ["tenant_id", "species_id"],
        ["tenant_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_pets_tenant_species_breed",
        "pets",
        "pet_breeds",
        ["tenant_id", "species_id", "breed_id"],
        ["tenant_id", "species_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        "ix_products_tenant_category_id", "products", ["tenant_id", "category_id"]
    )
    op.create_index("ix_products_tenant_unit_id", "products", ["tenant_id", "unit_id"])
    op.create_index("ix_pets_tenant_species", "pets", ["tenant_id", "species_id"])
    op.create_index("ix_pets_tenant_breed", "pets", ["tenant_id", "breed_id"])


def downgrade() -> None:
    op.drop_index("ix_pets_tenant_breed", table_name="pets")
    op.drop_index("ix_pets_tenant_species", table_name="pets")
    op.drop_index("ix_products_tenant_unit_id", table_name="products")
    op.drop_index("ix_products_tenant_category_id", table_name="products")
    op.drop_constraint("fk_pets_tenant_species_breed", "pets", type_="foreignkey")
    op.drop_constraint("fk_pets_tenant_species", "pets", type_="foreignkey")
    op.drop_constraint("fk_products_tenant_unit", "products", type_="foreignkey")
    op.drop_constraint("fk_products_tenant_category", "products", type_="foreignkey")
    op.drop_constraint("ck_products_pack_quantity_positive", "products", type_="check")
    op.drop_column("pets", "breed_id")
    op.drop_column("pets", "species_id")
    op.drop_column("products", "pack_quantity")
    op.drop_column("products", "unit_id")
    op.drop_column("products", "category_id")
    op.drop_index("ix_pet_breeds_tenant_species_active", table_name="pet_breeds")
    op.drop_table("pet_breeds")
    op.drop_index("ix_pet_species_tenant_active", table_name="pet_species")
    op.drop_table("pet_species")
    op.drop_index("ix_product_units_tenant_active", table_name="product_units")
    op.drop_table("product_units")
    op.drop_index("ix_product_categories_tenant_active", table_name="product_categories")
    op.drop_table("product_categories")
