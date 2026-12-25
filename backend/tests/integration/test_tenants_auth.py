from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from sqlalchemy import func, select

from app.core.security import create_access_token
from app.models import Tenant, User

SEED_PASSWORD = "SenhaForte123!"


def _assert_error(
    response,
    status_code: int,
    code: str,
) -> dict:
    assert response.status_code == status_code, response.text
    body = response.json()
    assert body["code"] == code
    assert isinstance(body["message"], str) and body["message"]
    return body


def _register_payload(**overrides: object) -> dict:
    payload: dict[str, object] = {
        "tenant_name": "Petshop Gama",
        "timezone": "America/Sao_Paulo",
        "admin_name": "Carla Admin",
        "admin_email": "carla.admin@example.com",
        "admin_password": "SenhaForte123!",
    }
    payload.update(overrides)
    return payload


def test_health_endpoint_is_public(client) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_register_creates_tenant_and_admin_atomically(client, db_session) -> None:
    before_tenants = db_session.scalar(select(func.count()).select_from(Tenant))
    before_users = db_session.scalar(select(func.count()).select_from(User))

    response = client.post(
        "/api/v1/tenants/register",
        json={
            "tenant_name": "  Petshop Gama  ",
            "timezone": "America/Sao_Paulo",
            "admin_name": "  Carla Admin  ",
            "admin_email": "Carla.Admin@Example.COM",
            "admin_password": SEED_PASSWORD,
        },
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert set(body.keys()) == {"tenant", "admin"}
    tenant = body["tenant"]
    admin = body["admin"]
    assert tenant["name"] == "Petshop Gama"
    assert tenant["timezone"] == "America/Sao_Paulo"
    UUID(tenant["id"])
    assert admin["name"] == "Carla Admin"
    assert admin["email"] == "carla.admin@example.com"
    assert admin["role"] == "admin"
    assert admin["is_active"] is True
    assert admin["must_change_password"] is False
    UUID(admin["id"])
    assert "password" not in admin
    assert "password_hash" not in admin
    assert "argon2" not in response.text.lower()

    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(Tenant)) == before_tenants + 1
    assert db_session.scalar(select(func.count()).select_from(User)) == before_users + 1
    created = db_session.scalars(select(User).where(User.email == "carla.admin@example.com")).one()
    assert str(created.tenant_id) == tenant["id"]
    assert created.password_hash.startswith("$argon2id$")

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "CARLA.ADMIN@example.com", "password": SEED_PASSWORD},
    )
    assert login.status_code == 200, login.text
    assert login.json()["user"]["email"] == "carla.admin@example.com"


