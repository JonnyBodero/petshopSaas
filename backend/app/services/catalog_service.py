import uuid

from sqlalchemy.orm import Session

from app.api.schemas.service import ServiceCreateRequest, ServiceUpdateRequest
from app.core.errors import FORBIDDEN, INACTIVE_REFERENCE, AppError, not_found
from app.models.enums import UserRole
from app.models.service import Service
from app.repositories.service_repository import ServiceRepository

_FORBIDDEN_MESSAGE = "Você não tem permissão para esta operação."


class CatalogService:
    def create_service(
        self, db: Session, tenant_id: uuid.UUID, payload: ServiceCreateRequest
    ) -> Service:
        repo = ServiceRepository(db, tenant_id)
        try:
            service = repo.create(
                name=payload.name,
                estimated_duration_minutes=payload.estimated_duration_minutes,
                price_small=payload.price_small,
                price_medium=payload.price_medium,
                price_large=payload.price_large,
            )
            db.commit()
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return service

    def list_services(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        *,
        include_inactive: bool,
        limit: int,
        offset: int,
        role: str | None = None,
    ) -> tuple[list[Service], int]:
        if include_inactive and role != UserRole.ADMIN.value:
            raise AppError(403, FORBIDDEN, _FORBIDDEN_MESSAGE)
        return ServiceRepository(db, tenant_id).list_services(
            include_inactive=include_inactive,
            limit=limit,
            offset=offset,
        )

    def get_service(self, db: Session, tenant_id: uuid.UUID, service_id: uuid.UUID) -> Service:
        return ServiceRepository(db, tenant_id).require_by_id(service_id)

    def update_service(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        service_id: uuid.UUID,
        payload: ServiceUpdateRequest,
    ) -> Service:
        repo = ServiceRepository(db, tenant_id)
        try:
            service = repo.get_by_id(service_id)
            if service is None:
                raise not_found()
            changes = payload.model_dump(exclude_unset=True)
            if changes:
                repo.update(service, changes=changes)
            db.commit()
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return service

    def deactivate_service(
        self, db: Session, tenant_id: uuid.UUID, service_id: uuid.UUID
    ) -> Service:
        repo = ServiceRepository(db, tenant_id)
        try:
            service = repo.require_by_id(service_id)
            repo.deactivate(service)
            db.commit()
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return service

    def reactivate_service(
        self, db: Session, tenant_id: uuid.UUID, service_id: uuid.UUID
    ) -> Service:
        repo = ServiceRepository(db, tenant_id)
        try:
            service = repo.require_by_id(service_id)
            repo.reactivate(service)
            db.commit()
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return service

    def require_active_service_for_booking(
        self, db: Session, tenant_id: uuid.UUID, service_id: uuid.UUID
    ) -> Service:
        service = ServiceRepository(db, tenant_id).get_by_id(service_id)
        if service is None:
            raise not_found()
        if not service.is_active:
            raise AppError(
                422,
                INACTIVE_REFERENCE,
                "Serviço inativo não pode ser usado em novos agendamentos.",
            )
        return service
