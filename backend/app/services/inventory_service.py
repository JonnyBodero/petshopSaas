import uuid

from sqlalchemy.orm import Session

from app.api.schemas.stock import StockMovementCreateRequest, StockMovementResponse
from app.core.errors import (
    INACTIVE_REFERENCE,
    INSUFFICIENT_STOCK,
    AppError,
    not_found,
)
from app.core.time import to_local_iso
from app.models.enums import StockMovementType
from app.models.stock_movement import StockMovement
from app.repositories.product_repository import ProductRepository
from app.repositories.stock_movement_repository import StockMovementRepository
from app.repositories.tenant_repository import TenantRepository


def _tenant_timezone(db: Session, tenant_id: uuid.UUID) -> str:
    tenant = TenantRepository(db, tenant_id).get_by_id()
    if tenant is None:
        raise not_found()
    return tenant.timezone


def _build_response(movement: StockMovement, timezone_name: str) -> StockMovementResponse:
    return StockMovementResponse(
        id=movement.id,
        product_id=movement.product_id,
        movement_type=StockMovementType(movement.movement_type),
        quantity_delta=movement.quantity_delta,
        balance_after=movement.balance_after,
        reason=movement.reason,
        sale_id=movement.sale_id,
        created_by_user_id=movement.created_by_user_id,
        created_at=to_local_iso(movement.created_at, timezone_name),
    )


class InventoryService:
    def create_manual_movement(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        product_id: uuid.UUID,
        payload: StockMovementCreateRequest,
        user_id: uuid.UUID,
    ) -> StockMovementResponse:
        product_repo = ProductRepository(db, tenant_id)
        movement_repo = StockMovementRepository(db, tenant_id)
        try:
            product = product_repo.get_by_id(product_id, for_update=True)
            if product is None:
                raise not_found()
            if not product.is_active:
                raise AppError(
                    422,
                    INACTIVE_REFERENCE,
                    "Produto inativo não pode receber movimentações de estoque.",
                )
            new_balance = product.stock_quantity + payload.quantity_delta
            if new_balance < 0:
                raise AppError(
                    422,
                    INSUFFICIENT_STOCK,
                    "Estoque insuficiente para realizar a movimentação.",
                )
            timezone_name = _tenant_timezone(db, tenant_id)
            product_repo.set_stock_quantity(product, new_balance)
            movement = movement_repo.create(
                product_id=product.id,
                movement_type=payload.movement_type,
                quantity_delta=payload.quantity_delta,
                balance_after=new_balance,
                reason=payload.reason,
                created_by_user_id=user_id,
            )
            response = _build_response(movement, timezone_name)
            db.commit()
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return response

    def list_movements(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        product_id: uuid.UUID,
        *,
        limit: int,
        offset: int,
    ) -> tuple[list[StockMovementResponse], int]:
        ProductRepository(db, tenant_id).require_by_id(product_id)
        timezone_name = _tenant_timezone(db, tenant_id)
        movements, total = StockMovementRepository(db, tenant_id).list_by_product(
            product_id,
            limit=limit,
            offset=offset,
        )
        return [_build_response(movement, timezone_name) for movement in movements], total
