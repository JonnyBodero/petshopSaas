import uuid
from typing import Any, cast

from sqlalchemy import func, select

from app.core.time import utc_now
from app.models.base import Base
from app.models.expense_reference import ExpenseCategory, ExpenseDescription
from app.models.pet_reference import PetBreed, PetSpecies
from app.models.product_reference import ProductCategory, ProductName, ProductUnit
from app.repositories.base import BaseRepository


class _NamedReferenceRepository[ModelT: Base](BaseRepository[ModelT]):
    def _model(self) -> Any:
        return cast(Any, self.model)

    def _base_list_statement(self, include_inactive: bool):
        model = self._model()
        statement = self._tenant_query()
        if not include_inactive:
            statement = statement.where(model.is_active.is_(True))
        return statement

    def list_items(
        self,
        *,
        include_inactive: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ModelT], int]:
        model = self._model()
        statement = self._base_list_statement(include_inactive)
        total = int(self.db.scalar(select(func.count()).select_from(statement.subquery())) or 0)
        page = (
            statement.order_by(model.created_at.asc(), model.id.asc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.db.scalars(page).all()), total

    def find_by_name(self, name: str) -> ModelT | None:
        model = self._model()
        normalized = name.strip()
        statement = self._tenant_query().where(func.lower(model.name) == normalized.lower())
        return self.db.scalars(statement).first()

    def create_named(self, name: str, **extra: object) -> ModelT:
        model_cls = cast(Any, self.model)
        instance = model_cls(
            id=uuid.uuid4(),
            tenant_id=self.tenant_id,
            name=name.strip(),
            **extra,
        )
        self.db.add(instance)
        self.db.flush()
        return cast(ModelT, instance)

    def update_name(self, instance: ModelT, name: str) -> ModelT:
        record = cast(Any, instance)
        if record.tenant_id != self.tenant_id:
            raise ValueError("Registro auxiliar fora do tenant informado.")
        record.name = name.strip()
        record.updated_at = utc_now()
        self.db.flush()
        return instance

    def set_active(self, instance: ModelT, is_active: bool) -> ModelT:
        record = cast(Any, instance)
        if record.tenant_id != self.tenant_id:
            raise ValueError("Registro auxiliar fora do tenant informado.")
        if record.is_active != is_active:
            record.is_active = is_active
            record.updated_at = utc_now()
            self.db.flush()
        return instance

    def delete(self, instance: ModelT) -> None:
        record = cast(Any, instance)
        if record.tenant_id != self.tenant_id:
            raise ValueError("Registro auxiliar fora do tenant informado.")
        self.db.delete(instance)
        self.db.flush()


class ProductNameRepository(_NamedReferenceRepository[ProductName]):
    model = ProductName


class ProductCategoryRepository(_NamedReferenceRepository[ProductCategory]):
    model = ProductCategory


class ProductUnitRepository(_NamedReferenceRepository[ProductUnit]):
    model = ProductUnit

    def names_by_ids(self, unit_ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
        if not unit_ids:
            return {}
        rows = self.db.execute(
            select(ProductUnit.id, ProductUnit.name).where(
                ProductUnit.tenant_id == self.tenant_id,
                ProductUnit.id.in_(unit_ids),
            )
        ).all()
        return {row[0]: row[1] for row in rows}


class PetSpeciesRepository(_NamedReferenceRepository[PetSpecies]):
    model = PetSpecies


class ExpenseDescriptionRepository(_NamedReferenceRepository[ExpenseDescription]):
    model = ExpenseDescription


class ExpenseCategoryRepository(_NamedReferenceRepository[ExpenseCategory]):
    model = ExpenseCategory


class PetBreedRepository(_NamedReferenceRepository[PetBreed]):
    model = PetBreed

    def list_items(
        self,
        *,
        species_id: uuid.UUID | None = None,
        include_inactive: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[PetBreed], int]:
        statement = self._base_list_statement(include_inactive)
        if species_id is not None:
            statement = statement.where(PetBreed.species_id == species_id)
        total = int(self.db.scalar(select(func.count()).select_from(statement.subquery())) or 0)
        page = (
            statement.order_by(PetBreed.name.asc(), PetBreed.id.asc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.db.scalars(page).all()), total

    def find_by_name(
        self, name: str, *, species_id: uuid.UUID | None = None
    ) -> PetBreed | None:
        normalized = name.strip()
        statement = self._tenant_query().where(func.lower(PetBreed.name) == normalized.lower())
        if species_id is not None:
            statement = statement.where(PetBreed.species_id == species_id)
        return self.db.scalars(statement).first()
