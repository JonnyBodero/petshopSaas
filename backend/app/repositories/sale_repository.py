import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import and_, select

from app.core.time import utc_now
from app.models.sale import Sale, SaleItem
from app.repositories.base import BaseRepository


class SaleRepository(BaseRepository[Sale]):
    model = Sale

    def create_sale(
        self,
        *,
        tutor_id: uuid.UUID | None,
        pet_id: uuid.UUID | None,
        payment_method: str,
        total_amount: Decimal,
        status: str,
        created_by_user_id: uuid.UUID,
        created_at: datetime | None = None,
    ) -> Sale:
        timestamp = created_at or utc_now()
        sale = Sale(
            id=uuid.uuid4(),
            tenant_id=self.tenant_id,
            tutor_id=tutor_id,
            pet_id=pet_id,
            payment_method=payment_method,
            total_amount=total_amount,
            status=status,
            created_by_user_id=created_by_user_id,
            created_at=timestamp,
            updated_at=timestamp,
        )
        self.db.add(sale)
        self.db.flush()
        return sale

    def create_item(
        self,
        *,
        sale_id: uuid.UUID,
        item_type: str,
        product_id: uuid.UUID | None,
        appointment_id: uuid.UUID | None,
        description: str,
        quantity: int,
        unit_price: Decimal,
        subtotal: Decimal,
    ) -> SaleItem:
        item = SaleItem(
            id=uuid.uuid4(),
            tenant_id=self.tenant_id,
            sale_id=sale_id,
            item_type=item_type,
            product_id=product_id,
            appointment_id=appointment_id,
            description=description,
            quantity=quantity,
            unit_price=unit_price,
            subtotal=subtotal,
        )
        self.db.add(item)
        self.db.flush()
        return item

    def list_items(self, sale_id: uuid.UUID) -> list[SaleItem]:
        statement = (
            select(SaleItem)
            .where(SaleItem.tenant_id == self.tenant_id, SaleItem.sale_id == sale_id)
            .order_by(SaleItem.id.asc())
        )
        return list(self.db.scalars(statement).all())

    def appointment_has_finalized_sale(self, appointment_id: uuid.UUID) -> bool:
        statement = (
            select(SaleItem.id)
            .join(
                Sale,
                and_(
                    Sale.tenant_id == SaleItem.tenant_id,
                    Sale.id == SaleItem.sale_id,
                ),
            )
            .where(
                SaleItem.tenant_id == self.tenant_id,
                SaleItem.item_type == "service",
                SaleItem.appointment_id == appointment_id,
                Sale.status == "finalizada",
            )
            .limit(1)
        )
        return self.db.scalar(statement) is not None

    def mark_cancelled(
        self,
        sale: Sale,
        *,
        cancelled_at: datetime,
        cancelled_by_user_id: uuid.UUID,
    ) -> Sale:
        if sale.tenant_id != self.tenant_id:
            raise ValueError("Venda fora do tenant informado.")
        sale.status = "cancelada"
        sale.cancelled_at = cancelled_at
        sale.cancelled_by_user_id = cancelled_by_user_id
        sale.updated_at = cancelled_at
        self.db.flush()
        return sale
