import uuid

from sqlalchemy.orm import Session

from app.api.schemas.pet import (
    PetCreateRequest,
    PetUpdateRequest,
)
from app.api.schemas.tutor import HistoryItem
from app.core.errors import INACTIVE_REFERENCE, AppError, not_found
from app.models.pet import Pet
from app.repositories.pet_repository import PetRepository
from app.repositories.tenant_repository import TenantRepository
from app.repositories.tutor_repository import TutorRepository
from app.services.tutor_service import build_history_page


class PetService:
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
            pet = pet_repo.create(
                tutor_id=tutor.id,
                name=payload.name,
                species=payload.species,
                breed=payload.breed,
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
            changes: dict[str, object] = payload.model_dump(exclude_unset=True)
            if payload.size is not None and "size" in changes:
                changes["size"] = payload.size.value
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
