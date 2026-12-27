import uuid

from sqlalchemy.orm import Session

from app.api.schemas.product import (
    ProductCreateRequest,
    ProductResponse,
    ProductUpdateRequest,
)
from app.core.errors import (
    FORBIDDEN,
    INACTIVE_REFERENCE,
    SKU_ALREADY_EXISTS,
    AppError,
    not_found,
    validation_error,
)
from app.models.enums import UserRole
from app.models.product import Product
from app.models.product_reference import ProductCategory, ProductName, ProductUnit
from app.repositories.product_repository import ProductRepository
from app.repositories.reference_repository import (
    ProductCategoryRepository,
    ProductNameRepository,
    ProductUnitRepository,
)

_FORBIDDEN_MESSAGE = "Você não tem permissão para esta operação."


def _build_response(product: Product, unit_name: str) -> ProductResponse:
    return ProductResponse(
        id=product.id,
        name_id=product.name_id,
        name=product.name,
        sku=product.sku,
        category=product.category,
        category_id=product.category_id,
        price=product.price,
        stock_quantity=product.stock_quantity,
        minimum_stock=product.minimum_stock,
        is_active=product.is_active,
        low_stock=product.stock_quantity <= product.minimum_stock,
        unit_id=product.unit_id,
        unit=unit_name,
        pack_quantity=product.pack_quantity,
    )


