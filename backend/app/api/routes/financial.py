from datetime import date as DateType
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.schemas.common import PaginationParams, pagination_params
from app.api.schemas.financial import (
    ExpenseCreateRequest,
    FinancialEntryListResponse,
    FinancialEntryResponse,
    FinancialFilters,
    FinancialSummaryResponse,
)
from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.enums import FinancialEntryType, UserRole
from app.models.user import User
from app.services.financial_service import FinancialService

router = APIRouter(prefix="/api/v1/financial", tags=["financial"])
_service = FinancialService()
AdminUser = Annotated[User, Depends(require_roles(UserRole.ADMIN.value))]
Pagination = Annotated[PaginationParams, Depends(pagination_params)]


@router.post("/expenses", response_model=FinancialEntryResponse, status_code=201)
def create_expense(
    payload: ExpenseCreateRequest,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> FinancialEntryResponse:
    return _service.create_expense(db, current_user.tenant_id, payload, current_user)


@router.get("/entries", response_model=FinancialEntryListResponse)
def list_entries(
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
    pagination: Pagination,
    start_date: DateType,
    end_date: DateType,
    entry_type: FinancialEntryType | None = None,
) -> dict[str, object]:
    filters = FinancialFilters(
        start_date=start_date,
        end_date=end_date,
        entry_type=entry_type,
        limit=pagination.limit,
        offset=pagination.offset,
    )
    items, total = _service.list_entries(db, current_user.tenant_id, filters, current_user)
    return {
        "items": items,
        "total": total,
        "limit": pagination.limit,
        "offset": pagination.offset,
    }


@router.get("/summary", response_model=FinancialSummaryResponse)
def get_summary(
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
    start_date: DateType,
    end_date: DateType,
) -> FinancialSummaryResponse:
    return _service.get_summary(
        db,
        current_user.tenant_id,
        start_date,
        end_date,
        current_user,
    )
