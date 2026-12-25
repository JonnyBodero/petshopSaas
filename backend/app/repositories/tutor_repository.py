import uuid
from collections.abc import Mapping

from sqlalchemy import func, or_, select

from app.core.time import utc_now
from app.models.tutor import Tutor
from app.repositories.base import BaseRepository
from app.repositories.history_repository import HistoryRecords, HistoryRepository

_EDITABLE_FIELDS = frozenset({"name", "phone", "email", "notes", "is_active"})


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class TutorRepository(BaseRepository[Tutor]):
    model = Tutor

    def create(
        self,
        *,
        name: str,
        phone: str | None,
        email: str | None,
        notes: str | None,
        is_active: bool = True,
    ) -> Tutor:
        tutor = Tutor(
            id=uuid.uuid4(),
            tenant_id=self.tenant_id,
            name=name,
            phone=phone,
            email=email,
            notes=notes,
            is_active=is_active,
        )
        self.db.add(tutor)
        self.db.flush()
        return tutor

    def list_tutors(
        self,
        *,
        q: str | None = None,
        include_inactive: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Tutor], int]:
        statement = self._tenant_query()
        if not include_inactive:
            statement = statement.where(Tutor.is_active.is_(True))

        term = q.strip() if q is not None else ""
        if term:
            pattern = f"%{_escape_like(term)}%"
            statement = statement.where(
                or_(
                    Tutor.name.ilike(pattern, escape="\\"),
                    Tutor.phone.ilike(pattern, escape="\\"),
                    Tutor.email.ilike(pattern, escape="\\"),
                )
            )

        total = int(self.db.scalar(select(func.count()).select_from(statement.subquery())) or 0)
        page = (
            statement.order_by(Tutor.created_at.asc(), Tutor.id.asc()).limit(limit).offset(offset)
        )
        return list(self.db.scalars(page).all()), total

    def update(self, tutor: Tutor, *, changes: Mapping[str, object]) -> Tutor:
        if tutor.tenant_id != self.tenant_id:
            raise ValueError("Tutor fora do tenant informado.")
        for field, value in changes.items():
            if field not in _EDITABLE_FIELDS:
                raise ValueError("Campo de tutor não editável.")
            setattr(tutor, field, value)
        tutor.updated_at = utc_now()
        self.db.flush()
        return tutor

    def set_active(self, tutor: Tutor, is_active: bool) -> Tutor:
        if tutor.tenant_id != self.tenant_id:
            raise ValueError("Tutor fora do tenant informado.")
        if tutor.is_active != is_active:
            tutor.is_active = is_active
            tutor.updated_at = utc_now()
            self.db.flush()
        return tutor

    def deactivate(self, tutor: Tutor) -> Tutor:
        return self.set_active(tutor, False)

    def reactivate(self, tutor: Tutor) -> Tutor:
        return self.set_active(tutor, True)

    def get_history(self, tutor_id: uuid.UUID) -> HistoryRecords:
        return HistoryRepository(self.db, self.tenant_id).for_tutor(tutor_id)
