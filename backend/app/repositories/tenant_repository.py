import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import not_found
from app.core.time import utc_now
from app.models.tenant import Tenant


class TenantRepository:
    """Acesso ao tenant atual; operações de leitura/escrita usam o id do contexto."""

    def __init__(self, db: Session, tenant_id: uuid.UUID | None = None) -> None:
        self.db = db
        self.tenant_id = tenant_id

    def _require_tenant_id(self) -> uuid.UUID:
        if self.tenant_id is None:
            raise ValueError("tenant_id obrigatório.")
        return self.tenant_id

    def create(
        self,
        *,
        name: str,
        timezone: str,
        tenant_id: uuid.UUID | None = None,
    ) -> Tenant:
        tenant = Tenant(
            id=tenant_id or uuid.uuid4(),
            name=name,
            timezone=timezone,
        )
        self.db.add(tenant)
        self.db.flush()
        return tenant

    def get_by_id(self, *, for_update: bool = False) -> Tenant | None:
        tenant_id = self._require_tenant_id()
        statement = select(Tenant).where(Tenant.id == tenant_id)
        if for_update:
            statement = statement.with_for_update()
        return self.db.scalars(statement).first()

    def lock(self) -> Tenant:
        tenant = self.get_by_id(for_update=True)
        if tenant is None:
            raise not_found()
        return tenant

    def update(
        self,
        tenant: Tenant,
        *,
        name: str | None = None,
        timezone: str | None = None,
    ) -> Tenant:
        tenant_id = self._require_tenant_id()
        if tenant.id != tenant_id:
            raise ValueError("Tenant fora do contexto informado.")
        if name is not None:
            tenant.name = name
        if timezone is not None:
            tenant.timezone = timezone
        tenant.updated_at = utc_now()
        self.db.flush()
        return tenant
