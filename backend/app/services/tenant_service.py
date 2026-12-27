import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.schemas.tenant import TenantRegisterRequest, TenantUpdateRequest
from app.core.errors import (
    EMAIL_ALREADY_REGISTERED,
    AppError,
    not_found,
)
from app.core.security import hash_password
from app.core.time import validate_timezone
from app.models.enums import UserRole
from app.models.product_reference import DEFAULT_PRODUCT_UNITS
from app.models.tenant import Tenant
from app.models.user import User
from app.repositories.reference_repository import ProductUnitRepository
from app.repositories.tenant_repository import TenantRepository
from app.repositories.user_repository import UserRepository


class TenantService:
    def register(self, db: Session, payload: TenantRegisterRequest) -> tuple[Tenant, User]:
        validate_timezone(payload.timezone)
        if UserRepository.email_exists_global(db, payload.admin_email):
            raise AppError(
                409,
                EMAIL_ALREADY_REGISTERED,
                "E-mail já cadastrado.",
            )

        tenant_id = uuid.uuid4()
        tenant_repo = TenantRepository(db, tenant_id)
        user_repo = UserRepository(db, tenant_id)
        password_hash = hash_password(payload.admin_password)
        try:
            tenant = tenant_repo.create(
                name=payload.tenant_name,
                timezone=payload.timezone,
                tenant_id=tenant_id,
            )
            unit_repo = ProductUnitRepository(db, tenant_id)
            for unit_name in DEFAULT_PRODUCT_UNITS:
                unit_repo.create_named(unit_name)
            admin = user_repo.create(
                name=payload.admin_name,
                email=payload.admin_email,
                password_hash=password_hash,
                role=UserRole.ADMIN.value,
                is_active=True,
                must_change_password=False,
            )
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            if UserRepository.email_exists_global(db, payload.admin_email):
                raise AppError(
                    409,
                    EMAIL_ALREADY_REGISTERED,
                    "E-mail já cadastrado.",
                ) from exc
            raise AppError(
                409,
                "CONFLICT",
                "Não foi possível concluir o cadastro.",
            ) from exc
        except Exception:
            db.rollback()
            raise
        return tenant, admin

    def get_tenant(self, db: Session, tenant_id: uuid.UUID) -> Tenant:
        tenant = TenantRepository(db, tenant_id).get_by_id()
        if tenant is None:
            raise not_found()
        return tenant

    def update_tenant(
        self, db: Session, tenant_id: uuid.UUID, payload: TenantUpdateRequest
    ) -> Tenant:
        repo = TenantRepository(db, tenant_id)
        try:
            tenant = repo.get_by_id()
            if tenant is None:
                raise not_found()
            if payload.timezone is not None:
                validate_timezone(payload.timezone)
            repo.update(tenant, name=payload.name, timezone=payload.timezone)
            db.commit()
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return tenant
