from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.schemas.common import PaginationParams, pagination_params
from app.api.schemas.reference import (
    BreedCreateRequest,
    BreedListResponse,
    BreedResponse,
    BreedUpdateRequest,
    SpeciesCreateRequest,
    SpeciesListResponse,
    SpeciesResponse,
    SpeciesUpdateRequest,
)
from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.enums import UserRole
from app.models.pet_reference import PetBreed, PetSpecies
from app.models.user import User
from app.services.reference_service import ReferenceService

router = APIRouter(prefix="/api/v1", tags=["pet-references"])
_service = ReferenceService()
StaffUser = Annotated[
    User,
    Depends(require_roles(UserRole.ADMIN.value, UserRole.ATTENDANT.value)),
]
Pagination = Annotated[PaginationParams, Depends(pagination_params)]


@router.get("/pet-species", response_model=SpeciesListResponse)
def list_pet_species(
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
    pagination: Pagination,
    include_inactive: bool = False,
) -> dict[str, object]:
    items, total = _service.list_pet_species(
        db,
        current_user.tenant_id,
        include_inactive=include_inactive,
        role=current_user.role,
        limit=pagination.limit,
        offset=pagination.offset,
    )
    return {
        "items": items,
        "total": total,
        "limit": pagination.limit,
        "offset": pagination.offset,
    }


@router.post("/pet-species", response_model=SpeciesResponse, status_code=201)
def create_pet_species(
    payload: SpeciesCreateRequest,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> PetSpecies:
    return _service.create_pet_species(db, current_user.tenant_id, payload.name)


@router.get("/pet-species/{species_id}", response_model=SpeciesResponse)
def get_pet_species(
    species_id: UUID,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> PetSpecies:
    return _service.get_pet_species(db, current_user.tenant_id, species_id)


@router.patch("/pet-species/{species_id}", response_model=SpeciesResponse)
def update_pet_species(
    species_id: UUID,
    payload: SpeciesUpdateRequest,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> PetSpecies:
    return _service.update_pet_species(db, current_user.tenant_id, species_id, payload.name)


@router.delete("/pet-species/{species_id}", status_code=204)
def delete_pet_species(
    species_id: UUID,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    _service.delete_pet_species(db, current_user.tenant_id, species_id)


@router.post("/pet-species/{species_id}/deactivate", response_model=SpeciesResponse)
def deactivate_pet_species(
    species_id: UUID,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> PetSpecies:
    return _service.deactivate_pet_species(db, current_user.tenant_id, species_id)


@router.post("/pet-species/{species_id}/reactivate", response_model=SpeciesResponse)
def reactivate_pet_species(
    species_id: UUID,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> PetSpecies:
    return _service.reactivate_pet_species(db, current_user.tenant_id, species_id)


@router.get("/pet-breeds", response_model=BreedListResponse)
def list_pet_breeds(
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
    pagination: Pagination,
    species_id: UUID | None = None,
    include_inactive: bool = False,
) -> dict[str, object]:
    items, total = _service.list_pet_breeds(
        db,
        current_user.tenant_id,
        species_id=species_id,
        include_inactive=include_inactive,
        role=current_user.role,
        limit=pagination.limit,
        offset=pagination.offset,
    )
    return {
        "items": items,
        "total": total,
        "limit": pagination.limit,
        "offset": pagination.offset,
    }


@router.post("/pet-breeds", response_model=BreedResponse, status_code=201)
def create_pet_breed(
    payload: BreedCreateRequest,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> PetBreed:
    return _service.create_pet_breed(
        db, current_user.tenant_id, payload.species_id, payload.name
    )


@router.get("/pet-breeds/{breed_id}", response_model=BreedResponse)
def get_pet_breed(
    breed_id: UUID,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> PetBreed:
    return _service.get_pet_breed(db, current_user.tenant_id, breed_id)


@router.patch("/pet-breeds/{breed_id}", response_model=BreedResponse)
def update_pet_breed(
    breed_id: UUID,
    payload: BreedUpdateRequest,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> PetBreed:
    return _service.update_pet_breed(
        db,
        current_user.tenant_id,
        breed_id,
        payload.name,
        species_id=payload.species_id,
    )


@router.delete("/pet-breeds/{breed_id}", status_code=204)
def delete_pet_breed(
    breed_id: UUID,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    _service.delete_pet_breed(db, current_user.tenant_id, breed_id)


@router.post("/pet-breeds/{breed_id}/deactivate", response_model=BreedResponse)
def deactivate_pet_breed(
    breed_id: UUID,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> PetBreed:
    return _service.deactivate_pet_breed(db, current_user.tenant_id, breed_id)


@router.post("/pet-breeds/{breed_id}/reactivate", response_model=BreedResponse)
def reactivate_pet_breed(
    breed_id: UUID,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> PetBreed:
    return _service.reactivate_pet_breed(db, current_user.tenant_id, breed_id)
