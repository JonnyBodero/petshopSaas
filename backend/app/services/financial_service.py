import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.api.schemas.financial import (
    ExpenseCreateRequest,
    FinancialEntryResponse,
    FinancialFilters,
    FinancialSummaryResponse,
)
from app.core.errors import FORBIDDEN, INVALID_PERIOD, AppError, not_found
from app.core.time import local_midnight_utc, local_period_utc_bounds, to_local_iso
from app.models.enums import FinancialEntryType, UserRole
from app.models.financial_entry import FinancialEntry
from app.models.user import User
from app.repositories.financial_repository import FinancialRepository
from app.repositories.tenant_repository import TenantRepository

_FORBIDDEN_MESSAGE = "Você não tem permissão para esta operação."
_TWO_PLACES = Decimal("0.01")


def _tenant_timezone(db: Session, tenant_id: uuid.UUID) -> str:
    tenant = TenantRepository(db, tenant_id).get_by_id()
    if tenant is None:
        raise not_found()
    return tenant.timezone


def _ensure_admin(current_user: User) -> None:
    if current_user.role != UserRole.ADMIN.value:
        raise AppError(403, FORBIDDEN, _FORBIDDEN_MESSAGE)


def _validate_period(start_date: date, end_date: date) -> None:
    if start_date > end_date:
        raise AppError(
            422,
            INVALID_PERIOD,
            "Data inicial não pode ser posterior à data final.",
        )


def _build_entry_response(entry: FinancialEntry, timezone_name: str) -> FinancialEntryResponse:
    return FinancialEntryResponse(
        id=entry.id,
        entry_type=FinancialEntryType(entry.entry_type),
        description=entry.description,
        category=entry.category,
        amount=entry.amount,
        occurred_at=to_local_iso(entry.occurred_at, timezone_name),
        source_sale_id=entry.source_sale_id,
        created_by_user_id=entry.created_by_user_id,
        created_at=to_local_iso(entry.created_at, timezone_name),
    )


class FinancialService:
    def create_expense(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        payload: ExpenseCreateRequest,
        current_user: User,
    ) -> FinancialEntryResponse:
        _ensure_admin(current_user)
        repo = FinancialRepository(db, tenant_id)
        try:
            timezone_name = _tenant_timezone(db, tenant_id)
            occurred_at = local_midnight_utc(payload.date, timezone_name)
            entry = repo.create_expense(
                description=payload.description,
                category=payload.category,
                amount=payload.amount,
                occurred_at=occurred_at,
                created_by_user_id=current_user.id,
            )
            response = _build_entry_response(entry, timezone_name)
            db.commit()
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return response

    def list_entries(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        filters: FinancialFilters,
        current_user: User,
    ) -> tuple[list[FinancialEntryResponse], int]:
        _ensure_admin(current_user)
        _validate_period(filters.start_date, filters.end_date)
        timezone_name = _tenant_timezone(db, tenant_id)
        start_at, end_at = local_period_utc_bounds(
            filters.start_date, filters.end_date, timezone_name
        )
        entry_type = filters.entry_type.value if filters.entry_type is not None else None
        entries, total = FinancialRepository(db, tenant_id).list_entries(
            start_at=start_at,
            end_at=end_at,
            entry_type=entry_type,
            limit=filters.limit,
            offset=filters.offset,
        )
        return (
            [_build_entry_response(entry, timezone_name) for entry in entries],
            total,
        )

    def get_summary(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        start_date: date,
        end_date: date,
        current_user: User,
    ) -> FinancialSummaryResponse:
        _ensure_admin(current_user)
        _validate_period(start_date, end_date)
        timezone_name = _tenant_timezone(db, tenant_id)
        start_at, end_at = local_period_utc_bounds(start_date, end_date, timezone_name)
        totals = FinancialRepository(db, tenant_id).totals_by_type(
            start_at=start_at,
            end_at=end_at,
        )
        total_revenue = (totals["revenue"] - totals["reversal"]).quantize(_TWO_PLACES)
        total_expense = totals["expense"].quantize(_TWO_PLACES)
        balance = (total_revenue - total_expense).quantize(_TWO_PLACES)
        return FinancialSummaryResponse(
            start_date=start_date,
            end_date=end_date,
            total_revenue=total_revenue,
            total_expense=total_expense,
            balance=balance,
        )
