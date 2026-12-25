from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.schemas.auth import ChangePasswordRequest, LoginRequest, TokenResponse
from app.api.schemas.user import UserResponse
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.dependencies import get_authenticated_user
from app.models.user import User
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
_service = AuthService()


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> TokenResponse:
    return _service.login(db, payload, settings)


@router.get("/me", response_model=UserResponse)
def get_me(
    current_user: Annotated[User, Depends(get_authenticated_user)],
) -> User:
    return current_user


@router.post("/change-password", status_code=204, response_class=Response)
def change_password(
    payload: ChangePasswordRequest,
    current_user: Annotated[User, Depends(get_authenticated_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    _service.change_password(db, current_user, payload)
    return Response(status_code=204)
