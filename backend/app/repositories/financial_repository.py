import uuid
from datetime import datetime
from decimal import Decimal

from app.core.time import utc_now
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
    ) -> FinancialEntry:
        entry = FinancialEntry(
            id=uuid.uuid4(),
            tenant_id=self.tenant_id,
            entry_type=entry_type,
            description=description,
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

    def get_by_sale_and_type(
        self, source_sale_id: uuid.UUID, entry_type: str
    ) -> FinancialEntry | None:
        statement = self._tenant_query().where(
            FinancialEntry.source_sale_id == source_sale_id,
            FinancialEntry.entry_type == entry_type,
        )
        return self.db.scalars(statement).first()
