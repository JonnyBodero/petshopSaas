from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.schemas.common import PaginationParams, pagination_params
from app.api.schemas.product import (
    ProductCreateRequest,
    ProductListResponse,
    ProductResponse,
    ProductUpdateRequest,
)
from app.api.schemas.stock import (
    StockMovementCreateRequest,
    StockMovementListResponse,
    StockMovementResponse,
)
from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.enums import UserRole
from app.models.user import User
from app.services.inventory_service import InventoryService
from app.services.product_service import ProductService

router = APIRouter(prefix="/api/v1/products", tags=["products"])
_product_service = ProductService()
_inventory_service = InventoryService()
AdminUser = Annotated[User, Depends(require_roles(UserRole.ADMIN.value))]
StaffUser = Annotated[
    User,
    Depends(require_roles(UserRole.ADMIN.value, UserRole.ATTENDANT.value)),
]
Pagination = Annotated[PaginationParams, Depends(pagination_params)]


@router.post("", response_model=ProductResponse, status_code=201)
def create_product(
    payload: ProductCreateRequest,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ProductResponse:
    return _product_service.create_product(db, current_user.tenant_id, payload)


@router.get("", response_model=ProductListResponse)
def list_products(
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
    pagination: Pagination,
    include_inactive: bool = False,
) -> dict[str, object]:
    items, total = _product_service.list_products(
        db,
        current_user.tenant_id,
        include_inactive=include_inactive,
        limit=pagination.limit,
        offset=pagination.offset,
        role=current_user.role,
    )
    return {
        "items": items,
        "total": total,
        "limit": pagination.limit,
        "offset": pagination.offset,
    }


@router.get("/{product_id}", response_model=ProductResponse)
def get_product(
    product_id: UUID,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> ProductResponse:
    return _product_service.get_product(db, current_user.tenant_id, product_id)


@router.patch("/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: UUID,
    payload: ProductUpdateRequest,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ProductResponse:
    return _product_service.update_product(db, current_user.tenant_id, product_id, payload)


@router.post("/{product_id}/deactivate", response_model=ProductResponse)
def deactivate_product(
    product_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ProductResponse:
    return _product_service.deactivate_product(db, current_user.tenant_id, product_id)


@router.post("/{product_id}/reactivate", response_model=ProductResponse)
def reactivate_product(
    product_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ProductResponse:
    return _product_service.reactivate_product(db, current_user.tenant_id, product_id)


@router.post(
    "/{product_id}/stock-movements",
    response_model=StockMovementResponse,
    status_code=201,
)
def create_stock_movement(
    product_id: UUID,
    payload: StockMovementCreateRequest,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> StockMovementResponse:
    return _inventory_service.create_manual_movement(
        db,
        current_user.tenant_id,
        product_id,
        payload,
        current_user.id,
    )


@router.get(
    "/{product_id}/stock-movements",
    response_model=StockMovementListResponse,
)
def list_stock_movements(
    product_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
    pagination: Pagination,
) -> dict[str, object]:
    items, total = _inventory_service.list_movements(
        db,
        current_user.tenant_id,
        product_id,
        limit=pagination.limit,
        offset=pagination.offset,
    )
    return {
        "items": items,
        "total": total,
        "limit": pagination.limit,
        "offset": pagination.offset,
    }
