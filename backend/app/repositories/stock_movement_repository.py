import uuid
from datetime import datetime

from sqlalchemy import func, select

from app.core.time import utc_now
from app.models.stock_movement import StockMovement
from app.repositories.base import BaseRepository


class StockMovementRepository(BaseRepository[StockMovement]):
    model = StockMovement

    def create(
        self,
        *,
        product_id: uuid.UUID,
        movement_type: str,
        quantity_delta: int,
        balance_after: int,
        reason: str | None,
        created_by_user_id: uuid.UUID,
        sale_id: uuid.UUID | None = None,
        created_at: datetime | None = None,
    ) -> StockMovement:
        movement = StockMovement(
            id=uuid.uuid4(),
            tenant_id=self.tenant_id,
            product_id=product_id,
            movement_type=movement_type,
            quantity_delta=quantity_delta,
            balance_after=balance_after,
            reason=reason,
            sale_id=sale_id,
            created_by_user_id=created_by_user_id,
            created_at=created_at or utc_now(),
        )
        self.db.add(movement)
        self.db.flush()
        return movement

    def list_by_product(
        self,
        product_id: uuid.UUID,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[StockMovement], int]:
        statement = self._tenant_query().where(StockMovement.product_id == product_id)
        total = int(self.db.scalar(select(func.count()).select_from(statement.subquery())) or 0)
        page = (
            statement.order_by(StockMovement.created_at.desc(), StockMovement.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.db.scalars(page).all()), total
