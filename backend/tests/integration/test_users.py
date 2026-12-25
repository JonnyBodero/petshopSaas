import uuid
from typing import Any

from sqlalchemy import func, select

from app.core.security import verify_password
from app.models import User

SEED_PASSWORD = "SenhaForte123!"
LAST_ADMIN_CODE = "LAST_ADMIN_REQUIRED"


def _assert_error(response, status_code: int, code: str) -> dict[str, Any]:
    assert response.status_code == status_code, response.text
    body = response.json()
    assert body["code"] == code
    assert isinstance(body["message"], str) and body["message"]
    return body


def _user_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": "Novo Usuario",
        "email": "novo.usuario@example.com",
        "password": SEED_PASSWORD,
        "role": "attendant",
    }
    payload.update(overrides)
    return payload


def _create_user(
    client,
    headers: dict[str, str],
    *,
    expected_status: int = 201,
    **overrides: object,
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/users",
        headers=headers,
        json=_user_payload(**overrides),
    )
    assert response.status_code == expected_status, response.text
    return response.json()


def _db_user(db_session, user_id: uuid.UUID) -> User:
    db_session.expire_all()
    user = db_session.get(User, user_id)
    assert user is not None
    return user


def test_admin_creates_lists_and_paginates_users(client, seed, auth_headers, db_session) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])

    initial = client.get("/api/v1/users", headers=admin_headers)
    assert initial.status_code == 200, initial.text
    initial_body = initial.json()
    assert initial_body["total"] == 3
    assert initial_body["limit"] == 50
    assert initial_body["offset"] == 0
    assert len(initial_body["items"]) == 3
    assert {item["id"] for item in initial_body["items"]} == {
        str(seed.users["a_admin"].id),
        str(seed.users["a_attendant"].id),
        str(seed.users["a_professional"].id),
    }
    assert all(
        set(item.keys())
        == {
            "id",
            "name",
            "email",
            "role",
            "is_active",
            "must_change_password",
        }
        for item in initial_body["items"]
    )

    created_response = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "name": "  Carla Atendente  ",
            "email": "  Carla.Atendente@Example.COM  ",
            "password": SEED_PASSWORD,
            "role": "attendant",
        },
    )
    assert created_response.status_code == 201, created_response.text
    created = created_response.json()
    assert set(created.keys()) == {
        "id",
        "name",
        "email",
        "role",
        "is_active",
        "must_change_password",
    }
    assert created["name"] == "Carla Atendente"
    assert created["email"] == "carla.atendente@example.com"
    assert created["role"] == "attendant"
    assert created["is_active"] is True
    assert created["must_change_password"] is False
    assert "password" not in created
    assert "password_hash" not in created

    db_user = _db_user(db_session, uuid.UUID(created["id"]))
    assert db_user.email == "carla.atendente@example.com"
    assert db_user.tenant_id == seed.tenants["a"].id
    assert db_user.password_hash.startswith("$argon2id$")
    assert SEED_PASSWORD not in db_user.password_hash
    assert verify_password(SEED_PASSWORD, db_user.password_hash) is True

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "CARLA.ATENDENTE@EXAMPLE.COM", "password": SEED_PASSWORD},
    )
    assert login.status_code == 200, login.text
    assert login.json()["user"]["id"] == created["id"]

    _create_user(
        client,
        admin_headers,
        name="Diego Profissional",
        email="diego.profissional@example.com",
        role="professional",
    )
    _create_user(
        client,
        admin_headers,
        name="Eva Admin",
        email="eva.admin@example.com",
        role="admin",
    )

    all_response = client.get("/api/v1/users", headers=admin_headers)
    assert all_response.status_code == 200, all_response.text
    all_body = all_response.json()
    assert all_body["total"] == 6
    assert all_body["limit"] == 50
    assert all_body["offset"] == 0
    assert len(all_body["items"]) == 6

    page_one = client.get("/api/v1/users?limit=2&offset=0", headers=admin_headers).json()
    page_two = client.get("/api/v1/users?limit=2&offset=2", headers=admin_headers).json()
    page_three = client.get("/api/v1/users?limit=2&offset=4", headers=admin_headers).json()
    assert page_one["total"] == page_two["total"] == page_three["total"] == 6
    assert len(page_one["items"]) == len(page_two["items"]) == len(page_three["items"]) == 2
    assert page_one["limit"] == page_two["limit"] == page_three["limit"] == 2
    assert page_one["offset"] == 0 and page_two["offset"] == 2 and page_three["offset"] == 4
    paged_ids = [item["id"] for page in (page_one, page_two, page_three) for item in page["items"]]
    assert len(paged_ids) == len(set(paged_ids)) == 6
    assert set(paged_ids) == {item["id"] for item in all_body["items"]}

    offset_past_end = client.get("/api/v1/users?limit=2&offset=10", headers=admin_headers).json()
    assert offset_past_end["items"] == []
    assert offset_past_end["total"] == 6

    for query in ("limit=0", "limit=101", "offset=-1"):
        invalid_page = client.get(f"/api/v1/users?{query}", headers=admin_headers)
        body = _assert_error(invalid_page, 422, "VALIDATION_ERROR")
        field = query.split("=")[0]
        assert any(error["field"] == field for error in body["errors"])


