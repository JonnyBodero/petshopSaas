import json
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.schemas.sale import SaleCreateRequest, SaleResponse
from app.core.database import get_db
from app.core.dependencies import require_roles
from app.core.errors import BAD_REQUEST, AppError, validation_error
from app.models.enums import UserRole
from app.models.user import User
from app.services.sale_service import SaleService

router = APIRouter(prefix="/api/v1/sales", tags=["sales"])
_sale_service = SaleService()
StaffUser = Annotated[
    User,
    Depends(require_roles(UserRole.ADMIN.value, UserRole.ATTENDANT.value)),
]
AdminUser = Annotated[User, Depends(require_roles(UserRole.ADMIN.value))]


async def _reject_cancel_request_extras(request: Request) -> None:
    if request.query_params:
        raise validation_error("Cancelamento não aceita parâmetros adicionais.")
    raw_body = await request.body()
    if not raw_body:
        return
    try:
        json.loads(raw_body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise AppError(400, BAD_REQUEST, "Requisição malformada.") from None
    raise validation_error("Cancelamento não aceita corpo na requisição.")


@router.post("", response_model=SaleResponse, status_code=201)
def create_sale(
    payload: SaleCreateRequest,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> SaleResponse:
    return _sale_service.create_sale(db, current_user.tenant_id, payload, current_user)


@router.get("/{sale_id}", response_model=SaleResponse)
def get_sale(
    sale_id: UUID,
    current_user: StaffUser,
    db: Annotated[Session, Depends(get_db)],
) -> SaleResponse:
    return _sale_service.get_sale(db, current_user.tenant_id, sale_id)


@router.post("/{sale_id}/cancel", response_model=SaleResponse)
def cancel_sale(
    sale_id: UUID,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
    _reject_extras: Annotated[None, Depends(_reject_cancel_request_extras)],
) -> SaleResponse:
    return _sale_service.cancel_sale(db, current_user.tenant_id, sale_id, current_user)
