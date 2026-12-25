import uuid

from sqlalchemy.orm import Session

from app.api.schemas.product import (
    ProductCreateRequest,
    ProductResponse,
    ProductUpdateRequest,
)
from app.core.errors import FORBIDDEN, SKU_ALREADY_EXISTS, AppError, not_found
from app.models.enums import UserRole
from app.models.product import Product
from app.repositories.product_repository import ProductRepository

_FORBIDDEN_MESSAGE = "Você não tem permissão para esta operação."


def _build_response(product: Product) -> ProductResponse:
    return ProductResponse(
        id=product.id,
        name=product.name,
        sku=product.sku,
        category=product.category,
        price=product.price,
        stock_quantity=product.stock_quantity,
        minimum_stock=product.minimum_stock,
        is_active=product.is_active,
        low_stock=product.stock_quantity <= product.minimum_stock,
    )


class ProductService:
    def create_product(
        self, db: Session, tenant_id: uuid.UUID, payload: ProductCreateRequest
    ) -> ProductResponse:
        repo = ProductRepository(db, tenant_id)
        try:
            if payload.sku is not None and repo.sku_exists(payload.sku):
                raise AppError(409, SKU_ALREADY_EXISTS, "SKU já cadastrado.")
            product = repo.create(
                name=payload.name,
                sku=payload.sku,
                category=payload.category,
                price=payload.price,
                stock_quantity=payload.stock_quantity,
                minimum_stock=payload.minimum_stock,
            )
            db.commit()
            response = _build_response(product)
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
        return [_build_response(product) for product in products], total

    def get_product(
        self, db: Session, tenant_id: uuid.UUID, product_id: uuid.UUID
    ) -> ProductResponse:
        product = ProductRepository(db, tenant_id).get_by_id(product_id)
        if product is None:
            raise not_found()
        return _build_response(product)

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
            changes = payload.model_dump(exclude_unset=True)
            sku_value = changes.get("sku")
            if (
                "sku" in changes
                and isinstance(sku_value, str)
                and repo.sku_exists(sku_value, exclude_product_id=product.id)
            ):
                raise AppError(409, SKU_ALREADY_EXISTS, "SKU já cadastrado.")
            if changes:
                repo.update(product, changes=changes)
            db.commit()
            response = _build_response(product)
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
            response = _build_response(product)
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
            response = _build_response(product)
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return response
