import uuid
from collections.abc import Mapping
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select

from app.core.errors import not_found
from app.core.time import utc_now
from app.models.pet import Pet
from app.repositories.base import BaseRepository
from app.repositories.history_repository import HistoryRecords, HistoryRepository
from app.repositories.tutor_repository import TutorRepository

_EDITABLE_FIELDS = frozenset(
    {
        "name",
        "species",
        "species_id",
        "breed",
        "breed_id",
        "size",
        "birth_date",
        "weight_kg",
        "health_notes",
        "is_active",
    }
)


class PetRepository(BaseRepository[Pet]):
    model = Pet

    def create(
        self,
        *,
        tutor_id: uuid.UUID,
        name: str,
        species: str,
        species_id: uuid.UUID,
        breed: str | None,
        breed_id: uuid.UUID | None,
        size: str,
        birth_date: date | None,
        weight_kg: Decimal | None,
        health_notes: str | None,
        is_active: bool = True,
    ) -> Pet:
        tutor = TutorRepository(self.db, self.tenant_id).get_by_id(tutor_id)
        if tutor is None:
            raise not_found()
        pet = Pet(
            id=uuid.uuid4(),
            tenant_id=self.tenant_id,
            tutor_id=tutor.id,
            name=name,
            species=species,
            species_id=species_id,
            breed=breed,
            breed_id=breed_id,
            size=size,
            birth_date=birth_date,
            weight_kg=weight_kg,
            health_notes=health_notes,
            is_active=is_active,
        )
        self.db.add(pet)
        self.db.flush()
        return pet

    def list_by_tutor(
        self,
        tutor_id: uuid.UUID,
        *,
        include_inactive: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Pet], int]:
        statement = self._tenant_query().where(Pet.tutor_id == tutor_id)
        if not include_inactive:
            statement = statement.where(Pet.is_active.is_(True))

        total = int(self.db.scalar(select(func.count()).select_from(statement.subquery())) or 0)
        page = statement.order_by(Pet.created_at.asc(), Pet.id.asc()).limit(limit).offset(offset)
        return list(self.db.scalars(page).all()), total

    def update(self, pet: Pet, *, changes: Mapping[str, object]) -> Pet:
        if pet.tenant_id != self.tenant_id:
            raise ValueError("Pet fora do tenant informado.")
        for field, value in changes.items():
            if field not in _EDITABLE_FIELDS:
                raise ValueError("Campo de pet não editável.")
            setattr(pet, field, value)
        pet.updated_at = utc_now()
        self.db.flush()
        return pet

    def set_active(self, pet: Pet, is_active: bool) -> Pet:
        if pet.tenant_id != self.tenant_id:
            raise ValueError("Pet fora do tenant informado.")
        if pet.is_active != is_active:
            pet.is_active = is_active
            pet.updated_at = utc_now()
            self.db.flush()
        return pet

    def deactivate(self, pet: Pet) -> Pet:
        return self.set_active(pet, False)

    def reactivate(self, pet: Pet) -> Pet:
        return self.set_active(pet, True)

    def get_history(self, pet_id: uuid.UUID) -> HistoryRecords:
        return HistoryRepository(self.db, self.tenant_id).for_pet(pet_id)
