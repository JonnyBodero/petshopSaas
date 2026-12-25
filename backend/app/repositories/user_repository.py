import uuid

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.core.time import utc_now
from app.models.user import User
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    model = User

    def create(
        self,
        *,
        name: str,
        email: str,
        password_hash: str,
        role: str,
        is_active: bool = True,
        must_change_password: bool = False,
    ) -> User:
        user = User(
            id=uuid.uuid4(),
            tenant_id=self.tenant_id,
            name=name,
            email=email,
            password_hash=password_hash,
            role=role,
            is_active=is_active,
            must_change_password=must_change_password,
        )
        self.db.add(user)
        self.db.flush()
        return user

    def list_users(
        self,
        *,
        include_inactive: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[User], int]:
        statement = self._tenant_query()
        if not include_inactive:
            statement = statement.where(User.is_active.is_(True))
        total = int(self.db.scalar(select(func.count()).select_from(statement.subquery())) or 0)
        page = statement.order_by(User.created_at.asc(), User.id.asc()).limit(limit).offset(offset)
        return list(self.db.scalars(page).all()), total

    def update(
        self,
        user: User,
        *,
        name: str | None = None,
        role: str | None = None,
        is_active: bool | None = None,
        password_hash: str | None = None,
        must_change_password: bool | None = None,
    ) -> User:
        if user.tenant_id != self.tenant_id:
            raise ValueError("Usuário fora do tenant informado.")
        if name is not None:
            user.name = name
        if role is not None:
            user.role = role
        if is_active is not None:
            user.is_active = is_active
        if password_hash is not None:
            user.password_hash = password_hash
        if must_change_password is not None:
            user.must_change_password = must_change_password
        user.updated_at = utc_now()
        self.db.flush()
        return user

    def count_active_admins(self) -> int:
        statement = (
            select(func.count())
            .select_from(User)
            .where(
                User.tenant_id == self.tenant_id,
                User.role == "admin",
                User.is_active.is_(True),
            )
        )
        return int(self.db.scalar(statement) or 0)

    @staticmethod
    def get_by_email_for_login(db: Session, email: str) -> User | None:
        normalized = email.strip().lower()
        return db.scalars(select(User).where(User.email == normalized)).first()

    @staticmethod
    def email_exists_global(db: Session, email: str) -> bool:
        normalized = email.strip().lower()
        result = db.scalar(select(exists().where(User.email == normalized)))
        return bool(result)
