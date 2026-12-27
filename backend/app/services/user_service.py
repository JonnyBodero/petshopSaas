import uuid

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.schemas.user import UserCreateRequest, UserUpdateRequest
from app.core.errors import (
    EMAIL_ALREADY_REGISTERED,
    LAST_ADMIN_REQUIRED,
    PROFESSIONAL_HAS_OPEN_APPOINTMENTS,
    AppError,
    not_found,
)
from app.core.security import generate_temporary_password, hash_password
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.appointment_repository import AppointmentRepository
from app.repositories.tenant_repository import TenantRepository
from app.repositories.user_repository import UserRepository

_LAST_ADMIN_MESSAGE = "O tenant deve manter pelo menos um Admin ativo."
_PROFESSIONAL_OPEN_APPOINTMENTS_MESSAGE = (
    "Não é possível desativar o profissional enquanto houver agendamentos em aberto."
)


class UserService:
    def create_user(self, db: Session, tenant_id: uuid.UUID, payload: UserCreateRequest) -> User:
        if UserRepository.email_exists_global(db, payload.email):
            raise AppError(409, EMAIL_ALREADY_REGISTERED, "E-mail já cadastrado.")

        repo = UserRepository(db, tenant_id)
        try:
            user = repo.create(
                name=payload.name,
                email=payload.email,
                password_hash=hash_password(payload.password),
                role=payload.role.value,
                is_active=True,
                must_change_password=False,
            )
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            if UserRepository.email_exists_global(db, payload.email):
                raise AppError(409, EMAIL_ALREADY_REGISTERED, "E-mail já cadastrado.") from exc
            raise AppError(409, "CONFLICT", "Não foi possível criar o usuário.") from exc
        except Exception:
            db.rollback()
            raise
        return user

    def list_users(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        *,
        include_inactive: bool,
        limit: int,
        offset: int,
    ) -> tuple[list[User], int]:
        return UserRepository(db, tenant_id).list_users(
            include_inactive=include_inactive,
            limit=limit,
            offset=offset,
        )

    def get_user(self, db: Session, tenant_id: uuid.UUID, user_id: uuid.UUID) -> User:
        return UserRepository(db, tenant_id).require_by_id(user_id)

    def update_user(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        user_id: uuid.UUID,
        payload: UserUpdateRequest,
    ) -> User:
        tenant_repo = TenantRepository(db, tenant_id)
        repo = UserRepository(db, tenant_id)
        try:
            tenant_repo.lock()
            user = repo.get_by_id(user_id)
            if user is None:
                raise not_found()

            if payload.role is not None and payload.role.value != user.role:
                if (
                    user.role == UserRole.ADMIN.value
                    and user.is_active
                    and repo.count_active_admins() <= 1
                ):
                    raise AppError(409, LAST_ADMIN_REQUIRED, _LAST_ADMIN_MESSAGE)
                repo.update(user, role=payload.role.value)

            if payload.name is not None:
                repo.update(user, name=payload.name)

            db.commit()
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return user

    def deactivate_user(self, db: Session, tenant_id: uuid.UUID, user_id: uuid.UUID) -> User:
        tenant_repo = TenantRepository(db, tenant_id)
        repo = UserRepository(db, tenant_id)
        try:
            tenant_repo.lock()
            user = repo.get_by_id(user_id)
            if user is None:
                raise not_found()
            if (
                user.is_active
                and user.role == UserRole.ADMIN.value
                and repo.count_active_admins() <= 1
            ):
                raise AppError(409, LAST_ADMIN_REQUIRED, _LAST_ADMIN_MESSAGE)
            if (
                user.is_active
                and user.role == UserRole.PROFESSIONAL.value
                and AppointmentRepository(
                    db, tenant_id
                ).has_open_appointments_for_professional(user.id)
            ):
                raise AppError(
                    409,
                    PROFESSIONAL_HAS_OPEN_APPOINTMENTS,
                    _PROFESSIONAL_OPEN_APPOINTMENTS_MESSAGE,
                )
            if user.is_active:
                repo.update(user, is_active=False)
            db.commit()
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return user

    def reactivate_user(self, db: Session, tenant_id: uuid.UUID, user_id: uuid.UUID) -> User:
        repo = UserRepository(db, tenant_id)
        try:
            user = repo.get_by_id(user_id)
            if user is None:
                raise not_found()
            if not user.is_active:
                repo.update(user, is_active=True)
            db.commit()
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return user

    def guard_user_deletion(
        self, db: Session, tenant_id: uuid.UUID, user_id: uuid.UUID
    ) -> None:
        tenant_repo = TenantRepository(db, tenant_id)
        repo = UserRepository(db, tenant_id)
        try:
            tenant_repo.lock()
            user = repo.get_by_id(user_id)
            if user is None:
                raise not_found()
            if (
                user.is_active
                and user.role == UserRole.ADMIN.value
                and repo.count_active_admins() <= 1
            ):
                raise AppError(409, LAST_ADMIN_REQUIRED, _LAST_ADMIN_MESSAGE)
            raise HTTPException(status_code=405, detail="Método não permitido.")
        except AppError:
            db.rollback()
            raise
        except HTTPException:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise

    def reset_password(
        self, db: Session, tenant_id: uuid.UUID, user_id: uuid.UUID
    ) -> tuple[User, str]:
        repo = UserRepository(db, tenant_id)
        try:
            user = repo.get_by_id(user_id)
            if user is None:
                raise not_found()
            temporary_password = generate_temporary_password()
            repo.update(
                user,
                password_hash=hash_password(temporary_password),
                must_change_password=True,
            )
            db.commit()
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return user, temporary_password
