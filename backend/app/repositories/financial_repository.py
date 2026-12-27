import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, select

from app.core.time import utc_now
from app.models.enums import FinancialEntryType
from app.models.financial_entry import FinancialEntry
from app.repositories.base import BaseRepository


class FinancialRepository(BaseRepository[FinancialEntry]):
    model = FinancialEntry

    def create_entry(
        self,
        *,
        entry_type: str,
        description: str,
        category: str | None,
        amount: Decimal,
        occurred_at: datetime,
        source_sale_id: uuid.UUID | None,
        created_by_user_id: uuid.UUID,
        created_at: datetime | None = None,
        description_id: uuid.UUID | None = None,
        category_id: uuid.UUID | None = None,
    ) -> FinancialEntry:
        entry = FinancialEntry(
            id=uuid.uuid4(),
            tenant_id=self.tenant_id,
            entry_type=entry_type,
            description_id=description_id,
            description=description,
            category_id=category_id,
            category=category,
            amount=amount,
            occurred_at=occurred_at,
            source_sale_id=source_sale_id,
            created_by_user_id=created_by_user_id,
            created_at=created_at or utc_now(),
        )
        self.db.add(entry)
        self.db.flush()
        return entry

    def create_expense(
        self,
        *,
        description: str,
        category: str,
        description_id: uuid.UUID,
        category_id: uuid.UUID,
        amount: Decimal,
        occurred_at: datetime,
        created_by_user_id: uuid.UUID,
    ) -> FinancialEntry:
        return self.create_entry(
            entry_type=FinancialEntryType.EXPENSE.value,
            description=description,
            description_id=description_id,
            category=category,
            category_id=category_id,
            amount=amount,
            occurred_at=occurred_at,
            source_sale_id=None,
            created_by_user_id=created_by_user_id,
        )

    def get_by_sale_and_type(
        self, source_sale_id: uuid.UUID, entry_type: str
    ) -> FinancialEntry | None:
        statement = self._tenant_query().where(
            FinancialEntry.source_sale_id == source_sale_id,
            FinancialEntry.entry_type == entry_type,
        )
        return self.db.scalars(statement).first()

    def list_entries(
        self,
        *,
        start_at: datetime,
        end_at: datetime,
        entry_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[FinancialEntry], int]:
        statement = self._tenant_query().where(
            FinancialEntry.occurred_at >= start_at,
            FinancialEntry.occurred_at < end_at,
        )
        if entry_type is not None:
            statement = statement.where(FinancialEntry.entry_type == entry_type)

        total = int(self.db.scalar(select(func.count()).select_from(statement.subquery())) or 0)
        page = (
            statement.order_by(
                FinancialEntry.occurred_at.desc(),
                FinancialEntry.created_at.desc(),
                FinancialEntry.id.desc(),
            )
            .limit(limit)
            .offset(offset)
        )
        return list(self.db.scalars(page).all()), total

    def totals_by_type(self, *, start_at: datetime, end_at: datetime) -> dict[str, Decimal]:
        rows = self.db.execute(
            select(
                FinancialEntry.entry_type,
                func.coalesce(func.sum(FinancialEntry.amount), 0),
            )
            .where(
                FinancialEntry.tenant_id == self.tenant_id,
                FinancialEntry.occurred_at >= start_at,
                FinancialEntry.occurred_at < end_at,
            )
            .group_by(FinancialEntry.entry_type)
        ).all()
        totals = {
            FinancialEntryType.REVENUE.value: Decimal("0.00"),
            FinancialEntryType.REVERSAL.value: Decimal("0.00"),
            FinancialEntryType.EXPENSE.value: Decimal("0.00"),
        }
        for entry_type, total in rows:
            key = str(entry_type)
            if key in totals:
                totals[key] = Decimal(str(total))
        return totals
