import os
import uuid
from collections.abc import Callable, Generator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command

BACKEND_DIR = Path(__file__).resolve().parents[1]

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://petshop:petshop@localhost:5432/petshop_test",
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["TEST_DATABASE_URL"] = TEST_DATABASE_URL
os.environ.setdefault(
    "JWT_SECRET",
    "pytest-secret-key-with-more-than-32-bytes-for-tests",
)
os.environ.setdefault("JWT_TTL_MINUTES", "60")

from app.core.config import Settings, get_settings  # noqa: E402
from app.core.database import create_db_engine, get_db  # noqa: E402
from app.core.security import create_access_token, hash_password  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Tenant, User  # noqa: E402

SEED_PASSWORD = "SenhaForte123!"

ALL_TABLES = (
    "financial_entries, stock_movements, sale_items, sales, appointments, "
    "products, services, pets, tutors, users, tenants, "
    "pet_breeds, pet_species, product_names, product_categories, product_units, "
    "expense_descriptions, expense_categories"
)


@dataclass(frozen=True)
class SeedTenant:
    id: uuid.UUID
    name: str
    timezone: str


@dataclass(frozen=True)
class SeedUser:
    id: uuid.UUID
    tenant_id: uuid.UUID
    name: str
    email: str
    role: str


@dataclass(frozen=True)
class SeedData:
    password: str
    tenants: dict[str, SeedTenant]
    users: dict[str, SeedUser]


@pytest.fixture(scope="session")
def test_engine() -> Generator[Engine, None, None]:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.set_main_option("prepend_sys_path", str(BACKEND_DIR))
    command.upgrade(config, "head")

    engine = create_db_engine(TEST_DATABASE_URL)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture(scope="session")
def session_factory(test_engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(
        bind=test_engine,
        autoflush=False,
        expire_on_commit=False,
        class_=Session,
    )


@pytest.fixture(scope="session")
def settings() -> Settings:
    return get_settings()


@pytest.fixture(scope="session")
def seed_password_hash() -> str:
    return hash_password(SEED_PASSWORD)


def _truncate_all(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE TABLE {ALL_TABLES} RESTART IDENTITY CASCADE"))


@pytest.fixture
def seed(
    test_engine: Engine,
    session_factory: sessionmaker[Session],
    seed_password_hash: str,
) -> SeedData:
    _truncate_all(test_engine)

    tenant_specs = {
        "a": ("Petshop Alfa", "America/Sao_Paulo"),
        "b": ("Petshop Beta", "America/Manaus"),
    }
    roles = (
        ("admin", "Admin"),
        ("attendant", "Atendente"),
        ("professional", "Profissional"),
    )
    tenants: dict[str, SeedTenant] = {}
    users: dict[str, SeedUser] = {}

    with session_factory() as db:
        for tenant_key, (tenant_name, timezone_name) in tenant_specs.items():
            tenant = Tenant(
                id=uuid.uuid4(),
                name=tenant_name,
                timezone=timezone_name,
            )
            db.add(tenant)
            db.flush()
            tenants[tenant_key] = SeedTenant(
                id=tenant.id,
                name=tenant.name,
                timezone=tenant.timezone,
            )
            for role, role_label in roles:
                user = User(
                    id=uuid.uuid4(),
                    tenant_id=tenant.id,
                    name=f"{role_label} {tenant_key.upper()}",
                    email=f"{role}.{tenant_key}@example.com",
                    password_hash=seed_password_hash,
                    role=role,
                    is_active=True,
                    must_change_password=False,
                )
                db.add(user)
                db.flush()
                users[f"{tenant_key}_{role}"] = SeedUser(
                    id=user.id,
                    tenant_id=user.tenant_id,
                    name=user.name,
                    email=user.email,
                    role=user.role,
                )
        db.commit()

    return SeedData(password=SEED_PASSWORD, tenants=tenants, users=users)


@pytest.fixture
def db_session(
    seed: SeedData,
    session_factory: sessionmaker[Session],
) -> Generator[Session, None, None]:
    _ = seed
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(
    seed: SeedData,
    session_factory: sessionmaker[Session],
) -> Generator[TestClient, None, None]:
    _ = seed

    def override_get_db() -> Generator[Session, None, None]:
        db = session_factory()
        try:
            yield db
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def token_for(
    settings: Settings,
) -> Callable[[SeedUser | User | dict[str, Any]], str]:
    def _token(user: SeedUser | User | dict[str, Any]) -> str:
        if isinstance(user, dict):
            user_id = str(user["id"])
            tenant_id = str(user["tenant_id"])
            role = str(user["role"])
        else:
            user_id = str(user.id)
            tenant_id = str(user.tenant_id)
            role = str(user.role)
        return create_access_token(
            subject=user_id,
            tenant_id=tenant_id,
            role=role,
            secret=settings.jwt_secret,
            ttl_minutes=settings.jwt_ttl_minutes,
        )

    return _token


@pytest.fixture
def auth_headers(
    token_for: Callable[[SeedUser | User | dict[str, Any]], str],
) -> Callable[[SeedUser | User | dict[str, Any]], dict[str, str]]:
    def _headers(user: SeedUser | User | dict[str, Any]) -> dict[str, str]:
        return {"Authorization": f"Bearer {token_for(user)}"}

    return _headers
