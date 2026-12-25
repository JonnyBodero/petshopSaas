import uuid
from collections.abc import Mapping
from decimal import Decimal

from sqlalchemy import func, select

from app.core.time import utc_now
from app.models.service import Service
from app.repositories.base import BaseRepository

_EDITABLE_FIELDS = frozenset(
    {
        "name",
        "estimated_duration_minutes",
        "price_small",
        "price_medium",
        "price_large",
        "is_active",
    }
)


class ServiceRepository(BaseRepository[Service]):
    model = Service

    def create(
        self,
        *,
        name: str,
        estimated_duration_minutes: int,
        price_small: Decimal,
        price_medium: Decimal,
        price_large: Decimal,
        is_active: bool = True,
    ) -> Service:
        service = Service(
            id=uuid.uuid4(),
            tenant_id=self.tenant_id,
            name=name,
            estimated_duration_minutes=estimated_duration_minutes,
            price_small=price_small,
            price_medium=price_medium,
            price_large=price_large,
            is_active=is_active,
        )
        self.db.add(service)
        self.db.flush()
        return service

    def list_services(
        self,
        *,
        include_inactive: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Service], int]:
        statement = self._tenant_query()
        if not include_inactive:
            statement = statement.where(Service.is_active.is_(True))

        total = int(self.db.scalar(select(func.count()).select_from(statement.subquery())) or 0)
        page = (
            statement.order_by(Service.created_at.asc(), Service.id.asc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.db.scalars(page).all()), total

    def update(self, service: Service, *, changes: Mapping[str, object]) -> Service:
        if service.tenant_id != self.tenant_id:
            raise ValueError("Serviço fora do tenant informado.")
        for field, value in changes.items():
            if field not in _EDITABLE_FIELDS:
                raise ValueError("Campo de serviço não editável.")
            setattr(service, field, value)
        service.updated_at = utc_now()
        self.db.flush()
        return service

    def set_active(self, service: Service, is_active: bool) -> Service:
        if service.tenant_id != self.tenant_id:
            raise ValueError("Serviço fora do tenant informado.")
        if service.is_active != is_active:
            service.is_active = is_active
            service.updated_at = utc_now()
            self.db.flush()
        return service

    def deactivate(self, service: Service) -> Service:
        return self.set_active(service, False)

    def reactivate(self, service: Service) -> Service:
        return self.set_active(service, True)