def test_user_creation_validates_fields_and_email_uniqueness(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])

    def count_users() -> int:
        db_session.expire_all()
        return int(db_session.scalar(select(func.count()).select_from(User)) or 0)

    def post_raw(payload: dict[str, object]):
        return client.post("/api/v1/users", headers=admin_headers, json=payload)

    for password in ("1234567", "x" * 129):
        response = post_raw(
            _user_payload(
                email=f"senha.invalida.{len(password)}@example.com",
                password=password,
            )
        )
        body = _assert_error(response, 422, "VALIDATION_ERROR")
        assert any(error["field"] == "password" for error in body["errors"])

    for email in ("sem-arroba", "a@b", "", "maria@example.com extra", "a" * 251 + "@x.co"):
        response = post_raw(_user_payload(email=email, password=SEED_PASSWORD))
        body = _assert_error(response, 422, "VALIDATION_ERROR")
        assert any(error["field"] == "email" for error in body["errors"])

    for name in ("   ", "n" * 151, ""):
        response = post_raw(_user_payload(name=name, email="nome.invalido@example.com"))
        body = _assert_error(response, 422, "VALIDATION_ERROR")
        assert any(error["field"] == "name" for error in body["errors"])

    for role in ("manager", "ADMIN", "", None):
        response = post_raw(_user_payload(role=role, email="perfil.invalido@example.com"))
        body = _assert_error(response, 422, "VALIDATION_ERROR")
        assert any(error["field"] == "role" for error in body["errors"])

    missing_fields = post_raw({"email": "faltando@example.com"})
    body = _assert_error(missing_fields, 422, "VALIDATION_ERROR")
    missing_names = {error["field"] for error in body["errors"]}
    assert {"name", "password", "role"} <= missing_names

    for extra_key, extra_value in (
        ("tenant_id", str(seed.tenants["b"].id)),
        ("id", str(uuid.uuid4())),
        ("is_active", False),
        ("must_change_password", True),
        ("password_hash", "hash"),
    ):
        response = post_raw(
            {
                **_user_payload(email=f"extra.{extra_key}@example.com"),
                extra_key: extra_value,
            }
        )
        body = _assert_error(response, 422, "VALIDATION_ERROR")
        assert any(error["field"] == extra_key for error in body["errors"])

    before_valid = count_users()
    assert before_valid == 6

    min_password = _create_user(
        client,
        admin_headers,
        name="Senha Minima",
        email="senha.minima@example.com",
        password="x" * 8,
    )
    max_password = _create_user(
        client,
        admin_headers,
        name="Senha Maxima",
        email="senha.maxima@example.com",
        password="x" * 128,
    )
    assert min_password["email"] == "senha.minima@example.com"
    assert max_password["email"] == "senha.maxima@example.com"
    assert count_users() == before_valid + 2

    for duplicate_email in (
        "ADMIN.A@EXAMPLE.COM",
        "admin.a@example.com",
        "ADMIN.B@EXAMPLE.COM",
        "SENHA.MINIMA@example.com",
    ):
        duplicate = post_raw(_user_payload(email=duplicate_email, role="attendant"))
        body = _assert_error(duplicate, 409, "EMAIL_ALREADY_REGISTERED")
        assert body["message"] == "E-mail já cadastrado."

    assert count_users() == before_valid + 2