def test_register_default_timezone_and_invalid_input_creates_nothing(client, db_session) -> None:
    response = client.post(
        "/api/v1/tenants/register",
        json={
            "tenant_name": "Petshop Sem Timezone",
            "admin_name": "Admin Default",
            "admin_email": "admin.default@example.com",
            "admin_password": SEED_PASSWORD,
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["tenant"]["timezone"] == "America/Sao_Paulo"

    before_tenants = db_session.scalar(select(func.count()).select_from(Tenant))
    before_users = db_session.scalar(select(func.count()).select_from(User))

    invalid_timezone = client.post(
        "/api/v1/tenants/register",
        json=_register_payload(
            tenant_name="Petshop Fuso Ruim",
            admin_email="fuso.ruim@example.com",
            timezone="America/Invalid",
        ),
    )
    body = _assert_error(invalid_timezone, 422, "VALIDATION_ERROR")
    assert any(err["field"] == "timezone" for err in body["errors"])

    late_failure = client.post(
        "/api/v1/tenants/register",
        json=_register_payload(
            tenant_name="Petshop Parcial",
            admin_email="parcial@example.com",
            admin_password="curta",
        ),
    )
    body = _assert_error(late_failure, 422, "VALIDATION_ERROR")
    assert any(err["field"] == "admin_password" for err in body["errors"])

    missing_field = client.post(
        "/api/v1/tenants/register",
        json=_register_payload(
            tenant_name="Petshop Sem Admin",
            admin_email="sem.admin@example.com",
            admin_name="",
        ),
    )
    _assert_error(missing_field, 422, "VALIDATION_ERROR")

    extra_field = client.post(
        "/api/v1/tenants/register",
        json=_register_payload(
            tenant_name="Petshop Campo Extra",
            admin_email="extra@example.com",
            tenant_id="11111111-1111-1111-1111-111111111111",
        ),
    )
    body = _assert_error(extra_field, 422, "VALIDATION_ERROR")
    assert any(err["field"] == "tenant_id" for err in body["errors"])

    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(Tenant)) == before_tenants
    assert db_session.scalar(select(func.count()).select_from(User)) == before_users
    names = set(db_session.scalars(select(Tenant.name)).all())
    assert "Petshop Parcial" not in names
    assert "Petshop Fuso Ruim" not in names
    assert "Petshop Campo Extra" not in names


def test_register_rejects_duplicate_email_globally_without_partial_tenant(
    client, db_session
) -> None:
    before_tenants = db_session.scalar(select(func.count()).select_from(Tenant))

    duplicate_seed = client.post(
        "/api/v1/tenants/register",
        json=_register_payload(
            tenant_name="Petshop Duplicado",
            admin_email="ADMIN.A@EXAMPLE.COM",
        ),
    )
    _assert_error(duplicate_seed, 409, "EMAIL_ALREADY_REGISTERED")

    first = client.post(
        "/api/v1/tenants/register",
        json=_register_payload(
            tenant_name="Petshop Unico",
            admin_email="unico.admin@example.com",
        ),
    )
    assert first.status_code == 201, first.text

    second = client.post(
        "/api/v1/tenants/register",
        json=_register_payload(
            tenant_name="Petshop Duplicado Dois",
            admin_email="UNICO.ADMIN@example.com",
        ),
    )
    _assert_error(second, 409, "EMAIL_ALREADY_REGISTERED")

    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(Tenant)) == before_tenants + 1
    names = set(db_session.scalars(select(Tenant.name)).all())
    assert "Petshop Duplicado" not in names
    assert "Petshop Duplicado Dois" not in names
    assert "Petshop Unico" in names


def test_login_returns_jwt_with_required_claims(client, seed, settings) -> None:
    admin = seed.users["a_admin"]
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "ADMIN.A@EXAMPLE.COM", "password": seed.password},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == settings.jwt_ttl_minutes * 60
    assert body["must_change_password"] is False
    assert body["user"]["id"] == str(admin.id)
    assert body["user"]["name"] == admin.name
    assert body["user"]["email"] == admin.email
    assert body["user"]["role"] == "admin"
    assert body["user"]["is_active"] is True
    assert "password_hash" not in body["user"]
    assert "password" not in body["user"]
    assert "argon2" not in response.text.lower()

    claims = jwt.decode(body["access_token"], settings.jwt_secret, algorithms=["HS256"])
    assert claims["sub"] == str(admin.id)
    assert claims["tenant_id"] == str(admin.tenant_id)
    assert claims["role"] == "admin"
    assert isinstance(claims["iat"], int)
    assert isinstance(claims["exp"], int)
    assert claims["exp"] - claims["iat"] == settings.jwt_ttl_minutes * 60
    assert isinstance(claims["jti"], str) and claims["jti"]


def test_login_rejects_invalid_credentials_with_generic_message(client, seed, auth_headers) -> None:
    wrong_password = client.post(
        "/api/v1/auth/login",
        json={"email": seed.users["a_admin"].email, "password": "SenhaErrada123!"},
    )
    wrong_body = _assert_error(wrong_password, 401, "INVALID_CREDENTIALS")
    assert wrong_body["message"] == "E-mail ou senha inválidos."

    nonexistent = client.post(
        "/api/v1/auth/login",
        json={"email": "nao.existe@example.com", "password": SEED_PASSWORD},
    )
    nonexistent_body = _assert_error(nonexistent, 401, "INVALID_CREDENTIALS")
    assert nonexistent_body["message"] == wrong_body["message"]

    attendant = seed.users["a_attendant"]
    deactivate = client.post(
        f"/api/v1/users/{attendant.id}/deactivate",
        headers=auth_headers(seed.users["a_admin"]),
    )
    assert deactivate.status_code == 200, deactivate.text

    inactive = client.post(
        "/api/v1/auth/login",
        json={"email": attendant.email, "password": seed.password},
    )
    inactive_body = _assert_error(inactive, 401, "INVALID_CREDENTIALS")
    assert inactive_body["message"] == wrong_body["message"]


