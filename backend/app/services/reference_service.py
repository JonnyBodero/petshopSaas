import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import (
    FORBIDDEN,
    REFERENCE_ALREADY_EXISTS,
    REFERENCE_IN_USE,
    AppError,
    not_found,
    validation_error,
)
from app.core.time import utc_now
from app.models.enums import UserRole
from app.models.expense_reference import ExpenseCategory, ExpenseDescription
from app.models.pet_reference import PetBreed, PetSpecies
from app.models.product_reference import ProductCategory, ProductName, ProductUnit
from app.repositories.reference_repository import (
    ExpenseCategoryRepository,
    ExpenseDescriptionRepository,
    PetBreedRepository,
    PetSpeciesRepository,
    ProductCategoryRepository,
    ProductNameRepository,
    ProductUnitRepository,
)

_FORBIDDEN_MESSAGE = "Você não tem permissão para esta operação."


class ReferenceService:
    def _list(
        self,
        repo,
        *,
        include_inactive: bool,
        role: str,
        limit: int,
        offset: int,
        species_id: uuid.UUID | None = None,
    ):
        if include_inactive and role != UserRole.ADMIN.value:
            raise AppError(403, FORBIDDEN, _FORBIDDEN_MESSAGE)
        if species_id is not None:
            return repo.list_items(
                species_id=species_id,
                include_inactive=include_inactive,
                limit=limit,
                offset=offset,
            )
        return repo.list_items(
            include_inactive=include_inactive,
            limit=limit,
            offset=offset,
        )

    def _create(self, db: Session, repo, name: str, message: str, **extra: object):
        try:
            if repo.find_by_name(name, **extra):
                raise AppError(409, REFERENCE_ALREADY_EXISTS, message)
            instance = repo.create_named(name, **extra)
            db.commit()
        except AppError:
            db.rollback()
            raise
        except IntegrityError as exc:
            db.rollback()
            raise AppError(409, REFERENCE_ALREADY_EXISTS, message) from exc
        except Exception:
            db.rollback()
            raise
        return instance

    def _update(self, db: Session, repo, item_id: uuid.UUID, name: str, message: str):
        try:
            instance = repo.get_by_id(item_id)
            if instance is None:
                raise not_found()
            existing = repo.find_by_name(name)
            if existing is not None and existing.id != item_id:
                raise AppError(409, REFERENCE_ALREADY_EXISTS, message)
            repo.update_name(instance, name)
            db.commit()
        except AppError:
            db.rollback()
            raise
        except IntegrityError as exc:
            db.rollback()
            raise AppError(409, REFERENCE_ALREADY_EXISTS, message) from exc
        except Exception:
            db.rollback()
            raise
        return instance

    def _set_active(self, db: Session, repo, item_id: uuid.UUID, active: bool):
        try:
            instance = repo.require_by_id(item_id)
            repo.set_active(instance, active)
            db.commit()
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return instance

    def _delete(self, db: Session, repo, item_id: uuid.UUID):
        try:
            instance = repo.get_by_id(item_id)
            if instance is None:
                raise not_found()
            repo.delete(instance)
            db.commit()
        except AppError:
            db.rollback()
            raise
        except IntegrityError as exc:
            db.rollback()
            raise AppError(
                409,
                REFERENCE_IN_USE,
                "Registro auxiliar em uso e não pode ser excluído.",
            ) from exc
        except Exception:
            db.rollback()
            raise

    # Produtos: nomes
    def get_product_name(
        self, db: Session, tenant_id: uuid.UUID, name_id: uuid.UUID
    ) -> ProductName:
        return ProductNameRepository(db, tenant_id).require_by_id(name_id)

    def list_product_names(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        *,
        include_inactive: bool,
        role: str,
        limit: int,
        offset: int,
    ):
        return self._list(
            ProductNameRepository(db, tenant_id),
            include_inactive=include_inactive,
            role=role,
            limit=limit,
            offset=offset,
        )

    def create_product_name(self, db: Session, tenant_id: uuid.UUID, name: str) -> ProductName:
        return self._create(
            db,
            ProductNameRepository(db, tenant_id),
            name,
            "Nome de produto já cadastrado.",
        )

    def update_product_name(
        self, db: Session, tenant_id: uuid.UUID, name_id: uuid.UUID, name: str
    ) -> ProductName:
        return self._update(
            db,
            ProductNameRepository(db, tenant_id),
            name_id,
            name,
            "Nome de produto já cadastrado.",
        )

    def deactivate_product_name(
        self, db: Session, tenant_id: uuid.UUID, name_id: uuid.UUID
    ) -> ProductName:
        return self._set_active(db, ProductNameRepository(db, tenant_id), name_id, False)

    def reactivate_product_name(
        self, db: Session, tenant_id: uuid.UUID, name_id: uuid.UUID
    ) -> ProductName:
        return self._set_active(db, ProductNameRepository(db, tenant_id), name_id, True)

    def delete_product_name(self, db: Session, tenant_id: uuid.UUID, name_id: uuid.UUID) -> None:
        self._delete(db, ProductNameRepository(db, tenant_id), name_id)

    # Produtos: categorias
    def get_product_category(
        self, db: Session, tenant_id: uuid.UUID, category_id: uuid.UUID
    ) -> ProductCategory:
        return ProductCategoryRepository(db, tenant_id).require_by_id(category_id)

    def list_product_categories(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        *,
        include_inactive: bool,
        role: str,
        limit: int,
        offset: int,
    ):
        return self._list(
            ProductCategoryRepository(db, tenant_id),
            include_inactive=include_inactive,
            role=role,
            limit=limit,
            offset=offset,
        )

    def create_product_category(
        self, db: Session, tenant_id: uuid.UUID, name: str
    ) -> ProductCategory:
        return self._create(
            db,
            ProductCategoryRepository(db, tenant_id),
            name,
            "Categoria já cadastrada.",
        )

    def update_product_category(
        self, db: Session, tenant_id: uuid.UUID, category_id: uuid.UUID, name: str
    ) -> ProductCategory:
        return self._update(
            db,
            ProductCategoryRepository(db, tenant_id),
            category_id,
            name,
            "Categoria já cadastrada.",
        )

    def deactivate_product_category(
        self, db: Session, tenant_id: uuid.UUID, category_id: uuid.UUID
    ) -> ProductCategory:
        return self._set_active(
            db, ProductCategoryRepository(db, tenant_id), category_id, False
        )

    def reactivate_product_category(
        self, db: Session, tenant_id: uuid.UUID, category_id: uuid.UUID
    ) -> ProductCategory:
        return self._set_active(
            db, ProductCategoryRepository(db, tenant_id), category_id, True
        )

    def delete_product_category(
        self, db: Session, tenant_id: uuid.UUID, category_id: uuid.UUID
    ) -> None:
        self._delete(db, ProductCategoryRepository(db, tenant_id), category_id)

    # Produtos: unidades
    def get_product_unit(
        self, db: Session, tenant_id: uuid.UUID, unit_id: uuid.UUID
    ) -> ProductUnit:
        return ProductUnitRepository(db, tenant_id).require_by_id(unit_id)

    def list_product_units(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        *,
        include_inactive: bool,
        role: str,
        limit: int,
        offset: int,
    ):
        return self._list(
            ProductUnitRepository(db, tenant_id),
            include_inactive=include_inactive,
            role=role,
            limit=limit,
            offset=offset,
        )

    def create_product_unit(self, db: Session, tenant_id: uuid.UUID, name: str) -> ProductUnit:
        return self._create(
            db,
            ProductUnitRepository(db, tenant_id),
            name,
            "Unidade já cadastrada.",
        )

    def update_product_unit(
        self, db: Session, tenant_id: uuid.UUID, unit_id: uuid.UUID, name: str
    ) -> ProductUnit:
        return self._update(
            db,
            ProductUnitRepository(db, tenant_id),
            unit_id,
            name,
            "Unidade já cadastrada.",
        )

    def deactivate_product_unit(
        self, db: Session, tenant_id: uuid.UUID, unit_id: uuid.UUID
    ) -> ProductUnit:
        return self._set_active(db, ProductUnitRepository(db, tenant_id), unit_id, False)

    def reactivate_product_unit(
        self, db: Session, tenant_id: uuid.UUID, unit_id: uuid.UUID
    ) -> ProductUnit:
        return self._set_active(db, ProductUnitRepository(db, tenant_id), unit_id, True)

    def delete_product_unit(
        self, db: Session, tenant_id: uuid.UUID, unit_id: uuid.UUID
    ) -> None:
        self._delete(db, ProductUnitRepository(db, tenant_id), unit_id)

    # Pets: espécies
    def get_pet_species(
        self, db: Session, tenant_id: uuid.UUID, species_id: uuid.UUID
    ) -> PetSpecies:
        return PetSpeciesRepository(db, tenant_id).require_by_id(species_id)

    def list_pet_species(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        *,
        include_inactive: bool,
        role: str,
        limit: int,
        offset: int,
    ):
        return self._list(
            PetSpeciesRepository(db, tenant_id),
            include_inactive=include_inactive,
            role=role,
            limit=limit,
            offset=offset,
        )

    def create_pet_species(self, db: Session, tenant_id: uuid.UUID, name: str) -> PetSpecies:
        return self._create(
            db,
            PetSpeciesRepository(db, tenant_id),
            name,
            "Espécie já cadastrada.",
        )

    def update_pet_species(
        self, db: Session, tenant_id: uuid.UUID, species_id: uuid.UUID, name: str
    ) -> PetSpecies:
        return self._update(
            db,
            PetSpeciesRepository(db, tenant_id),
            species_id,
            name,
            "Espécie já cadastrada.",
        )

    def deactivate_pet_species(
        self, db: Session, tenant_id: uuid.UUID, species_id: uuid.UUID
    ) -> PetSpecies:
        return self._set_active(db, PetSpeciesRepository(db, tenant_id), species_id, False)

    def reactivate_pet_species(
        self, db: Session, tenant_id: uuid.UUID, species_id: uuid.UUID
    ) -> PetSpecies:
        return self._set_active(db, PetSpeciesRepository(db, tenant_id), species_id, True)

    def delete_pet_species(
        self, db: Session, tenant_id: uuid.UUID, species_id: uuid.UUID
    ) -> None:
        self._delete(db, PetSpeciesRepository(db, tenant_id), species_id)

    # Pets: raças
    def get_pet_breed(
        self, db: Session, tenant_id: uuid.UUID, breed_id: uuid.UUID
    ) -> PetBreed:
        return PetBreedRepository(db, tenant_id).require_by_id(breed_id)

    def list_pet_breeds(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        *,
        species_id: uuid.UUID | None,
        include_inactive: bool,
        role: str,
        limit: int,
        offset: int,
    ):
        if species_id is not None:
            species = PetSpeciesRepository(db, tenant_id).get_by_id(species_id)
            if species is None:
                raise not_found()
        return self._list(
            PetBreedRepository(db, tenant_id),
            include_inactive=include_inactive,
            role=role,
            limit=limit,
            offset=offset,
            species_id=species_id,
        )

    def create_pet_breed(
        self, db: Session, tenant_id: uuid.UUID, species_id: uuid.UUID, name: str
    ) -> PetBreed:
        species = PetSpeciesRepository(db, tenant_id).get_by_id(species_id)
        if species is None:
            raise not_found()
        if not species.is_active:
            raise validation_error("Espécie inativa não pode receber novas raças.")
        return self._create(
            db,
            PetBreedRepository(db, tenant_id),
            name,
            "Raça já cadastrada para esta espécie.",
            species_id=species_id,
        )

    def update_pet_breed(
        self, db: Session, tenant_id: uuid.UUID, breed_id: uuid.UUID, name: str,
        species_id: uuid.UUID | None = None,
    ) -> PetBreed:
        repo = PetBreedRepository(db, tenant_id)
        try:
            breed = repo.get_by_id(breed_id)
            if breed is None:
                raise not_found()
            target_species_id = breed.species_id
            if species_id is not None and species_id != breed.species_id:
                species = PetSpeciesRepository(db, tenant_id).get_by_id(species_id)
                if species is None:
                    raise not_found()
                if not species.is_active:
                    raise validation_error("Espécie inativa não pode receber raças.")
                target_species_id = species_id
            existing = repo.find_by_name(name, species_id=target_species_id)
            if existing is not None and existing.id != breed_id:
                raise AppError(
                    409, REFERENCE_ALREADY_EXISTS, "Raça já cadastrada para esta espécie."
                )
            breed.name = name.strip()
            breed.species_id = target_species_id
            breed.updated_at = utc_now()
            db.flush()
            db.commit()
        except AppError:
            db.rollback()
            raise
        except IntegrityError as exc:
            db.rollback()
            raise AppError(
                409, REFERENCE_ALREADY_EXISTS, "Raça já cadastrada para esta espécie."
            ) from exc
        except Exception:
            db.rollback()
            raise
        return breed

    def deactivate_pet_breed(
        self, db: Session, tenant_id: uuid.UUID, breed_id: uuid.UUID
    ) -> PetBreed:
        return self._set_active(db, PetBreedRepository(db, tenant_id), breed_id, False)

    def reactivate_pet_breed(
        self, db: Session, tenant_id: uuid.UUID, breed_id: uuid.UUID
    ) -> PetBreed:
        return self._set_active(db, PetBreedRepository(db, tenant_id), breed_id, True)

    def delete_pet_breed(
        self, db: Session, tenant_id: uuid.UUID, breed_id: uuid.UUID
    ) -> None:
        self._delete(db, PetBreedRepository(db, tenant_id), breed_id)

    # Financeiro: descrições de despesa
    def get_expense_description(
        self, db: Session, tenant_id: uuid.UUID, description_id: uuid.UUID
    ) -> ExpenseDescription:
        return ExpenseDescriptionRepository(db, tenant_id).require_by_id(description_id)

    def list_expense_descriptions(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        *,
        include_inactive: bool,
        role: str,
        limit: int,
        offset: int,
    ):
        return self._list(
            ExpenseDescriptionRepository(db, tenant_id),
            include_inactive=include_inactive,
            role=role,
            limit=limit,
            offset=offset,
        )

    def create_expense_description(
        self, db: Session, tenant_id: uuid.UUID, name: str
    ) -> ExpenseDescription:
        return self._create(
            db,
            ExpenseDescriptionRepository(db, tenant_id),
            name,
            "Descrição de despesa já cadastrada.",
        )

    def update_expense_description(
        self, db: Session, tenant_id: uuid.UUID, description_id: uuid.UUID, name: str
    ) -> ExpenseDescription:
        return self._update(
            db,
            ExpenseDescriptionRepository(db, tenant_id),
            description_id,
            name,
            "Descrição de despesa já cadastrada.",
        )

    def deactivate_expense_description(
        self, db: Session, tenant_id: uuid.UUID, description_id: uuid.UUID
    ) -> ExpenseDescription:
        return self._set_active(
            db, ExpenseDescriptionRepository(db, tenant_id), description_id, False
        )

    def reactivate_expense_description(
        self, db: Session, tenant_id: uuid.UUID, description_id: uuid.UUID
    ) -> ExpenseDescription:
        return self._set_active(
            db, ExpenseDescriptionRepository(db, tenant_id), description_id, True
        )

    def delete_expense_description(
        self, db: Session, tenant_id: uuid.UUID, description_id: uuid.UUID
    ) -> None:
        self._delete(db, ExpenseDescriptionRepository(db, tenant_id), description_id)

    # Financeiro: categorias de despesa
    def get_expense_category(
        self, db: Session, tenant_id: uuid.UUID, category_id: uuid.UUID
    ) -> ExpenseCategory:
        return ExpenseCategoryRepository(db, tenant_id).require_by_id(category_id)

    def list_expense_categories(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        *,
        include_inactive: bool,
        role: str,
        limit: int,
        offset: int,
    ):
        return self._list(
            ExpenseCategoryRepository(db, tenant_id),
            include_inactive=include_inactive,
            role=role,
            limit=limit,
            offset=offset,
        )

    def create_expense_category(
        self, db: Session, tenant_id: uuid.UUID, name: str
    ) -> ExpenseCategory:
        return self._create(
            db,
            ExpenseCategoryRepository(db, tenant_id),
            name,
            "Categoria de despesa já cadastrada.",
        )

    def update_expense_category(
        self, db: Session, tenant_id: uuid.UUID, category_id: uuid.UUID, name: str
    ) -> ExpenseCategory:
        return self._update(
            db,
            ExpenseCategoryRepository(db, tenant_id),
            category_id,
            name,
            "Categoria de despesa já cadastrada.",
        )

    def deactivate_expense_category(
        self, db: Session, tenant_id: uuid.UUID, category_id: uuid.UUID
    ) -> ExpenseCategory:
        return self._set_active(
            db, ExpenseCategoryRepository(db, tenant_id), category_id, False
        )

    def reactivate_expense_category(
        self, db: Session, tenant_id: uuid.UUID, category_id: uuid.UUID
    ) -> ExpenseCategory:
        return self._set_active(
            db, ExpenseCategoryRepository(db, tenant_id), category_id, True
        )

    def delete_expense_category(
        self, db: Session, tenant_id: uuid.UUID, category_id: uuid.UUID
    ) -> None:
        self._delete(db, ExpenseCategoryRepository(db, tenant_id), category_id)