def test_user_detail_and_partial_update(client, seed, auth_headers, db_session) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant = seed.users["a_attendant"]

    detail = client.get(f"/api/v1/users/{attendant.id}", headers=admin_headers)
    assert detail.status_code == 200, detail.text
    assert detail.json() == {
        "id": str(attendant.id),
        "name": attendant.name,
        "email": attendant.email,
        "role": "attendant",
        "is_active": True,
        "must_change_password": False,
    }

    missing_id = uuid.uuid4()
    not_found_detail = client.get(f"/api/v1/users/{missing_id}", headers=admin_headers)
    not_found_body = _assert_error(not_found_detail, 404, "NOT_FOUND")
    assert not_found_body["message"] == "Recurso não encontrado."

    rename = client.patch(
        f"/api/v1/users/{attendant.id}",
        headers=admin_headers,
        json={"name": "  Atendente Renomeado  "},
    )
    assert rename.status_code == 200, rename.text
    assert rename.json()["name"] == "Atendente Renomeado"
    assert rename.json()["role"] == "attendant"
    assert rename.json()["email"] == attendant.email
    db_user = _db_user(db_session, attendant.id)
    assert db_user.name == "Atendente Renomeado"

    empty_patch = client.patch(
        f"/api/v1/users/{attendant.id}",
        headers=admin_headers,
        json={},
    )
    assert empty_patch.status_code == 200, empty_patch.text
    assert empty_patch.json() == rename.json()

    promote = client.patch(
        f"/api/v1/users/{attendant.id}",
        headers=admin_headers,
        json={"role": "professional"},
    )
    assert promote.status_code == 200, promote.text
    assert promote.json()["role"] == "professional"
    assert _db_user(db_session, attendant.id).role == "professional"

    invalid_role = client.patch(
        f"/api/v1/users/{attendant.id}",
        headers=admin_headers,
        json={"role": "manager"},
    )
    body = _assert_error(invalid_role, 422, "VALIDATION_ERROR")
    assert any(error["field"] == "role" for error in body["errors"])
    assert _db_user(db_session, attendant.id).role == "professional"

    blank_name = client.patch(
        f"/api/v1/users/{attendant.id}",
        headers=admin_headers,
        json={"name": "   "},
    )
    body = _assert_error(blank_name, 422, "VALIDATION_ERROR")
    assert any(error["field"] == "name" for error in body["errors"])
    assert _db_user(db_session, attendant.id).name == "Atendente Renomeado"

    for extra_key, extra_value in (
        ("email", "troca.indevida@example.com"),
        ("password", "OutraSenha123!"),
        ("is_active", False),
        ("must_change_password", True),
        ("tenant_id", str(seed.tenants["b"].id)),
    ):
        response = client.patch(
            f"/api/v1/users/{attendant.id}",
            headers=admin_headers,
            json={extra_key: extra_value},
        )
        body = _assert_error(response, 422, "VALIDATION_ERROR")
        assert any(error["field"] == extra_key for error in body["errors"])

    unchanged = _db_user(db_session, attendant.id)
    assert unchanged.email == attendant.email
    assert unchanged.is_active is True
    assert unchanged.must_change_password is False
    assert unchanged.role == "professional"

    missing_patch = client.patch(
        f"/api/v1/users/{missing_id}",
        headers=admin_headers,
        json={"name": "Fantasma"},
    )
    _assert_error(missing_patch, 404, "NOT_FOUND")


