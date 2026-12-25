from sqlalchemy.orm import Session

from app.api.schemas.auth import ChangePasswordRequest, LoginRequest, TokenResponse
from app.api.schemas.user import UserResponse
from app.core.config import Settings
from app.core.errors import (
    INVALID_CREDENTIALS,
    INVALID_TOKEN,
    AppError,
    validation_error,
)
from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.models.user import User
from app.repositories.user_repository import UserRepository


class AuthService:
    def login(self, db: Session, payload: LoginRequest, settings: Settings) -> TokenResponse:
        user = UserRepository.get_by_email_for_login(db, payload.email)
        credentials_valid = (
            user is not None
            and user.is_active
            and verify_password(payload.password, user.password_hash)
        )
        if not credentials_valid or user is None:
            raise AppError(
                401,
                INVALID_CREDENTIALS,
                "E-mail ou senha inválidos.",
            )

        access_token = create_access_token(
            subject=str(user.id),
            tenant_id=str(user.tenant_id),
            role=user.role,
            secret=settings.jwt_secret,
            ttl_minutes=settings.jwt_ttl_minutes,
        )
        return TokenResponse(
            access_token=access_token,
            token_type="bearer",
            expires_in=settings.jwt_ttl_minutes * 60,
            must_change_password=user.must_change_password,
            user=UserResponse.model_validate(user),
        )

    def change_password(
        self,
        db: Session,
        current_user: User,
        payload: ChangePasswordRequest,
    ) -> None:
        if not verify_password(payload.current_password, current_user.password_hash):
            raise validation_error(
                "Dados inválidos.",
                [{"field": "current_password", "message": "Senha atual incorreta."}],
            )
        if payload.new_password == payload.current_password:
            raise validation_error(
                "Dados inválidos.",
                [
                    {
                        "field": "new_password",
                        "message": "A nova senha deve ser diferente da senha atual.",
                    }
                ],
            )

        repo = UserRepository(db, current_user.tenant_id)
        try:
            user = repo.get_by_id(current_user.id)
            if user is None or not user.is_active:
                raise AppError(401, INVALID_TOKEN, "Token inválido ou expirado.")
            repo.update(
                user,
                password_hash=hash_password(payload.new_password),
                must_change_password=False,
            )
            db.commit()
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
