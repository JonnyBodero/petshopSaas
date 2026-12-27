from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.schemas.common import PaginationParams, pagination_params
from app.api.schemas.reference import (
    ProductCategoryListResponse,
    ProductNameCreateRequest,
    ProductNameListResponse,
    ProductNameUpdateRequest,
    ProductReferenceResponse,
    ProductUnitListResponse,
    ReferenceCreateRequest,
    ReferenceUpdateRequest,
)
from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.enums import UserRole
from app.models.product_reference import ProductCategory, ProductName, ProductUnit
from app.models.user import User
from app.services.reference_service import ReferenceService

router = APIRouter(prefix="/api/v1", tags=["product-references"])
_service = ReferenceService()
AdminUser = Annotated[User, Depends(require_roles(UserRole.ADMIN.value))]
StaffUser = Annotated[
    User,
    Depends(require_roles(UserRole.ADMIN.value, UserRole.ATTENDANT.value)),
]
Pagination = Annotated[PaginationParams, Depends(pagination_params)]


@router.get("/product-names", response_model=ProductNameListResponse)
def list_product_names(
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
    pagination: Pagination,
    include_inactive: bool = False,
) -> dict[str, object]:
    items, total = _service.list_product_names(
        db,
        current_user.tenant_id,
        include_inactive=include_inactive,
        role=current_user.role,
        limit=pagination.limit,
        offset=pagination.offset,
    )
    return {
        "items": items,
        "total": total,
        "limit": pagination.limit,
        "offset": pagination.offset,
    }


@router.post("/product-names", response_model=ProductReferenceResponse, status_code=201)
def create_product_name(
    payload: ProductNameCreateRequest,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ProductName:
    return _service.create_product_name(db, current_user.tenant_id, payload.name)


@router.get("/product-names/{name_id}", response_model=ProductReferenceResponse)
def get_product_name(
    name_id: UUID,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> ProductName:
    return _service.get_product_name(db, current_user.tenant_id, name_id)


@router.patch("/product-names/{name_id}", response_model=ProductReferenceResponse)
def update_product_name(
    name_id: UUID,
    payload: ProductNameUpdateRequest,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ProductName:
    return _service.update_product_name(db, current_user.tenant_id, name_id, payload.name)


@router.delete("/product-names/{name_id}", status_code=204)
def delete_product_name(
    name_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    _service.delete_product_name(db, current_user.tenant_id, name_id)


@router.post("/product-names/{name_id}/deactivate", response_model=ProductReferenceResponse)
def deactivate_product_name(
    name_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ProductName:
    return _service.deactivate_product_name(db, current_user.tenant_id, name_id)


@router.post("/product-names/{name_id}/reactivate", response_model=ProductReferenceResponse)
def reactivate_product_name(
    name_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ProductName:
    return _service.reactivate_product_name(db, current_user.tenant_id, name_id)


@router.get("/product-categories", response_model=ProductCategoryListResponse)
def list_product_categories(
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
    pagination: Pagination,
    include_inactive: bool = False,
) -> dict[str, object]:
    items, total = _service.list_product_categories(
        db,
        current_user.tenant_id,
        include_inactive=include_inactive,
        role=current_user.role,
        limit=pagination.limit,
        offset=pagination.offset,
    )
    return {
        "items": items,
        "total": total,
        "limit": pagination.limit,
        "offset": pagination.offset,
    }


@router.post("/product-categories", response_model=ProductReferenceResponse, status_code=201)
def create_product_category(
    payload: ReferenceCreateRequest,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ProductCategory:
    return _service.create_product_category(db, current_user.tenant_id, payload.name)


@router.get("/product-categories/{category_id}", response_model=ProductReferenceResponse)
def get_product_category(
    category_id: UUID,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> ProductCategory:
    return _service.get_product_category(db, current_user.tenant_id, category_id)


@router.patch("/product-categories/{category_id}", response_model=ProductReferenceResponse)
def update_product_category(
    category_id: UUID,
    payload: ReferenceUpdateRequest,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ProductCategory:
    return _service.update_product_category(
        db, current_user.tenant_id, category_id, payload.name
    )


@router.delete("/product-categories/{category_id}", status_code=204)
def delete_product_category(
    category_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    _service.delete_product_category(db, current_user.tenant_id, category_id)


@router.post(
    "/product-categories/{category_id}/deactivate",
    response_model=ProductReferenceResponse,
)
def deactivate_product_category(
    category_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ProductCategory:
    return _service.deactivate_product_category(db, current_user.tenant_id, category_id)


@router.post(
    "/product-categories/{category_id}/reactivate",
    response_model=ProductReferenceResponse,
)
def reactivate_product_category(
    category_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ProductCategory:
    return _service.reactivate_product_category(db, current_user.tenant_id, category_id)


@router.get("/product-units", response_model=ProductUnitListResponse)
def list_product_units(
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
    pagination: Pagination,
    include_inactive: bool = False,
) -> dict[str, object]:
    items, total = _service.list_product_units(
        db,
        current_user.tenant_id,
        include_inactive=include_inactive,
        role=current_user.role,
        limit=pagination.limit,
        offset=pagination.offset,
    )
    return {
        "items": items,
        "total": total,
        "limit": pagination.limit,
        "offset": pagination.offset,
    }


@router.post("/product-units", response_model=ProductReferenceResponse, status_code=201)
def create_product_unit(
    payload: ReferenceCreateRequest,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ProductUnit:
    return _service.create_product_unit(db, current_user.tenant_id, payload.name)


@router.get("/product-units/{unit_id}", response_model=ProductReferenceResponse)
def get_product_unit(
    unit_id: UUID,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> ProductUnit:
    return _service.get_product_unit(db, current_user.tenant_id, unit_id)


@router.patch("/product-units/{unit_id}", response_model=ProductReferenceResponse)
def update_product_unit(
    unit_id: UUID,
    payload: ReferenceUpdateRequest,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ProductUnit:
    return _service.update_product_unit(db, current_user.tenant_id, unit_id, payload.name)


@router.delete("/product-units/{unit_id}", status_code=204)
def delete_product_unit(
    unit_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    _service.delete_product_unit(db, current_user.tenant_id, unit_id)


@router.post("/product-units/{unit_id}/deactivate", response_model=ProductReferenceResponse)
def deactivate_product_unit(
    unit_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ProductUnit:
    return _service.deactivate_product_unit(db, current_user.tenant_id, unit_id)


@router.post("/product-units/{unit_id}/reactivate", response_model=ProductReferenceResponse)
def reactivate_product_unit(
    unit_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ProductUnit:
    return _service.reactivate_product_unit(db, current_user.tenant_id, unit_id)