def test_deactivate_and_reactivate_user(client, seed, auth_headers, db_session) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant = seed.users["a_attendant"]
    attendant_headers = auth_headers(attendant)

    before = client.get("/api/v1/auth/me", headers=attendant_headers)
    assert before.status_code == 200, before.text

    deactivate = client.post(
        f"/api/v1/users/{attendant.id}/deactivate",
        headers=admin_headers,
    )
    assert deactivate.status_code == 200, deactivate.text
    assert deactivate.json()["is_active"] is False
    assert deactivate.json()["id"] == str(attendant.id)
    assert _db_user(db_session, attendant.id).is_active is False

    rejected_token = client.get("/api/v1/auth/me", headers=attendant_headers)
    _assert_error(rejected_token, 401, "INVALID_TOKEN")

    rejected_login = client.post(
        "/api/v1/auth/login",
        json={"email": attendant.email, "password": seed.password},
    )
    body = _assert_error(rejected_login, 401, "INVALID_CREDENTIALS")
    assert body["message"] == "E-mail ou senha inválidos."

    default_list = client.get("/api/v1/users", headers=admin_headers).json()
    assert default_list["total"] == 2
    assert str(attendant.id) not in {item["id"] for item in default_list["items"]}

    inactive_list = client.get("/api/v1/users?include_inactive=true", headers=admin_headers).json()
    assert inactive_list["total"] == 3
    inactive_item = next(item for item in inactive_list["items"] if item["id"] == str(attendant.id))
    assert inactive_item["is_active"] is False

    explicit_false = client.get(
        "/api/v1/users?include_inactive=false", headers=admin_headers
    ).json()
    assert explicit_false["total"] == 2

    inactive_detail = client.get(f"/api/v1/users/{attendant.id}", headers=admin_headers)
    assert inactive_detail.status_code == 200
    assert inactive_detail.json()["is_active"] is False

    deactivate_again = client.post(
        f"/api/v1/users/{attendant.id}/deactivate",
        headers=admin_headers,
    )
    assert deactivate_again.status_code == 200
    assert deactivate_again.json()["is_active"] is False

    reactivate = client.post(
        f"/api/v1/users/{attendant.id}/reactivate",
        headers=admin_headers,
    )
    assert reactivate.status_code == 200, reactivate.text
    assert reactivate.json()["is_active"] is True
    assert _db_user(db_session, attendant.id).is_active is True

    reactivate_again = client.post(
        f"/api/v1/users/{attendant.id}/reactivate",
        headers=admin_headers,
    )
    assert reactivate_again.status_code == 200
    assert reactivate_again.json()["is_active"] is True

    login = client.post(
        "/api/v1/auth/login",
        json={"email": attendant.email, "password": seed.password},
    )
    assert login.status_code == 200, login.text
    after_list = client.get("/api/v1/users", headers=admin_headers).json()
    assert after_list["total"] == 3

    missing_id = uuid.uuid4()
    for action in ("deactivate", "reactivate"):
        response = client.post(
            f"/api/v1/users/{missing_id}/{action}",
            headers=admin_headers,
        )
        _assert_error(response, 404, "NOT_FOUND")


def test_last_active_admin_cannot_be_deactivated_or_demoted(
    client, seed, auth_headers, db_session
) -> None:
    admin = seed.users["a_admin"]
    admin_headers = auth_headers(admin)

    deactivate_self = client.post(
        f"/api/v1/users/{admin.id}/deactivate",
        headers=admin_headers,
    )
    _assert_error(deactivate_self, 409, LAST_ADMIN_CODE)

    demote_self = client.patch(
        f"/api/v1/users/{admin.id}",
        headers=admin_headers,
        json={"role": "attendant"},
    )
    _assert_error(demote_self, 409, LAST_ADMIN_CODE)

    combined_update = client.patch(
        f"/api/v1/users/{admin.id}",
        headers=admin_headers,
        json={"name": "Nome Parcial Proibido", "role": "attendant"},
    )
    _assert_error(combined_update, 409, LAST_ADMIN_CODE)
    db_admin = _db_user(db_session, admin.id)
    assert db_admin.role == "admin"
    assert db_admin.is_active is True
    assert db_admin.name == admin.name

    second_admin = _create_user(
        client,
        admin_headers,
        name="Segundo Admin",
        email="segundo.admin@example.com",
        role="admin",
    )
    second_headers = auth_headers(
        {
            "id": second_admin["id"],
            "tenant_id": seed.tenants["a"].id,
            "role": "admin",
        }
    )

    deactivate_first = client.post(
        f"/api/v1/users/{admin.id}/deactivate",
        headers=second_headers,
    )
    assert deactivate_first.status_code == 200, deactivate_first.text
    assert deactivate_first.json()["is_active"] is False

    deactivate_second = client.post(
        f"/api/v1/users/{second_admin['id']}/deactivate",
        headers=second_headers,
    )
    _assert_error(deactivate_second, 409, LAST_ADMIN_CODE)

    demote_second = client.patch(
        f"/api/v1/users/{second_admin['id']}",
        headers=second_headers,
        json={"role": "attendant"},
    )
    _assert_error(demote_second, 409, LAST_ADMIN_CODE)

    demote_inactive_first = client.patch(
        f"/api/v1/users/{admin.id}",
        headers=second_headers,
        json={"role": "attendant"},
    )
    assert demote_inactive_first.status_code == 200, demote_inactive_first.text
    assert demote_inactive_first.json()["role"] == "attendant"
    assert demote_inactive_first.json()["is_active"] is False

    reactivate_first = client.post(
        f"/api/v1/users/{admin.id}/reactivate",
        headers=second_headers,
    )
    assert reactivate_first.status_code == 200
    assert reactivate_first.json()["role"] == "attendant"

    still_last = client.post(
        f"/api/v1/users/{second_admin['id']}/deactivate",
        headers=second_headers,
    )
    _assert_error(still_last, 409, LAST_ADMIN_CODE)
    assert _db_user(db_session, uuid.UUID(second_admin["id"])).is_active is True