def test_login_and_register_validation_envelopes(client, seed) -> None:
    missing = client.post("/api/v1/auth/login", json={"email": "a@example.com"})
    body = _assert_error(missing, 422, "VALIDATION_ERROR")
    assert any(err["field"] == "password" for err in body["errors"])

    extra = client.post(
        "/api/v1/auth/login",
        json={
            "email": seed.users["a_admin"].email,
            "password": seed.password,
            "tenant_id": str(seed.tenants["a"].id),
        },
    )
    body = _assert_error(extra, 422, "VALIDATION_ERROR")
    assert any(err["field"] == "tenant_id" for err in body["errors"])

    malformed = client.post(
        "/api/v1/auth/login",
        content="{not-json",
        headers={"Content-Type": "application/json"},
    )
    _assert_error(malformed, 400, "BAD_REQUEST")


def test_auth_me_requires_valid_token(client, seed, auth_headers, settings) -> None:
    missing = client.get("/api/v1/auth/me")
    _assert_error(missing, 401, "AUTHENTICATION_REQUIRED")

    malformed_scheme = client.get("/api/v1/auth/me", headers={"Authorization": "Basic abc"})
    _assert_error(malformed_scheme, 401, "AUTHENTICATION_REQUIRED")

    malformed_token = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalido"})
    _assert_error(malformed_token, 401, "INVALID_TOKEN")

    valid_token = auth_headers(seed.users["a_professional"])["Authorization"]
    tampered = valid_token[:-1] + ("A" if valid_token[-1] != "A" else "B")
    tampered_response = client.get("/api/v1/auth/me", headers={"Authorization": tampered})
    _assert_error(tampered_response, 401, "INVALID_TOKEN")

    expired_token = create_access_token(
        subject=str(seed.users["a_admin"].id),
        tenant_id=str(seed.tenants["a"].id),
        role="admin",
        secret=settings.jwt_secret,
        ttl_minutes=60,
        now=datetime.now(UTC) - timedelta(hours=3),
    )
    expired = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    _assert_error(expired, 401, "INVALID_TOKEN")

    wrong_secret_token = create_access_token(
        subject=str(seed.users["a_admin"].id),
        tenant_id=str(seed.tenants["a"].id),
        role="admin",
        secret="another-secret-key-with-more-than-32-bytes-xyz",
        ttl_minutes=60,
    )
    wrong_secret = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {wrong_secret_token}"},
    )
    _assert_error(wrong_secret, 401, "INVALID_TOKEN")

    ok = client.get("/api/v1/auth/me", headers=auth_headers(seed.users["a_professional"]))
    assert ok.status_code == 200, ok.text
    assert ok.json()["email"] == "professional.a@example.com"
    assert "password_hash" not in ok.json()


def test_change_password_validates_and_updates_credentials(client, seed, auth_headers) -> None:
    attendant = seed.users["a_attendant"]
    headers = auth_headers(attendant)

    wrong_current = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "Errada123!", "new_password": "NovaSenha123!"},
    )
    body = _assert_error(wrong_current, 422, "VALIDATION_ERROR")
    assert any(err["field"] == "current_password" for err in body["errors"])

    token_still_valid = client.get("/api/v1/auth/me", headers=headers)
    assert token_still_valid.status_code == 200

    short_new = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": seed.password, "new_password": "curta"},
    )
    body = _assert_error(short_new, 422, "VALIDATION_ERROR")
    assert any(err["field"] == "new_password" for err in body["errors"])

    same_password = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={
            "current_password": seed.password,
            "new_password": seed.password,
        },
    )
    body = _assert_error(same_password, 422, "VALIDATION_ERROR")
    assert any(err["field"] == "new_password" for err in body["errors"])

    extra_field = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={
            "current_password": seed.password,
            "new_password": "NovaSenha123!",
            "tenant_id": str(seed.tenants["b"].id),
        },
    )
    _assert_error(extra_field, 422, "VALIDATION_ERROR")

    changed = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={
            "current_password": seed.password,
            "new_password": "NovaSenha123!",
        },
    )
    assert changed.status_code == 204, changed.text
    assert changed.content == b""

    old_login = client.post(
        "/api/v1/auth/login",
        json={"email": attendant.email, "password": seed.password},
    )
    _assert_error(old_login, 401, "INVALID_CREDENTIALS")

    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": attendant.email, "password": "NovaSenha123!"},
    )
    assert new_login.status_code == 200, new_login.text
    assert new_login.json()["must_change_password"] is False

    me_after_change = client.get("/api/v1/auth/me", headers=headers)
    assert me_after_change.status_code == 200
    assert me_after_change.json()["must_change_password"] is False


