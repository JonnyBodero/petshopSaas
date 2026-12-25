import uuid
from typing import Any, cast

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.core.errors import not_found
from app.models.base import Base


class BaseRepository[ModelT: Base]:
    """Repositório base que exige tenant_id em toda operação escopada."""

    model: type[ModelT]

    def __init__(self, db: Session, tenant_id: uuid.UUID) -> None:
        if not isinstance(tenant_id, uuid.UUID):
            raise ValueError("tenant_id obrigatório para repositórios de tenant.")
        self.db = db
        self.tenant_id = tenant_id

    def _tenant_query(self) -> Select[tuple[ModelT]]:
        model = cast(Any, self.model)
        return select(self.model).where(model.tenant_id == self.tenant_id)

    def get_by_id(self, resource_id: uuid.UUID, *, for_update: bool = False) -> ModelT | None:
        model = cast(Any, self.model)
        statement = self._tenant_query().where(model.id == resource_id)
        if for_update:
            statement = statement.with_for_update()
        return self.db.scalars(statement).first()

    def require_by_id(self, resource_id: uuid.UUID, *, for_update: bool = False) -> ModelT:
        resource = self.get_by_id(resource_id, for_update=for_update)
        if resource is None:
            raise not_found()
        return resource