def test_reset_password_gate_and_change_password_flow(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant = seed.users["a_attendant"]
    original_user = _db_user(db_session, attendant.id)
    original_hash = original_user.password_hash

    reset = client.post(
        f"/api/v1/users/{attendant.id}/reset-password",
        headers=admin_headers,
    )
    assert reset.status_code == 200, reset.text
    reset_body = reset.json()
    assert set(reset_body.keys()) == {
        "user_id",
        "temporary_password",
        "must_change_password",
    }
    assert reset_body["user_id"] == str(attendant.id)
    assert reset_body["must_change_password"] is True
    temporary_password = reset_body["temporary_password"]
    assert isinstance(temporary_password, str)
    assert len(temporary_password) >= 16
    assert "password_hash" not in reset.text
    assert "'$argon2" not in reset.text

    db_user = _db_user(db_session, attendant.id)
    assert db_user.must_change_password is True
    assert db_user.password_hash != original_hash
    assert db_user.password_hash.startswith("$argon2id$")
    assert temporary_password not in db_user.password_hash
    assert verify_password(temporary_password, db_user.password_hash) is True
    assert verify_password(seed.password, db_user.password_hash) is False

    detail = client.get(f"/api/v1/users/{attendant.id}", headers=admin_headers)
    assert detail.status_code == 200
    assert detail.json()["must_change_password"] is True
    assert temporary_password not in detail.text

    old_password_login = client.post(
        "/api/v1/auth/login",
        json={"email": attendant.email, "password": seed.password},
    )
    _assert_error(old_password_login, 401, "INVALID_CREDENTIALS")

    temp_login = client.post(
        "/api/v1/auth/login",
        json={"email": attendant.email, "password": temporary_password},
    )
    assert temp_login.status_code == 200, temp_login.text
    login_body = temp_login.json()
    assert login_body["must_change_password"] is True
    assert login_body["user"]["must_change_password"] is True
    assert login_body["user"]["role"] == "attendant"
    user_headers = {"Authorization": f"Bearer {login_body['access_token']}"}

    me = client.get("/api/v1/auth/me", headers=user_headers)
    assert me.status_code == 200, me.text
    assert me.json()["must_change_password"] is True

    for method, path, payload in (
        ("GET", "/api/v1/users", None),
        ("GET", "/api/v1/users?include_inactive=true", None),
        ("GET", f"/api/v1/users/{attendant.id}", None),
        ("GET", "/api/v1/tenant", None),
        ("PATCH", "/api/v1/tenant", {"name": "Bloqueado"}),
        ("POST", "/api/v1/users", _user_payload(email="gate@example.com")),
        ("POST", f"/api/v1/users/{attendant.id}/reset-password", None),
    ):
        kwargs: dict[str, object] = {"headers": user_headers}
        if payload is not None:
            kwargs["json"] = payload
        blocked = client.request(method, path, **kwargs)
        body = _assert_error(blocked, 403, "PASSWORD_CHANGE_REQUIRED")
        assert "Troca de senha" in body["message"]

    wrong_current = client.post(
        "/api/v1/auth/change-password",
        headers=user_headers,
        json={
            "current_password": seed.password,
            "new_password": "NovaSenhaForte123!",
        },
    )
    body = _assert_error(wrong_current, 422, "VALIDATION_ERROR")
    assert any(error["field"] == "current_password" for error in body["errors"])

    for invalid_new in ("curta7!", "n" * 129):
        invalid_new_response = client.post(
            "/api/v1/auth/change-password",
            headers=user_headers,
            json={
                "current_password": temporary_password,
                "new_password": invalid_new,
            },
        )
        body = _assert_error(invalid_new_response, 422, "VALIDATION_ERROR")
        assert any(error["field"] == "new_password" for error in body["errors"])

    same_password = client.post(
        "/api/v1/auth/change-password",
        headers=user_headers,
        json={
            "current_password": temporary_password,
            "new_password": temporary_password,
        },
    )
    body = _assert_error(same_password, 422, "VALIDATION_ERROR")
    assert any(error["field"] == "new_password" for error in body["errors"])
    assert (
        client.get("/api/v1/auth/me", headers=user_headers).json()["must_change_password"] is True
    )

    extra_field = client.post(
        "/api/v1/auth/change-password",
        headers=user_headers,
        json={
            "current_password": temporary_password,
            "new_password": "NovaSenhaForte123!",
            "tenant_id": str(seed.tenants["b"].id),
        },
    )
    body = _assert_error(extra_field, 422, "VALIDATION_ERROR")
    assert any(error["field"] == "tenant_id" for error in body["errors"])

    new_password = "NovaSenhaForte123!"
    change = client.post(
        "/api/v1/auth/change-password",
        headers=user_headers,
        json={
            "current_password": temporary_password,
            "new_password": new_password,
        },
    )
    assert change.status_code == 204, change.text
    assert change.content == b""

    me_after = client.get("/api/v1/auth/me", headers=user_headers)
    assert me_after.status_code == 200
    assert me_after.json()["must_change_password"] is False

    gate_cleared = client.get("/api/v1/users", headers=user_headers)
    _assert_error(gate_cleared, 403, "FORBIDDEN")

    assert _db_user(db_session, attendant.id).must_change_password is False
    updated_user = _db_user(db_session, attendant.id)
    assert verify_password(new_password, updated_user.password_hash)

    old_temp_login = client.post(
        "/api/v1/auth/login",
        json={"email": attendant.email, "password": temporary_password},
    )
    _assert_error(old_temp_login, 401, "INVALID_CREDENTIALS")

    old_original_login = client.post(
        "/api/v1/auth/login",
        json={"email": attendant.email, "password": seed.password},
    )
    _assert_error(old_original_login, 401, "INVALID_CREDENTIALS")

    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": attendant.email, "password": new_password},
    )
    assert new_login.status_code == 200, new_login.text
    assert new_login.json()["must_change_password"] is False

    second_reset = client.post(
        f"/api/v1/users/{attendant.id}/reset-password",
        headers=admin_headers,
    )
    assert second_reset.status_code == 200, second_reset.text
    second_temp = second_reset.json()["temporary_password"]
    assert second_temp != temporary_password

    stale_temp_login = client.post(
        "/api/v1/auth/login",
        json={"email": attendant.email, "password": temporary_password},
    )
    _assert_error(stale_temp_login, 401, "INVALID_CREDENTIALS")

    new_password_invalidated = client.post(
        "/api/v1/auth/login",
        json={"email": attendant.email, "password": new_password},
    )
    _assert_error(new_password_invalidated, 401, "INVALID_CREDENTIALS")

    second_temp_login = client.post(
        "/api/v1/auth/login",
        json={"email": attendant.email, "password": second_temp},
    )
    assert second_temp_login.status_code == 200, second_temp_login.text
    assert second_temp_login.json()["must_change_password"] is True

    missing_reset = client.post(
        f"/api/v1/users/{uuid.uuid4()}/reset-password",
        headers=admin_headers,
    )
    _assert_error(missing_reset, 404, "NOT_FOUND")