def test_tenant_config_is_admin_only_and_validates_timezone(
    client, seed, auth_headers, db_session
) -> None:
    admin = seed.users["a_admin"]
    admin_headers = auth_headers(admin)

    get_response = client.get("/api/v1/tenant", headers=admin_headers)
    assert get_response.status_code == 200, get_response.text
    tenant_body = get_response.json()
    assert tenant_body["id"] == str(seed.tenants["a"].id)
    assert tenant_body["name"] == seed.tenants["a"].name
    assert tenant_body["timezone"] == seed.tenants["a"].timezone
    assert set(tenant_body.keys()) == {"id", "name", "timezone"}

    patch_response = client.patch(
        "/api/v1/tenant",
        headers=admin_headers,
        json={"name": "Petshop Alfa Renomeado", "timezone": "America/Recife"},
    )
    assert patch_response.status_code == 200, patch_response.text
    patched = patch_response.json()
    assert patched["name"] == "Petshop Alfa Renomeado"
    assert patched["timezone"] == "America/Recife"

    db_session.expire_all()
    tenant_row = db_session.get(Tenant, seed.tenants["a"].id)
    assert tenant_row is not None
    assert tenant_row.name == "Petshop Alfa Renomeado"
    assert tenant_row.timezone == "America/Recife"

    invalid_timezone = client.patch(
        "/api/v1/tenant",
        headers=admin_headers,
        json={"timezone": "Invalid/Zone"},
    )
    body = _assert_error(invalid_timezone, 422, "VALIDATION_ERROR")
    assert any(err["field"] == "timezone" for err in body["errors"])

    extra_field = client.patch(
        "/api/v1/tenant",
        headers=admin_headers,
        json={"tenant_id": str(seed.tenants["b"].id)},
    )
    body = _assert_error(extra_field, 422, "VALIDATION_ERROR")
    assert any(err["field"] == "tenant_id" for err in body["errors"])

    for key in ("a_attendant", "a_professional"):
        forbidden_get = client.get("/api/v1/tenant", headers=auth_headers(seed.users[key]))
        _assert_error(forbidden_get, 403, "FORBIDDEN")
        forbidden_patch = client.patch(
            "/api/v1/tenant",
            headers=auth_headers(seed.users[key]),
            json={"name": "Nao Permitido"},
        )
        _assert_error(forbidden_patch, 403, "FORBIDDEN")

    unauthenticated = client.get("/api/v1/tenant")
    _assert_error(unauthenticated, 401, "AUTHENTICATION_REQUIRED")


def test_error_responses_never_expose_internal_details(client, seed) -> None:
    responses = [
        client.post(
            "/api/v1/auth/login",
            json={"email": seed.users["a_admin"].email, "password": "errada123"},
        ),
        client.get("/api/v1/auth/me"),
        client.post(
            "/api/v1/tenants/register",
            json=_register_payload(admin_email="admin.a@example.com"),
        ),
        client.post("/api/v1/auth/login", json={}),
    ]
    for response in responses:
        assert response.status_code in {401, 409, 422}
        text = response.text.lower()
        assert "traceback" not in text
        assert "psycopg" not in text
        assert "sqlalchemy" not in text
        assert "argon2" not in text
        assert "password_hash" not in text
        assert response.json()["message"]
