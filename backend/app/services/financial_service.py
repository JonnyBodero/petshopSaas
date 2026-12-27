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
from app.core.errors import (
    FORBIDDEN,
    INACTIVE_REFERENCE,
    INVALID_PERIOD,
    AppError,
    not_found,
    validation_error,
)
from app.core.time import local_midnight_utc, local_period_utc_bounds, to_local_iso
from app.models.enums import FinancialEntryType, UserRole
from app.models.expense_reference import ExpenseCategory, ExpenseDescription
from app.models.financial_entry import FinancialEntry
from app.models.user import User
from app.repositories.financial_repository import FinancialRepository
from app.repositories.reference_repository import (
    ExpenseCategoryRepository,
    ExpenseDescriptionRepository,
)
from app.repositories.tenant_repository import TenantRepository
from app.services.financial_description import build_sale_entry_description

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


def _build_entry_response(
    entry: FinancialEntry,
    timezone_name: str,
    *,
    description: str | None = None,
) -> FinancialEntryResponse:
    return FinancialEntryResponse(
        id=entry.id,
        entry_type=FinancialEntryType(entry.entry_type),
        description_id=entry.description_id,
        description=description if description is not None else entry.description,
        category_id=entry.category_id,
        category=entry.category,
        amount=entry.amount,
        occurred_at=to_local_iso(entry.occurred_at, timezone_name),
        source_sale_id=entry.source_sale_id,
        created_by_user_id=entry.created_by_user_id,
        created_at=to_local_iso(entry.created_at, timezone_name),
    )


class FinancialService:
    def _resolve_expense_description(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        *,
        description_id: uuid.UUID | None,
        name: str | None,
    ) -> ExpenseDescription:
        repo = ExpenseDescriptionRepository(db, tenant_id)
        if description_id is not None:
            description = repo.get_by_id(description_id)
            if description is None:
                raise not_found()
            if not description.is_active:
                raise AppError(
                    422,
                    INACTIVE_REFERENCE,
                    "Descrição de despesa inativa não pode ser usada.",
                )
            return description
        if name is not None and name.strip():
            description = repo.find_by_name(name)
            if description is None:
                return repo.create_named(name)
            if not description.is_active:
                raise AppError(
                    422,
                    INACTIVE_REFERENCE,
                    "Descrição de despesa inativa não pode ser usada.",
                )
            return description
        raise validation_error(
            "Descrição não pode ser vazia.",
            [{"field": "description", "message": "Descrição não pode ser vazia."}],
        )

    def _resolve_expense_category(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        *,
        category_id: uuid.UUID | None,
        name: str | None,
    ) -> ExpenseCategory:
        repo = ExpenseCategoryRepository(db, tenant_id)
        if category_id is not None:
            category = repo.get_by_id(category_id)
            if category is None:
                raise not_found()
            if not category.is_active:
                raise AppError(
                    422,
                    INACTIVE_REFERENCE,
                    "Categoria de despesa inativa não pode ser usada.",
                )
            return category
        if name is not None and name.strip():
            category = repo.find_by_name(name)
            if category is None:
                return repo.create_named(name)
            if not category.is_active:
                raise AppError(
                    422,
                    INACTIVE_REFERENCE,
                    "Categoria de despesa inativa não pode ser usada.",
                )
            return category
        raise validation_error(
            "Categoria não pode ser vazia.",
            [{"field": "category", "message": "Categoria não pode ser vazia."}],
        )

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
            description = self._resolve_expense_description(
                db,
                tenant_id,
                description_id=payload.description_id,
                name=payload.description,
            )
            category = self._resolve_expense_category(
                db,
                tenant_id,
                category_id=payload.category_id,
                name=payload.category,
            )
            occurred_at = local_midnight_utc(payload.date, timezone_name)
            entry = repo.create_expense(
                description=description.name,
                description_id=description.id,
                category=category.name,
                category_id=category.id,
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
        descriptions: dict[tuple[uuid.UUID, str], str | None] = {}
        items: list[FinancialEntryResponse] = []
        for entry in entries:
            description: str | None = None
            if entry.source_sale_id is not None:
                cache_key = (entry.source_sale_id, entry.entry_type)
                if cache_key not in descriptions:
                    descriptions[cache_key] = build_sale_entry_description(
                        db,
                        tenant_id,
                        entry.source_sale_id,
                        entry.entry_type,
                    )
                description = descriptions[cache_key]
            items.append(
                _build_entry_response(entry, timezone_name, description=description)
            )
        return items, total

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
