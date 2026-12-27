import uuid

from sqlalchemy.orm import Session

from app.api.schemas.pet import (
    PetCreateRequest,
    PetUpdateRequest,
)
from app.api.schemas.tutor import HistoryItem
from app.core.errors import (
    INACTIVE_REFERENCE,
    AppError,
    not_found,
    validation_error,
)
from app.models.pet import Pet
from app.models.pet_reference import PetBreed, PetSpecies
from app.repositories.pet_repository import PetRepository
from app.repositories.reference_repository import PetBreedRepository, PetSpeciesRepository
from app.repositories.tenant_repository import TenantRepository
from app.repositories.tutor_repository import TutorRepository
from app.services.tutor_service import build_history_page


class PetService:
    def _resolve_species(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        *,
        species_id: uuid.UUID | None,
        species_name: str | None,
    ) -> PetSpecies:
        repo = PetSpeciesRepository(db, tenant_id)
        if species_id is not None:
            species = repo.get_by_id(species_id)
            if species is None:
                raise not_found()
            if not species.is_active:
                raise AppError(
                    422,
                    INACTIVE_REFERENCE,
                    "Espécie inativa não pode ser usada em pets.",
                )
            return species
        if species_name is not None and species_name.strip():
            species = repo.find_by_name(species_name)
            if species is None:
                return repo.create_named(species_name)
            if not species.is_active:
                raise AppError(
                    422,
                    INACTIVE_REFERENCE,
                    "Espécie inativa não pode ser usada em pets.",
                )
            return species
        raise validation_error(
            "Espécie não pode ser vazia.",
            [{"field": "species", "message": "Espécie não pode ser vazia."}],
        )

    def _resolve_breed(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        *,
        species: PetSpecies,
        breed_id: uuid.UUID | None,
        breed_name: str | None,
    ) -> PetBreed | None:
        repo = PetBreedRepository(db, tenant_id)
        if breed_id is not None:
            breed = repo.get_by_id(breed_id)
            if breed is None:
                raise not_found()
            if breed.species_id != species.id:
                raise validation_error("Raça não pertence à espécie informada.")
            if not breed.is_active:
                raise AppError(
                    422,
                    INACTIVE_REFERENCE,
                    "Raça inativa não pode ser usada em pets.",
                )
            return breed
        if breed_name is not None and breed_name.strip():
            breed = repo.find_by_name(breed_name, species_id=species.id)
            if breed is None:
                return repo.create_named(breed_name, species_id=species.id)
            if not breed.is_active:
                raise AppError(
                    422,
                    INACTIVE_REFERENCE,
                    "Raça inativa não pode ser usada em pets.",
                )
            return breed
        return None

    def create_pet(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        tutor_id: uuid.UUID,
        payload: PetCreateRequest,
    ) -> Pet:
        tutor_repo = TutorRepository(db, tenant_id)
        pet_repo = PetRepository(db, tenant_id)
        try:
            tutor = tutor_repo.get_by_id(tutor_id)
            if tutor is None:
                raise not_found()
            if not tutor.is_active:
                raise AppError(
                    422,
                    INACTIVE_REFERENCE,
                    "Tutor inativo não pode receber novos pets.",
                )
            species = self._resolve_species(
                db,
                tenant_id,
                species_id=payload.species_id,
                species_name=payload.species,
            )
            breed = self._resolve_breed(
                db,
                tenant_id,
                species=species,
                breed_id=payload.breed_id,
                breed_name=payload.breed,
            )
            pet = pet_repo.create(
                tutor_id=tutor.id,
                name=payload.name,
                species=species.name,
                species_id=species.id,
                breed=breed.name if breed is not None else None,
                breed_id=breed.id if breed is not None else None,
                size=payload.size.value,
                birth_date=payload.birth_date,
                weight_kg=payload.weight_kg,
                health_notes=payload.health_notes,
            )
            db.commit()
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return pet

    def list_pets(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        tutor_id: uuid.UUID,
        *,
        include_inactive: bool,
        limit: int,
        offset: int,
    ) -> tuple[list[Pet], int]:
        TutorRepository(db, tenant_id).require_by_id(tutor_id)
        return PetRepository(db, tenant_id).list_by_tutor(
            tutor_id,
            include_inactive=include_inactive,
            limit=limit,
            offset=offset,
        )

    def get_pet(self, db: Session, tenant_id: uuid.UUID, pet_id: uuid.UUID) -> Pet:
        return PetRepository(db, tenant_id).require_by_id(pet_id)

    def update_pet(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        pet_id: uuid.UUID,
        payload: PetUpdateRequest,
    ) -> Pet:
        repo = PetRepository(db, tenant_id)
        try:
            pet = repo.get_by_id(pet_id)
            if pet is None:
                raise not_found()
            fields = payload.model_fields_set
            changes: dict[str, object] = payload.model_dump(
                exclude_unset=True,
                exclude={"species", "species_id", "breed", "breed_id"},
            )
            if payload.size is not None and "size" in changes:
                changes["size"] = payload.size.value

            species_changed = "species_id" in fields or "species" in fields
            species: PetSpecies
            if species_changed:
                species = self._resolve_species(
                    db,
                    tenant_id,
                    species_id=payload.species_id,
                    species_name=payload.species,
                )
                changes["species_id"] = species.id
                changes["species"] = species.name
            else:
                species_repo = PetSpeciesRepository(db, tenant_id)
                existing_species = species_repo.get_by_id(pet.species_id)
                if existing_species is None:
                    species = self._resolve_species(
                        db,
                        tenant_id,
                        species_id=None,
                        species_name=pet.species,
                    )
                    changes["species_id"] = species.id
                    changes["species"] = species.name
                else:
                    species = existing_species

            breed_touched = "breed_id" in fields or "breed" in fields
            if breed_touched:
                breed = self._resolve_breed(
                    db,
                    tenant_id,
                    species=species,
                    breed_id=payload.breed_id,
                    breed_name=payload.breed,
                )
                changes["breed_id"] = breed.id if breed is not None else None
                changes["breed"] = breed.name if breed is not None else None
            elif species_changed:
                changes["breed_id"] = None
                changes["breed"] = None

            if changes:
                repo.update(pet, changes=changes)
            db.commit()
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return pet

    def deactivate_pet(self, db: Session, tenant_id: uuid.UUID, pet_id: uuid.UUID) -> Pet:
        repo = PetRepository(db, tenant_id)
        try:
            pet = repo.require_by_id(pet_id)
            repo.deactivate(pet)
            db.commit()
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return pet

    def reactivate_pet(self, db: Session, tenant_id: uuid.UUID, pet_id: uuid.UUID) -> Pet:
        repo = PetRepository(db, tenant_id)
        try:
            pet = repo.require_by_id(pet_id)
            repo.reactivate(pet)
            db.commit()
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return pet

    def get_pet_history(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        pet_id: uuid.UUID,
        *,
        limit: int,
        offset: int,
    ) -> tuple[list[HistoryItem], int]:
        repo = PetRepository(db, tenant_id)
        repo.require_by_id(pet_id)
        tenant = TenantRepository(db, tenant_id).get_by_id()
        if tenant is None:
            raise not_found()
        return build_history_page(
            repo.get_history(pet_id),
            timezone_name=tenant.timezone,
            limit=limit,
            offset=offset,
        )
