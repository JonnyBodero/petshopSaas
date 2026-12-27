from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.schemas.common import PaginationParams, pagination_params
from app.api.schemas.reference import (
    ExpenseCategoryCreateRequest,
    ExpenseCategoryListResponse,
    ExpenseCategoryUpdateRequest,
    ExpenseDescriptionCreateRequest,
    ExpenseDescriptionListResponse,
    ExpenseDescriptionUpdateRequest,
    ProductReferenceResponse,
)
from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.enums import UserRole
from app.models.expense_reference import ExpenseCategory, ExpenseDescription
from app.models.user import User
from app.services.reference_service import ReferenceService

router = APIRouter(prefix="/api/v1", tags=["expense-references"])
_service = ReferenceService()
AdminUser = Annotated[User, Depends(require_roles(UserRole.ADMIN.value))]
Pagination = Annotated[PaginationParams, Depends(pagination_params)]


@router.get("/expense-descriptions", response_model=ExpenseDescriptionListResponse)
def list_expense_descriptions(
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
    pagination: Pagination,
    include_inactive: bool = False,
) -> dict[str, object]:
    items, total = _service.list_expense_descriptions(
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


@router.post("/expense-descriptions", response_model=ProductReferenceResponse, status_code=201)
def create_expense_description(
    payload: ExpenseDescriptionCreateRequest,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ExpenseDescription:
    return _service.create_expense_description(db, current_user.tenant_id, payload.name)


@router.get("/expense-descriptions/{description_id}", response_model=ProductReferenceResponse)
def get_expense_description(
    description_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ExpenseDescription:
    return _service.get_expense_description(db, current_user.tenant_id, description_id)


@router.patch("/expense-descriptions/{description_id}", response_model=ProductReferenceResponse)
def update_expense_description(
    description_id: UUID,
    payload: ExpenseDescriptionUpdateRequest,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ExpenseDescription:
    return _service.update_expense_description(
        db, current_user.tenant_id, description_id, payload.name
    )


@router.delete("/expense-descriptions/{description_id}", status_code=204)
def delete_expense_description(
    description_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    _service.delete_expense_description(db, current_user.tenant_id, description_id)


@router.post(
    "/expense-descriptions/{description_id}/deactivate",
    response_model=ProductReferenceResponse,
)
def deactivate_expense_description(
    description_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ExpenseDescription:
    return _service.deactivate_expense_description(db, current_user.tenant_id, description_id)


@router.post(
    "/expense-descriptions/{description_id}/reactivate",
    response_model=ProductReferenceResponse,
)
def reactivate_expense_description(
    description_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ExpenseDescription:
    return _service.reactivate_expense_description(db, current_user.tenant_id, description_id)


@router.get("/expense-categories", response_model=ExpenseCategoryListResponse)
def list_expense_categories(
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
    pagination: Pagination,
    include_inactive: bool = False,
) -> dict[str, object]:
    items, total = _service.list_expense_categories(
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


@router.post("/expense-categories", response_model=ProductReferenceResponse, status_code=201)
def create_expense_category(
    payload: ExpenseCategoryCreateRequest,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ExpenseCategory:
    return _service.create_expense_category(db, current_user.tenant_id, payload.name)


@router.get("/expense-categories/{category_id}", response_model=ProductReferenceResponse)
def get_expense_category(
    category_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ExpenseCategory:
    return _service.get_expense_category(db, current_user.tenant_id, category_id)


@router.patch("/expense-categories/{category_id}", response_model=ProductReferenceResponse)
def update_expense_category(
    category_id: UUID,
    payload: ExpenseCategoryUpdateRequest,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ExpenseCategory:
    return _service.update_expense_category(
        db, current_user.tenant_id, category_id, payload.name
    )


@router.delete("/expense-categories/{category_id}", status_code=204)
def delete_expense_category(
    category_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    _service.delete_expense_category(db, current_user.tenant_id, category_id)


@router.post(
    "/expense-categories/{category_id}/deactivate",
    response_model=ProductReferenceResponse,
)
def deactivate_expense_category(
    category_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ExpenseCategory:
    return _service.deactivate_expense_category(db, current_user.tenant_id, category_id)


@router.post(
    "/expense-categories/{category_id}/reactivate",
    response_model=ProductReferenceResponse,
)
def reactivate_expense_category(
    category_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> ExpenseCategory:
    return _service.reactivate_expense_category(db, current_user.tenant_id, category_id)