class ProductService:
    def _resolve_name(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        *,
        name_id: uuid.UUID | None,
        name: str | None,
        required: bool,
    ) -> ProductName | None:
        repo = ProductNameRepository(db, tenant_id)
        if name_id is not None:
            product_name = repo.get_by_id(name_id)
            if product_name is None:
                raise not_found()
            if not product_name.is_active:
                raise AppError(
                    422,
                    INACTIVE_REFERENCE,
                    "Nome de produto inativo não pode ser usado em produtos.",
                )
            return product_name
        if name is not None and name.strip():
            product_name = repo.find_by_name(name)
            if product_name is None:
                return repo.create_named(name)
            if not product_name.is_active:
                raise AppError(
                    422,
                    INACTIVE_REFERENCE,
                    "Nome de produto inativo não pode ser usado em produtos.",
                )
            return product_name
        if required:
            raise validation_error(
                "Nome não pode ser vazio.",
                [{"field": "name", "message": "Nome não pode ser vazio."}],
            )
        return None

    def _resolve_category(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        *,
        category_id: uuid.UUID | None,
        category_name: str | None,
        required: bool,
    ) -> ProductCategory | None:
        repo = ProductCategoryRepository(db, tenant_id)
        if category_id is not None:
            category = repo.get_by_id(category_id)
            if category is None:
                raise not_found()
            if not category.is_active:
                raise AppError(
                    422,
                    INACTIVE_REFERENCE,
                    "Categoria inativa não pode ser usada em produtos.",
                )
            return category
        if category_name is not None and category_name.strip():
            category = repo.find_by_name(category_name)
            if category is None:
                return repo.create_named(category_name)
            if not category.is_active:
                raise AppError(
                    422,
                    INACTIVE_REFERENCE,
                    "Categoria inativa não pode ser usada em produtos.",
                )
            return category
        if required:
            raise validation_error(
                "Categoria não pode ser vazia.",
                [{"field": "category", "message": "Categoria não pode ser vazia."}],
            )
        return None

    def _resolve_unit(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        *,
        unit_id: uuid.UUID | None,
        unit_name: str | None,
        required: bool,
    ) -> ProductUnit | None:
        repo = ProductUnitRepository(db, tenant_id)
        if unit_id is not None:
            unit = repo.get_by_id(unit_id)
            if unit is None:
                raise not_found()
            if not unit.is_active:
                raise AppError(
                    422,
                    INACTIVE_REFERENCE,
                    "Unidade inativa não pode ser usada em produtos.",
                )
            return unit
        target_name = unit_name.strip() if unit_name else ("un" if required else None)
        if target_name:
            unit = repo.find_by_name(target_name)
            if unit is None:
                return repo.create_named(target_name)
            if not unit.is_active:
                raise AppError(
                    422,
                    INACTIVE_REFERENCE,
                    "Unidade inativa não pode ser usada em produtos.",
                )
            return unit
        return None

    def _unit_name(self, db: Session, tenant_id: uuid.UUID, unit_id: uuid.UUID) -> str:
        unit = ProductUnitRepository(db, tenant_id).get_by_id(unit_id)
        if unit is None:
            raise not_found()
        return unit.name

    def create_product(
        self, db: Session, tenant_id: uuid.UUID, payload: ProductCreateRequest
    ) -> ProductResponse:
        repo = ProductRepository(db, tenant_id)
        try:
            product_name = self._resolve_name(
                db,
                tenant_id,
                name_id=payload.name_id,
                name=payload.name,
                required=True,
            )
            assert product_name is not None
            category = self._resolve_category(
                db,
                tenant_id,
                category_id=payload.category_id,
                category_name=payload.category,
                required=True,
            )
            assert category is not None
            unit = self._resolve_unit(
                db,
                tenant_id,
                unit_id=payload.unit_id,
                unit_name=payload.unit,
                required=True,
            )
            assert unit is not None
            if payload.sku is not None and repo.sku_exists(payload.sku):
                raise AppError(409, SKU_ALREADY_EXISTS, "SKU já cadastrado.")
            product = repo.create(
                name_id=product_name.id,
                name=product_name.name,
                sku=payload.sku,
                category=category.name,
                category_id=category.id,
                price=payload.price,
                unit_id=unit.id,
                pack_quantity=payload.pack_quantity,
                stock_quantity=payload.stock_quantity,
                minimum_stock=payload.minimum_stock,
            )
            db.commit()
            response = _build_response(product, unit.name)
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return response

    def list_products(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        *,
        include_inactive: bool,
        limit: int,
        offset: int,
        role: str,
    ) -> tuple[list[ProductResponse], int]:
        if include_inactive and role != UserRole.ADMIN.value:
            raise AppError(403, FORBIDDEN, _FORBIDDEN_MESSAGE)
        products, total = ProductRepository(db, tenant_id).list_products(
            include_inactive=include_inactive,
            limit=limit,
            offset=offset,
        )
        unit_names = ProductUnitRepository(db, tenant_id).names_by_ids(
            {product.unit_id for product in products}
        )
        return (
            [_build_response(product, unit_names.get(product.unit_id, "")) for product in products],
            total,
        )

    def get_product(
        self, db: Session, tenant_id: uuid.UUID, product_id: uuid.UUID
    ) -> ProductResponse:
        product = ProductRepository(db, tenant_id).get_by_id(product_id)
        if product is None:
            raise not_found()
        unit_name = self._unit_name(db, tenant_id, product.unit_id)
        return _build_response(product, unit_name)

    def update_product(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        product_id: uuid.UUID,
        payload: ProductUpdateRequest,
    ) -> ProductResponse:
        repo = ProductRepository(db, tenant_id)
        try:
            product = repo.get_by_id(product_id)
            if product is None:
                raise not_found()
            changes = payload.model_dump(
                exclude_unset=True,
                exclude={
                    "name_id",
                    "name",
                    "category_id",
                    "category",
                    "unit_id",
                    "unit",
                },
            )
            sku_value = changes.get("sku")
            if (
                "sku" in changes
                and isinstance(sku_value, str)
                and repo.sku_exists(sku_value, exclude_product_id=product.id)
            ):
                raise AppError(409, SKU_ALREADY_EXISTS, "SKU já cadastrado.")

            fields = payload.model_fields_set
            if "name_id" in fields or "name" in fields:
                product_name = self._resolve_name(
                    db,
                    tenant_id,
                    name_id=payload.name_id,
                    name=payload.name,
                    required=True,
                )
                assert product_name is not None
                changes["name_id"] = product_name.id
                changes["name"] = product_name.name

            if "category_id" in fields or "category" in fields:
                category = self._resolve_category(
                    db,
                    tenant_id,
                    category_id=payload.category_id,
                    category_name=payload.category,
                    required=True,
                )
                assert category is not None
                changes["category_id"] = category.id
                changes["category"] = category.name

            if "unit_id" in fields or "unit" in fields:
                unit = self._resolve_unit(
                    db,
                    tenant_id,
                    unit_id=payload.unit_id,
                    unit_name=payload.unit,
                    required=False,
                )
                if unit is not None:
                    changes["unit_id"] = unit.id

            if changes:
                repo.update(product, changes=changes)
            db.commit()
            response = _build_response(product, self._unit_name(db, tenant_id, product.unit_id))
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return response

    def deactivate_product(
        self, db: Session, tenant_id: uuid.UUID, product_id: uuid.UUID
    ) -> ProductResponse:
        repo = ProductRepository(db, tenant_id)
        try:
            product = repo.require_by_id(product_id)
            repo.deactivate(product)
            db.commit()
            response = _build_response(product, self._unit_name(db, tenant_id, product.unit_id))
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return response

    def reactivate_product(
        self, db: Session, tenant_id: uuid.UUID, product_id: uuid.UUID
    ) -> ProductResponse:
        repo = ProductRepository(db, tenant_id)
        try:
            product = repo.require_by_id(product_id)
            repo.reactivate(product)
            db.commit()
            response = _build_response(product, self._unit_name(db, tenant_id, product.unit_id))
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return response
