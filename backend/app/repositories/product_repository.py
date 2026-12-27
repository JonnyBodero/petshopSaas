import uuid
from collections.abc import Mapping
from decimal import Decimal

from sqlalchemy import func, select

from app.core.time import utc_now
from app.models.product import Product
from app.repositories.base import BaseRepository

_EDITABLE_FIELDS = frozenset(
    {
        "name_id",
        "name",
        "sku",
        "category",
        "category_id",
        "price",
        "minimum_stock",
        "unit_id",
        "pack_quantity",
        "is_active",
    }
)


class ProductRepository(BaseRepository[Product]):
    model = Product

    def create(
        self,
        *,
        name_id: uuid.UUID,
        name: str,
        sku: str | None,
        category: str,
        category_id: uuid.UUID,
        price: Decimal,
        unit_id: uuid.UUID,
        pack_quantity: int = 1,
        stock_quantity: int = 0,
        minimum_stock: int = 0,
        is_active: bool = True,
    ) -> Product:
        product = Product(
            id=uuid.uuid4(),
            tenant_id=self.tenant_id,
            name_id=name_id,
            name=name,
            sku=sku,
            category=category,
            category_id=category_id,
            price=price,
            unit_id=unit_id,
            pack_quantity=pack_quantity,
            stock_quantity=stock_quantity,
            minimum_stock=minimum_stock,
            is_active=is_active,
        )
        self.db.add(product)
        self.db.flush()
        return product

    def list_products(
        self,
        *,
        include_inactive: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Product], int]:
        statement = self._tenant_query()
        if not include_inactive:
            statement = statement.where(Product.is_active.is_(True))

        total = int(self.db.scalar(select(func.count()).select_from(statement.subquery())) or 0)
        page = (
            statement.order_by(Product.created_at.asc(), Product.id.asc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.db.scalars(page).all()), total

    def update(self, product: Product, *, changes: Mapping[str, object]) -> Product:
        if product.tenant_id != self.tenant_id:
            raise ValueError("Produto fora do tenant informado.")
        for field, value in changes.items():
            if field not in _EDITABLE_FIELDS:
                raise ValueError("Campo de produto não editável.")
            setattr(product, field, value)
        product.updated_at = utc_now()
        self.db.flush()
        return product

    def set_active(self, product: Product, is_active: bool) -> Product:
        if product.tenant_id != self.tenant_id:
            raise ValueError("Produto fora do tenant informado.")
        if product.is_active != is_active:
            product.is_active = is_active
            product.updated_at = utc_now()
            self.db.flush()
        return product

    def deactivate(self, product: Product) -> Product:
        return self.set_active(product, False)

    def reactivate(self, product: Product) -> Product:
        return self.set_active(product, True)

    def sku_exists(
        self,
        sku: str,
        *,
        exclude_product_id: uuid.UUID | None = None,
    ) -> bool:
        statement = self._tenant_query().where(Product.sku == sku)
        if exclude_product_id is not None:
            statement = statement.where(Product.id != exclude_product_id)
        return self.db.scalar(statement.with_only_columns(Product.id).limit(1)) is not None

    def lock_by_ids(self, product_ids: list[uuid.UUID] | set[uuid.UUID]) -> list[Product]:
        ordered_ids = sorted(set(product_ids))
        if not ordered_ids:
            return []
        statement = (
            select(Product)
            .where(Product.tenant_id == self.tenant_id, Product.id.in_(ordered_ids))
            .order_by(Product.id.asc())
            .with_for_update()
        )
        return list(self.db.scalars(statement).all())

    def set_stock_quantity(self, product: Product, stock_quantity: int) -> Product:
        if product.tenant_id != self.tenant_id:
            raise ValueError("Produto fora do tenant informado.")
        product.stock_quantity = stock_quantity
        product.updated_at = utc_now()
        self.db.flush()
        return product
