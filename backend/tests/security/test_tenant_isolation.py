"""Matriz de isolamento multi-tenant, RBAC e segurança de sessão do MVP.

As classes abaixo cobrem a História 1 e formam a base estruturada para que as
próximas histórias adicionem novos métodos/classes de recursos (tutores, pets,
serviços, agenda, produtos, estoque, vendas e finanças) sem alterar os helpers.
"""

import uuid
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

import jwt
import pytest
from sqlalchemy import func, select

from app.core.security import create_access_token
from app.core.time import today_in_timezone
from app.models import (
    Appointment,
    FinancialEntry,
    Pet,
    Product,
    Sale,
    SaleItem,
    Service,
    StockMovement,
    Tenant,
    Tutor,
    User,
)

SEED_PASSWORD = "SenhaForte123!"


def _assert_error(response, status_code: int, code: str) -> dict[str, Any]:
    assert response.status_code == status_code, response.text
    body = response.json()
    assert body["code"] == code
    assert isinstance(body["message"], str) and body["message"]
    return body


def _user_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": "Usuario RBAC",
        "email": "usuario.rbac@example.com",
        "password": SEED_PASSWORD,
        "role": "attendant",
    }
    payload.update(overrides)
    return payload


def _tutor_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": "Tutor RBAC",
        "phone": "+5511999999999",
        "email": "tutor.rbac@example.com",
        "notes": "Notas do tutor",
    }
    payload.update(overrides)
    return payload


def _pet_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": "Pet RBAC",
        "species": "cachorro",
        "breed": "SRD",
        "size": "medium",
        "birth_date": "2022-05-10",
        "weight_kg": "12.50",
        "health_notes": "Sem observações",
    }
    payload.update(overrides)
    return payload


def _create_tutor_resource(client, headers, **overrides: object) -> dict[str, Any]:
    response = client.post("/api/v1/tutors", headers=headers, json=_tutor_payload(**overrides))
    assert response.status_code == 201, response.text
    return response.json()


def _create_pet_resource(client, headers, tutor_id: str, **overrides: object) -> dict[str, Any]:
    response = client.post(
        f"/api/v1/tutors/{tutor_id}/pets",
        headers=headers,
        json=_pet_payload(**overrides),
    )
    assert response.status_code == 201, response.text
    return response.json()


def _snapshot_tutor_and_pet(
    db_session, tutor_id: uuid.UUID, pet_id: uuid.UUID
) -> tuple[tuple[Any, ...], tuple[Any, ...]]:
    db_session.expire_all()
    tutor = db_session.get(Tutor, tutor_id)
    pet = db_session.get(Pet, pet_id)
    assert tutor is not None and pet is not None
    return (
        (
            tutor.tenant_id,
            tutor.name,
            tutor.phone,
            tutor.email,
            tutor.notes,
            tutor.is_active,
        ),
        (
            pet.tenant_id,
            pet.tutor_id,
            pet.name,
            pet.species,
            pet.breed,
            pet.size,
            pet.birth_date,
            pet.weight_kg,
            pet.health_notes,
            pet.is_active,
        ),
    )


def _service_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": "Banho",
        "estimated_duration_minutes": 60,
        "price_small": "45.00",
        "price_medium": "60.00",
        "price_large": "80.00",
    }
    payload.update(overrides)
    return payload


def _create_service_resource(client, headers, **overrides: object) -> dict[str, Any]:
    response = client.post("/api/v1/services", headers=headers, json=_service_payload(**overrides))
    assert response.status_code == 201, response.text
    return response.json()


def _appointment_payload(
    tutor_id: str,
    pet_id: str,
    service_id: str,
    professional_id: str,
    **overrides: object,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "tutor_id": tutor_id,
        "pet_id": pet_id,
        "service_id": service_id,
        "professional_id": professional_id,
        "start_at": "2030-05-10T10:00:00-03:00",
        "notes": "Observações do agendamento",
    }
    payload.update(overrides)
    return payload


def _create_appointment_resource(
    client,
    headers,
    tutor_id: str,
    pet_id: str,
    service_id: str,
    professional_id: str | uuid.UUID,
    **overrides: object,
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/appointments",
        headers=headers,
        json=_appointment_payload(tutor_id, pet_id, service_id, str(professional_id), **overrides),
    )
    assert response.status_code == 201, response.text
    return response.json()


def _snapshot_service(db_session, service_id: uuid.UUID) -> tuple[Any, ...]:
    db_session.expire_all()
    service = db_session.get(Service, service_id)
    assert service is not None
    return (
        service.tenant_id,
        service.name,
        service.estimated_duration_minutes,
        service.price_small,
        service.price_medium,
        service.price_large,
        service.is_active,
        service.updated_at,
    )


def _snapshot_appointment(db_session, appointment_id: uuid.UUID) -> tuple[Any, ...]:
    db_session.expire_all()
    appointment = db_session.get(Appointment, appointment_id)
    assert appointment is not None
    return (
        appointment.tenant_id,
        appointment.tutor_id,
        appointment.pet_id,
        appointment.service_id,
        appointment.professional_id,
        appointment.start_at,
        appointment.duration_minutes,
        appointment.status,
        appointment.notes,
        appointment.updated_at,
    )


def _snapshot_users(db_session, tenant_id: uuid.UUID) -> dict[uuid.UUID, tuple[Any, ...]]:
    db_session.expire_all()
    rows = db_session.scalars(
        select(User).where(User.tenant_id == tenant_id).order_by(User.id)
    ).all()
    return {
        user.id: (
            user.name,
            user.email,
            user.password_hash,
            user.role,
            user.is_active,
            user.must_change_password,
        )
        for user in rows
    }


def _assert_no_internal_details(response) -> None:
    text = response.text.lower()
    for forbidden in (
        "traceback",
        "psycopg",
        "sqlalchemy",
        "argon2",
        "password_hash",
        'file "',
    ):
        assert forbidden not in text


class TestTenantIsolationUsers:
    @pytest.mark.parametrize("foreign_key", ["b_admin", "b_attendant", "b_professional"])
    def test_foreign_tenant_user_ids_return_404_without_changing_data(
        self, client, seed, auth_headers, db_session, foreign_key
    ) -> None:
        admin_a_headers = auth_headers(seed.users["a_admin"])
        foreign = seed.users[foreign_key]
        before = _snapshot_users(db_session, seed.tenants["b"].id)

        operations = [
            ("GET", f"/api/v1/users/{foreign.id}", None),
            ("PATCH", f"/api/v1/users/{foreign.id}", {"name": "Invasor"}),
            ("PATCH", f"/api/v1/users/{foreign.id}", {"role": "admin"}),
            ("POST", f"/api/v1/users/{foreign.id}/deactivate", None),
            ("POST", f"/api/v1/users/{foreign.id}/reactivate", None),
            ("POST", f"/api/v1/users/{foreign.id}/reset-password", None),
        ]
        for method, path, payload in operations:
            kwargs: dict[str, Any] = {"headers": admin_a_headers}
            if payload is not None:
                kwargs["json"] = payload
            response = client.request(method, path, **kwargs)
            body = _assert_error(response, 404, "NOT_FOUND")
            assert body["message"] == "Recurso não encontrado."
            assert foreign.email not in response.text
            assert foreign.name not in response.text
            _assert_no_internal_details(response)

        assert _snapshot_users(db_session, seed.tenants["b"].id) == before

    def test_foreign_tenant_user_ids_return_404_in_both_directions(
        self, client, seed, auth_headers
    ) -> None:
        admin_b_headers = auth_headers(seed.users["b_admin"])
        foreign = seed.users["a_professional"]

        detail = client.get(f"/api/v1/users/{foreign.id}", headers=admin_b_headers)
        _assert_error(detail, 404, "NOT_FOUND")

        patch = client.patch(
            f"/api/v1/users/{foreign.id}",
            headers=admin_b_headers,
            json={"name": "Invasor B"},
        )
        _assert_error(patch, 404, "NOT_FOUND")

        deactivate = client.post(
            f"/api/v1/users/{foreign.id}/deactivate",
            headers=admin_b_headers,
        )
        _assert_error(deactivate, 404, "NOT_FOUND")

        reset = client.post(
            f"/api/v1/users/{foreign.id}/reset-password",
            headers=admin_b_headers,
        )
        _assert_error(reset, 404, "NOT_FOUND")

    def test_user_listing_is_scoped_to_authenticated_tenant(
        self, client, seed, auth_headers, db_session
    ) -> None:
        admin_a_headers = auth_headers(seed.users["a_admin"])
        admin_b_headers = auth_headers(seed.users["b_admin"])

        deactivate_a = client.post(
            f"/api/v1/users/{seed.users['a_professional'].id}/deactivate",
            headers=admin_a_headers,
        )
        assert deactivate_a.status_code == 200, deactivate_a.text

        b_attendant = db_session.get(User, seed.users["b_attendant"].id)
        assert b_attendant is not None
        b_attendant.is_active = False
        db_session.commit()

        tenant_a_ids = {
            str(seed.users["a_admin"].id),
            str(seed.users["a_attendant"].id),
            str(seed.users["a_professional"].id),
        }
        tenant_b_ids = {
            str(seed.users["b_admin"].id),
            str(seed.users["b_attendant"].id),
            str(seed.users["b_professional"].id),
        }

        default_list = client.get("/api/v1/users", headers=admin_a_headers)
        assert default_list.status_code == 200, default_list.text
        default_body = default_list.json()
        assert default_body["total"] == 2
        assert {item["id"] for item in default_body["items"]} == {
            str(seed.users["a_admin"].id),
            str(seed.users["a_attendant"].id),
        }

        include_list = client.get("/api/v1/users?include_inactive=true", headers=admin_a_headers)
        assert include_list.status_code == 200, include_list.text
        include_body = include_list.json()
        assert include_body["total"] == 3
        returned_ids = {item["id"] for item in include_body["items"]}
        assert returned_ids == tenant_a_ids
        assert returned_ids.isdisjoint(tenant_b_ids)
        for email in (user.email for user in seed.users.values() if ".b@" in user.email):
            assert email not in include_list.text

        paged = client.get(
            "/api/v1/users?include_inactive=true&limit=1&offset=1",
            headers=admin_a_headers,
        )
        assert paged.status_code == 200, paged.text
        assert paged.json()["total"] == 3
        assert len(paged.json()["items"]) == 1
        assert paged.json()["items"][0]["id"] in tenant_a_ids

        b_list = client.get("/api/v1/users?include_inactive=true", headers=admin_b_headers)
        assert b_list.status_code == 200, b_list.text
        assert b_list.json()["total"] == 3
        assert {item["id"] for item in b_list.json()["items"]} == tenant_b_ids

    def test_client_supplied_tenant_id_is_rejected_in_query_and_headers(
        self, client, seed, auth_headers
    ) -> None:
        admin_a_headers = auth_headers(seed.users["a_admin"])
        foreign_tenant_id = str(seed.tenants["b"].id)

        query_attempt = client.get(
            f"/api/v1/users?include_inactive=true&tenant_id={foreign_tenant_id}",
            headers=admin_a_headers,
        )
        body = _assert_error(query_attempt, 422, "VALIDATION_ERROR")
        assert any(error["field"] == "tenant_id" for error in body["errors"])

        header_attempt = client.get(
            "/api/v1/users?include_inactive=true",
            headers={**admin_a_headers, "X-Tenant-Id": foreign_tenant_id},
        )
        body = _assert_error(header_attempt, 422, "VALIDATION_ERROR")
        assert any(error["field"] == "tenant_id" for error in body["errors"])

        underscore_header = client.get(
            "/api/v1/users?include_inactive=true",
            headers={**admin_a_headers, "tenant_id": foreign_tenant_id},
        )
        body = _assert_error(underscore_header, 422, "VALIDATION_ERROR")
        assert any(error["field"] == "tenant_id" for error in body["errors"])

        public_login_attempt = client.post(
            f"/api/v1/auth/login?tenant_id={foreign_tenant_id}",
            json={
                "email": seed.users["a_admin"].email,
                "password": seed.password,
            },
        )
        _assert_error(public_login_attempt, 422, "VALIDATION_ERROR")

        for response in (query_attempt, header_attempt, underscore_header):
            assert foreign_tenant_id not in response.text
            _assert_no_internal_details(response)

    def test_tenant_configuration_only_reads_and_updates_own_tenant(
        self, client, seed, auth_headers, db_session
    ) -> None:
        admin_a_headers = auth_headers(seed.users["a_admin"])
        tenant_b_before = db_session.get(Tenant, seed.tenants["b"].id)
        assert tenant_b_before is not None
        b_snapshot = (tenant_b_before.name, tenant_b_before.timezone)

        own_read = client.get("/api/v1/tenant", headers=admin_a_headers)
        assert own_read.status_code == 200, own_read.text
        assert own_read.json() == {
            "id": str(seed.tenants["a"].id),
            "name": seed.tenants["a"].name,
            "timezone": seed.tenants["a"].timezone,
        }

        own_patch = client.patch(
            "/api/v1/tenant",
            headers=admin_a_headers,
            json={"name": "Alfa Atualizado", "timezone": "America/Fortaleza"},
        )
        assert own_patch.status_code == 200, own_patch.text
        assert own_patch.json()["name"] == "Alfa Atualizado"
        assert own_patch.json()["timezone"] == "America/Fortaleza"

        body_attempt = client.patch(
            "/api/v1/tenant",
            headers=admin_a_headers,
            json={
                "name": "Outro Tenant",
                "tenant_id": str(seed.tenants["b"].id),
            },
        )
        body = _assert_error(body_attempt, 422, "VALIDATION_ERROR")
        assert any(error["field"] == "tenant_id" for error in body["errors"])

        query_attempt = client.get(
            f"/api/v1/tenant?tenant_id={seed.tenants['b'].id}",
            headers=admin_a_headers,
        )
        _assert_error(query_attempt, 422, "VALIDATION_ERROR")

        header_attempt = client.get(
            "/api/v1/tenant",
            headers={**admin_a_headers, "X-Tenant-Id": str(seed.tenants["b"].id)},
        )
        _assert_error(header_attempt, 422, "VALIDATION_ERROR")

        db_session.expire_all()
        tenant_a_after = db_session.get(Tenant, seed.tenants["a"].id)
        tenant_b_after = db_session.get(Tenant, seed.tenants["b"].id)
        assert tenant_a_after is not None and tenant_b_after is not None
        assert tenant_a_after.name == "Alfa Atualizado"
        assert (tenant_b_after.name, tenant_b_after.timezone) == b_snapshot


class TestTutorPetIsolation:
    def test_foreign_tenant_tutor_and_pet_ids_return_404_without_changing_data(
        self, client, seed, auth_headers, db_session
    ) -> None:
        a_headers = auth_headers(seed.users["a_attendant"])
        b_headers = auth_headers(seed.users["b_admin"])

        tutor_b = _create_tutor_resource(
            client, b_headers, name="Tutor Beta Secreto", email="tutor.beta@example.com"
        )
        pet_b = _create_pet_resource(client, b_headers, tutor_b["id"], name="Pet Beta Secreto")
        tutor_a = _create_tutor_resource(
            client, a_headers, name="Tutor Alfa Seguro", email="tutor.alfa@example.com"
        )
        pet_a = _create_pet_resource(client, a_headers, tutor_a["id"], name="Pet Alfa Seguro")
        tutor_b_id = uuid.UUID(tutor_b["id"])
        pet_b_id = uuid.UUID(pet_b["id"])
        tutor_a_id = uuid.UUID(tutor_a["id"])
        pet_a_id = uuid.UUID(pet_a["id"])
        b_before = _snapshot_tutor_and_pet(db_session, tutor_b_id, pet_b_id)
        a_before = _snapshot_tutor_and_pet(db_session, tutor_a_id, pet_a_id)

        a_on_b_operations: list[tuple[str, str, dict[str, object] | None]] = [
            ("GET", f"/api/v1/tutors/{tutor_b['id']}", None),
            ("PATCH", f"/api/v1/tutors/{tutor_b['id']}", {"name": "Invasor"}),
            ("POST", f"/api/v1/tutors/{tutor_b['id']}/deactivate", None),
            ("POST", f"/api/v1/tutors/{tutor_b['id']}/reactivate", None),
            ("GET", f"/api/v1/tutors/{tutor_b['id']}/history", None),
            (
                "POST",
                f"/api/v1/tutors/{tutor_b['id']}/pets",
                _pet_payload(name="Pet Invasor"),
            ),
            ("GET", f"/api/v1/tutors/{tutor_b['id']}/pets", None),
            ("GET", f"/api/v1/pets/{pet_b['id']}", None),
            ("PATCH", f"/api/v1/pets/{pet_b['id']}", {"name": "Pet Invasor"}),
            ("POST", f"/api/v1/pets/{pet_b['id']}/deactivate", None),
            ("POST", f"/api/v1/pets/{pet_b['id']}/reactivate", None),
            ("GET", f"/api/v1/pets/{pet_b['id']}/history", None),
        ]
        for method, path, payload in a_on_b_operations:
            kwargs: dict[str, Any] = {"headers": a_headers}
            if payload is not None:
                kwargs["json"] = payload
            response = client.request(method, path, **kwargs)
            body = _assert_error(response, 404, "NOT_FOUND")
            assert body["message"] == "Recurso não encontrado."
            for foreign_value in (
                "Tutor Beta Secreto",
                "Pet Beta Secreto",
                "tutor.beta@example.com",
            ):
                assert foreign_value not in response.text
            _assert_no_internal_details(response)

        b_on_a_operations: list[tuple[str, str, dict[str, object] | None]] = [
            ("GET", f"/api/v1/tutors/{tutor_a['id']}", None),
            ("PATCH", f"/api/v1/tutors/{tutor_a['id']}", {"name": "Invasor B"}),
            ("POST", f"/api/v1/tutors/{tutor_a['id']}/deactivate", None),
            ("POST", f"/api/v1/tutors/{tutor_a['id']}/reactivate", None),
            ("GET", f"/api/v1/tutors/{tutor_a['id']}/history", None),
            (
                "POST",
                f"/api/v1/tutors/{tutor_a['id']}/pets",
                _pet_payload(name="Pet Invasor B"),
            ),
            ("GET", f"/api/v1/tutors/{tutor_a['id']}/pets", None),
            ("GET", f"/api/v1/pets/{pet_a['id']}", None),
            ("PATCH", f"/api/v1/pets/{pet_a['id']}", {"name": "Pet Invasor B"}),
            ("POST", f"/api/v1/pets/{pet_a['id']}/deactivate", None),
            ("POST", f"/api/v1/pets/{pet_a['id']}/reactivate", None),
            ("GET", f"/api/v1/pets/{pet_a['id']}/history", None),
        ]
        for method, path, payload in b_on_a_operations:
            kwargs = {"headers": b_headers}
            if payload is not None:
                kwargs["json"] = payload
            response = client.request(method, path, **kwargs)
            _assert_error(response, 404, "NOT_FOUND")
            _assert_no_internal_details(response)

        assert _snapshot_tutor_and_pet(db_session, tutor_b_id, pet_b_id) == b_before
        assert _snapshot_tutor_and_pet(db_session, tutor_a_id, pet_a_id) == a_before
        db_session.expire_all()
        assert db_session.scalar(select(func.count()).select_from(Tutor)) == 2
        assert db_session.scalar(select(func.count()).select_from(Pet)) == 2

    def test_tutor_listing_search_and_nested_pets_are_scoped_to_tenant(
        self, client, seed, auth_headers
    ) -> None:
        a_headers = auth_headers(seed.users["a_attendant"])
        b_headers = auth_headers(seed.users["b_attendant"])
        tutor_a = _create_tutor_resource(
            client,
            a_headers,
            name="Busca Alfa",
            phone="+5511911111111",
            email="busca.alfa@example.com",
        )
        tutor_b = _create_tutor_resource(
            client,
            b_headers,
            name="Busca Beta",
            phone="+5511922222222",
            email="busca.beta@example.com",
        )
        pet_a = _create_pet_resource(client, a_headers, tutor_a["id"], name="Pet Busca Alfa")
        _create_pet_resource(client, b_headers, tutor_b["id"], name="Pet Busca Beta")

        deactivate_b = client.post(f"/api/v1/tutors/{tutor_b['id']}/deactivate", headers=b_headers)
        assert deactivate_b.status_code == 200, deactivate_b.text

        a_default = client.get("/api/v1/tutors", headers=a_headers)
        assert a_default.status_code == 200, a_default.text
        assert a_default.json()["total"] == 1
        assert [item["id"] for item in a_default.json()["items"]] == [tutor_a["id"]]

        a_all = client.get("/api/v1/tutors?include_inactive=true", headers=a_headers)
        assert a_all.status_code == 200, a_all.text
        assert a_all.json()["total"] == 1
        assert [item["id"] for item in a_all.json()["items"]] == [tutor_a["id"]]
        for foreign_text in (
            "Busca Beta",
            "busca.beta@example.com",
            "+5511922222222",
            tutor_b["id"],
        ):
            assert foreign_text not in a_all.text

        for query in ("busca", "ALFA", "alfa@example", "+5511911"):
            found = client.get("/api/v1/tutors", headers=a_headers, params={"q": query})
            assert found.status_code == 200, found.text
            assert found.json()["total"] == 1
            assert [item["id"] for item in found.json()["items"]] == [tutor_a["id"]]

        for query in ("beta", "beta@example", "+5511922"):
            missing = client.get(
                "/api/v1/tutors",
                headers=a_headers,
                params={"q": query, "include_inactive": "true"},
            )
            assert missing.status_code == 200, missing.text
            assert missing.json() == {"items": [], "total": 0, "limit": 50, "offset": 0}

        b_all = client.get("/api/v1/tutors?include_inactive=true", headers=b_headers)
        assert b_all.status_code == 200, b_all.text
        assert b_all.json()["total"] == 1
        assert [item["id"] for item in b_all.json()["items"]] == [tutor_b["id"]]

        a_pets = client.get(f"/api/v1/tutors/{tutor_a['id']}/pets", headers=a_headers)
        assert a_pets.status_code == 200, a_pets.text
        assert a_pets.json()["total"] == 1
        assert [item["id"] for item in a_pets.json()["items"]] == [pet_a["id"]]
        assert "Pet Busca Beta" not in a_pets.text

        cross_pets = client.get(f"/api/v1/tutors/{tutor_b['id']}/pets", headers=a_headers)
        _assert_error(cross_pets, 404, "NOT_FOUND")

    def test_professional_receives_403_on_tutor_and_pet_routes_while_attendant_is_allowed(
        self, client, seed, auth_headers, db_session
    ) -> None:
        attendant_headers = auth_headers(seed.users["a_attendant"])
        professional_headers = auth_headers(seed.users["a_professional"])

        tutor = _create_tutor_resource(
            client, attendant_headers, name="Tutor RBAC", email="tutor.rbac@example.com"
        )
        pet = _create_pet_resource(client, attendant_headers, tutor["id"], name="Pet RBAC")
        extra_pet = _create_pet_resource(
            client, attendant_headers, tutor["id"], name="Pet RBAC Extra"
        )
        assert extra_pet["tutor_id"] == tutor["id"]

        allowed_operations: list[tuple[str, str, dict[str, object] | None, int]] = [
            ("GET", "/api/v1/tutors", None, 200),
            ("GET", f"/api/v1/tutors/{tutor['id']}", None, 200),
            (
                "PATCH",
                f"/api/v1/tutors/{tutor['id']}",
                {"notes": "Atualizado pelo Atendente"},
                200,
            ),
            ("GET", f"/api/v1/tutors/{tutor['id']}/history", None, 200),
            ("GET", f"/api/v1/tutors/{tutor['id']}/pets", None, 200),
            ("GET", f"/api/v1/pets/{pet['id']}", None, 200),
            (
                "PATCH",
                f"/api/v1/pets/{pet['id']}",
                {"health_notes": "Atualizado pelo Atendente"},
                200,
            ),
            ("GET", f"/api/v1/pets/{pet['id']}/history", None, 200),
            ("POST", f"/api/v1/tutors/{tutor['id']}/deactivate", None, 200),
            ("POST", f"/api/v1/tutors/{tutor['id']}/reactivate", None, 200),
            ("POST", f"/api/v1/pets/{pet['id']}/deactivate", None, 200),
            ("POST", f"/api/v1/pets/{pet['id']}/reactivate", None, 200),
        ]
        for method, path, payload, expected_status in allowed_operations:
            kwargs: dict[str, Any] = {"headers": attendant_headers}
            if payload is not None:
                kwargs["json"] = payload
            response = client.request(method, path, **kwargs)
            assert response.status_code == expected_status, response.text

        tutor_id = uuid.UUID(tutor["id"])
        pet_id = uuid.UUID(pet["id"])
        before = _snapshot_tutor_and_pet(db_session, tutor_id, pet_id)

        forbidden_operations: list[tuple[str, str, dict[str, object] | None]] = [
            ("GET", "/api/v1/tutors", None),
            (
                "POST",
                "/api/v1/tutors",
                _tutor_payload(name="Tutor Proibido", email="proibido@example.com"),
            ),
            ("GET", f"/api/v1/tutors/{tutor['id']}", None),
            ("PATCH", f"/api/v1/tutors/{tutor['id']}", {"name": "Nome Proibido"}),
            ("POST", f"/api/v1/tutors/{tutor['id']}/deactivate", None),
            ("POST", f"/api/v1/tutors/{tutor['id']}/reactivate", None),
            ("GET", f"/api/v1/tutors/{tutor['id']}/history", None),
            (
                "POST",
                f"/api/v1/tutors/{tutor['id']}/pets",
                _pet_payload(name="Pet Proibido"),
            ),
            ("GET", f"/api/v1/tutors/{tutor['id']}/pets", None),
            ("GET", f"/api/v1/pets/{pet['id']}", None),
            ("PATCH", f"/api/v1/pets/{pet['id']}", {"name": "Pet Proibido"}),
            ("POST", f"/api/v1/pets/{pet['id']}/deactivate", None),
            ("POST", f"/api/v1/pets/{pet['id']}/reactivate", None),
            ("GET", f"/api/v1/pets/{pet['id']}/history", None),
        ]
        for method, path, payload in forbidden_operations:
            kwargs = {"headers": professional_headers}
            if payload is not None:
                kwargs["json"] = payload
            response = client.request(method, path, **kwargs)
            body = _assert_error(response, 403, "FORBIDDEN")
            assert body["message"] == "Você não tem permissão para esta operação."
            _assert_no_internal_details(response)

        assert _snapshot_tutor_and_pet(db_session, tutor_id, pet_id) == before
        db_session.expire_all()
        assert db_session.scalar(select(func.count()).select_from(Tutor)) == 1
        assert db_session.scalar(select(func.count()).select_from(Pet)) == 2


class TestServiceAppointmentIsolation:
    def test_foreign_tenant_service_and_appointment_ids_return_404_without_changing_data(
        self, client, seed, auth_headers, db_session
    ) -> None:
        admin_a = auth_headers(seed.users["a_admin"])
        attendant_a = auth_headers(seed.users["a_attendant"])
        professional_a = auth_headers(seed.users["a_professional"])
        admin_b = auth_headers(seed.users["b_admin"])

        b_service = _create_service_resource(client, admin_b, name="Serviço Secreto B")
        b_tutor = _create_tutor_resource(
            client,
            admin_b,
            name="Tutor Secreto B",
            email="tutor.secreto.b@example.com",
        )
        b_pet = _create_pet_resource(client, admin_b, b_tutor["id"], name="Pet Secreto B")
        b_appointment = _create_appointment_resource(
            client,
            admin_b,
            b_tutor["id"],
            b_pet["id"],
            b_service["id"],
            seed.users["b_professional"].id,
            start_at="2030-05-10T10:00:00-03:00",
        )

        a_service = _create_service_resource(client, admin_a, name="Serviço Público A")
        a_tutor = _create_tutor_resource(
            client,
            admin_a,
            name="Tutor Público A",
            email="tutor.publico.a@example.com",
        )
        a_pet = _create_pet_resource(client, admin_a, a_tutor["id"], name="Pet Público A")
        a_appointment = _create_appointment_resource(
            client,
            admin_a,
            a_tutor["id"],
            a_pet["id"],
            a_service["id"],
            seed.users["a_professional"].id,
            start_at="2030-05-10T10:00:00-03:00",
        )

        b_service_id = uuid.UUID(b_service["id"])
        b_appointment_id = uuid.UUID(b_appointment["id"])
        a_service_id = uuid.UUID(a_service["id"])
        a_appointment_id = uuid.UUID(a_appointment["id"])
        b_service_before = _snapshot_service(db_session, b_service_id)
        b_appointment_before = _snapshot_appointment(db_session, b_appointment_id)
        a_service_before = _snapshot_service(db_session, a_service_id)
        a_appointment_before = _snapshot_appointment(db_session, a_appointment_id)

        service_operations: list[tuple[dict[str, str], str, str, dict[str, object] | None]] = [
            (admin_a, "GET", f"/api/v1/services/{b_service['id']}", None),
            (
                admin_a,
                "PATCH",
                f"/api/v1/services/{b_service['id']}",
                {"name": "Serviço Invasor", "price_medium": "1.00"},
            ),
            (admin_a, "POST", f"/api/v1/services/{b_service['id']}/deactivate", None),
            (admin_a, "POST", f"/api/v1/services/{b_service['id']}/reactivate", None),
            (attendant_a, "GET", f"/api/v1/services/{b_service['id']}", None),
        ]
        for headers, method, path, payload in service_operations:
            kwargs: dict[str, Any] = {"headers": headers}
            if payload is not None:
                kwargs["json"] = payload
            response = client.request(method, path, **kwargs)
            body = _assert_error(response, 404, "NOT_FOUND")
            assert body["message"] == "Recurso não encontrado."
            assert "Secreto" not in response.text
            assert b_service["id"] not in response.text
            _assert_no_internal_details(response)

        appointment_operations: list[tuple[dict[str, str], str, str, dict[str, object] | None]] = [
            (admin_a, "GET", f"/api/v1/appointments/{b_appointment['id']}", None),
            (
                admin_a,
                "PATCH",
                f"/api/v1/appointments/{b_appointment['id']}/status",
                {"status": "em_atendimento"},
            ),
            (attendant_a, "GET", f"/api/v1/appointments/{b_appointment['id']}", None),
            (
                attendant_a,
                "PATCH",
                f"/api/v1/appointments/{b_appointment['id']}/status",
                {"status": "cancelado"},
            ),
            (professional_a, "GET", f"/api/v1/appointments/{b_appointment['id']}", None),
            (
                professional_a,
                "PATCH",
                f"/api/v1/appointments/{b_appointment['id']}/status",
                {"status": "em_atendimento"},
            ),
        ]
        for headers, method, path, payload in appointment_operations:
            kwargs = {"headers": headers}
            if payload is not None:
                kwargs["json"] = payload
            response = client.request(method, path, **kwargs)
            body = _assert_error(response, 404, "NOT_FOUND")
            assert body["message"] == "Recurso não encontrado."
            assert "Secreto" not in response.text
            assert b_appointment["id"] not in response.text
            assert b_pet["name"] not in response.text
            assert b_tutor["name"] not in response.text
            _assert_no_internal_details(response)

        foreign_create_payloads = [
            _appointment_payload(
                b_tutor["id"],
                a_pet["id"],
                a_service["id"],
                str(seed.users["a_professional"].id),
                start_at="2030-05-11T10:00:00-03:00",
            ),
            _appointment_payload(
                a_tutor["id"],
                b_pet["id"],
                a_service["id"],
                str(seed.users["a_professional"].id),
                start_at="2030-05-11T10:00:00-03:00",
            ),
            _appointment_payload(
                a_tutor["id"],
                a_pet["id"],
                b_service["id"],
                str(seed.users["a_professional"].id),
                start_at="2030-05-11T10:00:00-03:00",
            ),
            _appointment_payload(
                a_tutor["id"],
                a_pet["id"],
                a_service["id"],
                str(seed.users["b_professional"].id),
                start_at="2030-05-11T10:00:00-03:00",
            ),
        ]
        for payload in foreign_create_payloads:
            response = client.post("/api/v1/appointments", headers=attendant_a, json=payload)
            body = _assert_error(response, 404, "NOT_FOUND")
            assert body["message"] == "Recurso não encontrado."
            _assert_no_internal_details(response)

        reverse_operations: list[tuple[str, str, dict[str, object] | None]] = [
            ("GET", f"/api/v1/services/{a_service['id']}", None),
            (
                "PATCH",
                f"/api/v1/services/{a_service['id']}",
                {"name": "Serviço Invasor"},
            ),
            ("POST", f"/api/v1/services/{a_service['id']}/deactivate", None),
            ("POST", f"/api/v1/services/{a_service['id']}/reactivate", None),
            ("GET", f"/api/v1/appointments/{a_appointment['id']}", None),
            (
                "PATCH",
                f"/api/v1/appointments/{a_appointment['id']}/status",
                {"status": "cancelado"},
            ),
        ]
        for method, path, payload in reverse_operations:
            kwargs = {"headers": admin_b}
            if payload is not None:
                kwargs["json"] = payload
            response = client.request(method, path, **kwargs)
            body = _assert_error(response, 404, "NOT_FOUND")
            assert body["message"] == "Recurso não encontrado."
            assert "Público" not in response.text
            _assert_no_internal_details(response)

        assert _snapshot_service(db_session, b_service_id) == b_service_before
        assert _snapshot_service(db_session, a_service_id) == a_service_before
        assert _snapshot_appointment(db_session, b_appointment_id) == b_appointment_before
        assert _snapshot_appointment(db_session, a_appointment_id) == a_appointment_before
        assert db_session.scalar(select(func.count()).select_from(Service)) == 2
        assert db_session.scalar(select(func.count()).select_from(Appointment)) == 2

    def test_service_and_appointment_listings_and_filters_are_scoped_to_tenant(
        self, client, seed, auth_headers, db_session
    ) -> None:
        admin_a = auth_headers(seed.users["a_admin"])
        attendant_a = auth_headers(seed.users["a_attendant"])
        admin_b = auth_headers(seed.users["b_admin"])

        a_active = _create_service_resource(client, admin_a, name="Serviço A Ativo")
        a_inactive = _create_service_resource(client, admin_a, name="Serviço A Inativo")
        assert (
            client.post(
                f"/api/v1/services/{a_inactive['id']}/deactivate", headers=admin_a
            ).status_code
            == 200
        )

        b_active = _create_service_resource(client, admin_b, name="Serviço B Ativo")
        b_inactive = _create_service_resource(client, admin_b, name="Serviço B Inativo")
        assert (
            client.post(
                f"/api/v1/services/{b_inactive['id']}/deactivate", headers=admin_b
            ).status_code
            == 200
        )

        a_tutor = _create_tutor_resource(
            client, admin_a, name="Tutor Lista A", email="tutor.lista.a@example.com"
        )
        a_pet = _create_pet_resource(client, admin_a, a_tutor["id"], name="Pet Lista A")
        b_tutor = _create_tutor_resource(
            client, admin_b, name="Tutor Lista B", email="tutor.lista.b@example.com"
        )
        b_pet = _create_pet_resource(client, admin_b, b_tutor["id"], name="Pet Lista B")

        a_appointment = _create_appointment_resource(
            client,
            attendant_a,
            a_tutor["id"],
            a_pet["id"],
            a_active["id"],
            seed.users["a_professional"].id,
            start_at="2030-06-15T10:00:00-03:00",
        )
        b_appointment = _create_appointment_resource(
            client,
            admin_b,
            b_tutor["id"],
            b_pet["id"],
            b_active["id"],
            seed.users["b_professional"].id,
            start_at="2030-06-15T10:00:00-03:00",
        )
        assert (
            client.patch(
                f"/api/v1/appointments/{b_appointment['id']}/status",
                headers=admin_b,
                json={"status": "em_atendimento"},
            ).status_code
            == 200
        )

        a_default = client.get("/api/v1/services", headers=admin_a)
        assert a_default.status_code == 200, a_default.text
        a_default_body = a_default.json()
        assert a_default_body["total"] == 1
        assert [item["id"] for item in a_default_body["items"]] == [a_active["id"]]

        a_full = client.get("/api/v1/services?include_inactive=true", headers=admin_a)
        assert a_full.status_code == 200, a_full.text
        a_full_body = a_full.json()
        assert a_full_body["total"] == 2
        assert {item["id"] for item in a_full_body["items"]} == {
            a_active["id"],
            a_inactive["id"],
        }
        for forbidden_id in (b_active["id"], b_inactive["id"]):
            assert forbidden_id not in a_full.text
        assert b_active["name"] not in a_full.text
        assert b_inactive["name"] not in a_full.text

        attendant_default = client.get("/api/v1/services", headers=attendant_a)
        assert attendant_default.status_code == 200, attendant_default.text
        assert attendant_default.json()["total"] == 1
        assert [item["id"] for item in attendant_default.json()["items"]] == [a_active["id"]]

        attendant_inactive = client.get(
            "/api/v1/services?include_inactive=true", headers=attendant_a
        )
        body = _assert_error(attendant_inactive, 403, "FORBIDDEN")
        assert body["message"] == "Você não tem permissão para esta operação."

        b_full = client.get("/api/v1/services?include_inactive=true", headers=admin_b)
        assert b_full.status_code == 200, b_full.text
        b_full_body = b_full.json()
        assert b_full_body["total"] == 2
        assert {item["id"] for item in b_full_body["items"]} == {
            b_active["id"],
            b_inactive["id"],
        }
        assert a_active["id"] not in b_full.text
        assert a_inactive["id"] not in b_full.text

        a_appointments = client.get(
            "/api/v1/appointments",
            headers=attendant_a,
            params={"date": "2030-06-15"},
        )
        assert a_appointments.status_code == 200, a_appointments.text
        a_appointments_body = a_appointments.json()
        assert a_appointments_body["total"] == 1
        assert [item["id"] for item in a_appointments_body["items"]] == [a_appointment["id"]]
        assert b_appointment["id"] not in a_appointments.text
        assert b_pet["name"] not in a_appointments.text
        assert b_tutor["name"] not in a_appointments.text

        a_admin_appointments = client.get(
            "/api/v1/appointments",
            headers=admin_a,
            params={"date": "2030-06-15"},
        )
        assert a_admin_appointments.status_code == 200, a_admin_appointments.text
        assert [item["id"] for item in a_admin_appointments.json()["items"]] == [
            a_appointment["id"]
        ]

        foreign_professional_filter = client.get(
            "/api/v1/appointments",
            headers=admin_a,
            params={
                "date": "2030-06-15",
                "professional_id": str(seed.users["b_professional"].id),
            },
        )
        assert foreign_professional_filter.status_code == 200, foreign_professional_filter.text
        assert foreign_professional_filter.json()["total"] == 0
        assert foreign_professional_filter.json()["items"] == []

        foreign_status_filter = client.get(
            "/api/v1/appointments",
            headers=admin_a,
            params={"date": "2030-06-15", "status": "em_atendimento"},
        )
        assert foreign_status_filter.status_code == 200, foreign_status_filter.text
        assert foreign_status_filter.json()["total"] == 0
        assert foreign_status_filter.json()["items"] == []

        own_status_filter = client.get(
            "/api/v1/appointments",
            headers=admin_a,
            params={"date": "2030-06-15", "status": "agendado"},
        )
        assert own_status_filter.status_code == 200, own_status_filter.text
        assert [item["id"] for item in own_status_filter.json()["items"]] == [a_appointment["id"]]

        own_professional_filter = client.get(
            "/api/v1/appointments",
            headers=admin_a,
            params={
                "date": "2030-06-15",
                "professional_id": str(seed.users["a_professional"].id),
            },
        )
        assert own_professional_filter.status_code == 200, own_professional_filter.text
        assert [item["id"] for item in own_professional_filter.json()["items"]] == [
            a_appointment["id"]
        ]

        b_appointments = client.get(
            "/api/v1/appointments",
            headers=admin_b,
            params={"date": "2030-06-15"},
        )
        assert b_appointments.status_code == 200, b_appointments.text
        b_appointments_body = b_appointments.json()
        assert b_appointments_body["total"] == 1
        assert [item["id"] for item in b_appointments_body["items"]] == [b_appointment["id"]]
        assert a_appointment["id"] not in b_appointments.text

        db_session.expire_all()
        assert db_session.scalar(select(func.count()).select_from(Service)) == 4
        assert db_session.scalar(select(func.count()).select_from(Appointment)) == 2

    def test_service_and_appointment_rbac_and_professional_ownership(
        self, client, seed, auth_headers, db_session
    ) -> None:
        admin_a = auth_headers(seed.users["a_admin"])
        attendant_a = auth_headers(seed.users["a_attendant"])
        professional_headers = auth_headers(seed.users["a_professional"])

        service = _create_service_resource(client, admin_a, name="Serviço RBAC")
        tutor = _create_tutor_resource(
            client, admin_a, name="Tutor RBAC Serviço", email="tutor.rbac.servico@example.com"
        )
        pet = _create_pet_resource(client, admin_a, tutor["id"], name="Pet RBAC Serviço")

        second_professional_response = client.post(
            "/api/v1/users",
            headers=admin_a,
            json={
                "name": "Profissional Dois RBAC",
                "email": "profissional.dois.rbac@example.com",
                "password": SEED_PASSWORD,
                "role": "professional",
            },
        )
        assert second_professional_response.status_code == 201, second_professional_response.text
        second_professional = second_professional_response.json()
        second_professional["tenant_id"] = str(seed.tenants["a"].id)
        second_professional_headers = auth_headers(second_professional)

        timezone_name = seed.tenants["a"].timezone
        today = today_in_timezone(timezone_name)
        timezone = ZoneInfo(timezone_name)
        first_start = datetime.combine(today, time(9, 0), tzinfo=timezone)
        second_start = datetime.combine(today, time(11, 0), tzinfo=timezone)
        first_appointment_id = uuid.uuid4()
        second_appointment_id = uuid.uuid4()
        db_session.add_all(
            [
                Appointment(
                    id=first_appointment_id,
                    tenant_id=seed.tenants["a"].id,
                    tutor_id=uuid.UUID(tutor["id"]),
                    pet_id=uuid.UUID(pet["id"]),
                    service_id=uuid.UUID(service["id"]),
                    professional_id=seed.users["a_professional"].id,
                    start_at=first_start,
                    duration_minutes=60,
                    status="agendado",
                    notes="Agendamento RBAC 1",
                ),
                Appointment(
                    id=second_appointment_id,
                    tenant_id=seed.tenants["a"].id,
                    tutor_id=uuid.UUID(tutor["id"]),
                    pet_id=uuid.UUID(pet["id"]),
                    service_id=uuid.UUID(service["id"]),
                    professional_id=uuid.UUID(second_professional["id"]),
                    start_at=second_start,
                    duration_minutes=60,
                    status="agendado",
                    notes="Agendamento RBAC 2",
                ),
            ]
        )
        db_session.commit()
        first_appointment = {"id": str(first_appointment_id)}
        second_appointment = {"id": str(second_appointment_id)}

        service_id = uuid.UUID(service["id"])
        service_before = _snapshot_service(db_session, service_id)
        first_appointment_before = _snapshot_appointment(db_session, first_appointment_id)
        second_appointment_before = _snapshot_appointment(db_session, second_appointment_id)

        def assert_forbidden(
            headers: dict[str, str],
            method: str,
            path: str,
            payload: dict[str, object] | None,
        ) -> None:
            kwargs: dict[str, Any] = {"headers": headers}
            if payload is not None:
                kwargs["json"] = payload
            response = client.request(method, path, **kwargs)
            body = _assert_error(response, 403, "FORBIDDEN")
            assert body["message"] == "Você não tem permissão para esta operação."
            _assert_no_internal_details(response)

        for method, path, payload in [
            ("POST", "/api/v1/services", _service_payload(name="Serviço Proibido")),
            ("PATCH", f"/api/v1/services/{service['id']}", {"name": "Nome Proibido"}),
            ("POST", f"/api/v1/services/{service['id']}/deactivate", None),
            ("POST", f"/api/v1/services/{service['id']}/reactivate", None),
        ]:
            assert_forbidden(attendant_a, method, path, payload)

        assert client.get("/api/v1/services", headers=attendant_a).status_code == 200
        assert (
            client.get(f"/api/v1/services/{service['id']}", headers=attendant_a).status_code == 200
        )

        professional_create_payload = _appointment_payload(
            tutor["id"],
            pet["id"],
            service["id"],
            str(seed.users["a_professional"].id),
            start_at=datetime.combine(today, time(15, 0), tzinfo=timezone).isoformat(),
        )
        for method, path, payload in [
            ("GET", "/api/v1/services", None),
            ("GET", f"/api/v1/services/{service['id']}", None),
            (
                "POST",
                "/api/v1/services",
                _service_payload(name="Serviço Proibido Profissional"),
            ),
            (
                "PATCH",
                f"/api/v1/services/{service['id']}",
                {"name": "Nome Proibido Profissional"},
            ),
            ("POST", f"/api/v1/services/{service['id']}/deactivate", None),
            ("POST", f"/api/v1/services/{service['id']}/reactivate", None),
            ("POST", "/api/v1/appointments", professional_create_payload),
        ]:
            assert_forbidden(professional_headers, method, path, payload)

        assert _snapshot_service(db_session, service_id) == service_before
        assert _snapshot_appointment(db_session, first_appointment_id) == first_appointment_before
        assert _snapshot_appointment(db_session, second_appointment_id) == second_appointment_before
        assert db_session.scalar(select(func.count()).select_from(Service)) == 1
        assert db_session.scalar(select(func.count()).select_from(Appointment)) == 2

        own_list = client.get("/api/v1/appointments", headers=professional_headers)
        assert own_list.status_code == 200, own_list.text
        own_list_body = own_list.json()
        assert own_list_body["total"] == 1
        assert [item["id"] for item in own_list_body["items"]] == [first_appointment["id"]]

        for params in (
            {"professional_id": second_professional["id"]},
            {
                "date": today.isoformat(),
                "professional_id": second_professional["id"],
            },
            {"date": (today - timedelta(days=1)).isoformat()},
            {"date": (today + timedelta(days=1)).isoformat()},
        ):
            response = client.get(
                "/api/v1/appointments", headers=professional_headers, params=params
            )
            body = _assert_error(response, 403, "FORBIDDEN")
            assert body["message"] == "Você não tem permissão para esta operação."
            _assert_no_internal_details(response)

        own_detail = client.get(
            f"/api/v1/appointments/{first_appointment['id']}",
            headers=professional_headers,
        )
        assert own_detail.status_code == 200, own_detail.text
        assert own_detail.json()["id"] == first_appointment["id"]

        other_detail = client.get(
            f"/api/v1/appointments/{second_appointment['id']}",
            headers=professional_headers,
        )
        other_detail_body = _assert_error(other_detail, 403, "FORBIDDEN")
        assert other_detail_body["message"] == "Você não tem permissão para esta operação."
        assert pet["name"] not in other_detail.text
        assert tutor["name"] not in other_detail.text

        other_status_update = client.patch(
            f"/api/v1/appointments/{second_appointment['id']}/status",
            headers=professional_headers,
            json={"status": "em_atendimento"},
        )
        other_status_body = _assert_error(other_status_update, 403, "FORBIDDEN")
        assert other_status_body["message"] == "Você não tem permissão para esta operação."
        assert _snapshot_appointment(db_session, second_appointment_id) == second_appointment_before

        own_status_update = client.patch(
            f"/api/v1/appointments/{first_appointment['id']}/status",
            headers=professional_headers,
            json={"status": "em_atendimento"},
        )
        assert own_status_update.status_code == 200, own_status_update.text
        assert own_status_update.json()["status"] == "em_atendimento"
        db_session.expire_all()
        assert db_session.get(Appointment, first_appointment_id).status == "em_atendimento"

        second_own_detail = client.get(
            f"/api/v1/appointments/{second_appointment['id']}",
            headers=second_professional_headers,
        )
        assert second_own_detail.status_code == 200, second_own_detail.text
        second_own_update = client.patch(
            f"/api/v1/appointments/{second_appointment['id']}/status",
            headers=second_professional_headers,
            json={"status": "em_atendimento"},
        )
        assert second_own_update.status_code == 200, second_own_update.text
        assert second_own_update.json()["status"] == "em_atendimento"

        attendant_list = client.get(
            "/api/v1/appointments",
            headers=attendant_a,
            params={"date": today.isoformat()},
        )
        assert attendant_list.status_code == 200, attendant_list.text
        assert attendant_list.json()["total"] == 2
        assert {item["id"] for item in attendant_list.json()["items"]} == {
            first_appointment["id"],
            second_appointment["id"],
        }

        attendant_status_update = client.patch(
            f"/api/v1/appointments/{second_appointment['id']}/status",
            headers=attendant_a,
            json={"status": "cancelado"},
        )
        assert attendant_status_update.status_code == 200, attendant_status_update.text
        assert attendant_status_update.json()["status"] == "cancelado"
        db_session.expire_all()
        assert db_session.get(Appointment, second_appointment_id).status == "cancelado"
        assert db_session.scalar(select(func.count()).select_from(Service)) == 1


class TestAdminRbac:
    @pytest.mark.parametrize("actor_key", ["a_attendant", "a_professional"])
    def test_non_admin_roles_receive_403_on_all_user_and_tenant_admin_routes(
        self, client, seed, auth_headers, db_session, actor_key
    ) -> None:
        actor = seed.users[actor_key]
        headers = auth_headers(actor)
        target = seed.users["a_attendant"]
        before_users = _snapshot_users(db_session, seed.tenants["a"].id)
        before_total_users = int(db_session.scalar(select(func.count()).select_from(User)) or 0)

        operations: list[tuple[str, str, dict[str, object] | None]] = [
            ("GET", "/api/v1/tenant", None),
            ("PATCH", "/api/v1/tenant", {"name": "Nome Indevido"}),
            ("GET", "/api/v1/users", None),
            ("GET", "/api/v1/users?include_inactive=true", None),
            (
                "POST",
                "/api/v1/users",
                _user_payload(email=f"rbac.{actor_key}@example.com", role="admin"),
            ),
            ("GET", f"/api/v1/users/{target.id}", None),
            (
                "PATCH",
                f"/api/v1/users/{target.id}",
                {"name": "Nome Indevido", "role": "admin"},
            ),
            ("POST", f"/api/v1/users/{target.id}/deactivate", None),
            ("POST", f"/api/v1/users/{target.id}/reactivate", None),
            ("POST", f"/api/v1/users/{target.id}/reset-password", None),
        ]

        for method, path, payload in operations:
            kwargs: dict[str, Any] = {"headers": headers}
            if payload is not None:
                kwargs["json"] = payload
            response = client.request(method, path, **kwargs)
            body = _assert_error(response, 403, "FORBIDDEN")
            assert body["message"] == "Você não tem permissão para esta operação."
            _assert_no_internal_details(response)

        assert _snapshot_users(db_session, seed.tenants["a"].id) == before_users
        db_session.expire_all()
        after_total_users = int(db_session.scalar(select(func.count()).select_from(User)) or 0)
        assert after_total_users == before_total_users
        assert (
            db_session.scalars(select(User).where(User.email.like("rbac.%@example.com"))).all()
            == []
        )

    @pytest.mark.parametrize(
        ("method", "path", "payload"),
        [
            ("GET", "/api/v1/auth/me", None),
            ("GET", "/api/v1/tenant", None),
            ("PATCH", "/api/v1/tenant", {"name": "Sem Token"}),
            ("GET", "/api/v1/users", None),
            (
                "POST",
                "/api/v1/users",
                _user_payload(email="sem.token@example.com"),
            ),
        ],
    )
    def test_protected_endpoints_require_authentication(
        self, client, seed, method, path, payload
    ) -> None:
        kwargs: dict[str, Any] = {}
        if payload is not None:
            kwargs["json"] = payload
        response = client.request(method, path, **kwargs)
        body = _assert_error(response, 401, "AUTHENTICATION_REQUIRED")
        assert body["message"] == "Autenticação necessária."
        _assert_no_internal_details(response)

    def test_protected_user_id_routes_require_authentication(self, client, seed) -> None:
        target = seed.users["a_attendant"]
        for method, path in (
            ("GET", f"/api/v1/users/{target.id}"),
            ("PATCH", f"/api/v1/users/{target.id}"),
            ("POST", f"/api/v1/users/{target.id}/deactivate"),
            ("POST", f"/api/v1/users/{target.id}/reactivate"),
            ("POST", f"/api/v1/users/{target.id}/reset-password"),
        ):
            response = client.request(method, path)
            _assert_error(response, 401, "AUTHENTICATION_REQUIRED")


class TestJwtAndSessionSecurity:
    def test_missing_malformed_expired_tampered_and_unknown_tokens_are_rejected(
        self, client, seed, settings, auth_headers
    ) -> None:
        missing = client.get("/api/v1/auth/me")
        _assert_error(missing, 401, "AUTHENTICATION_REQUIRED")

        for header in ("Basic abc", "Bearer", "Bearer   "):
            malformed = client.get("/api/v1/auth/me", headers={"Authorization": header})
            _assert_error(malformed, 401, "AUTHENTICATION_REQUIRED")

        garbage = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalido"})
        _assert_error(garbage, 401, "INVALID_TOKEN")

        valid_headers = auth_headers(seed.users["a_admin"])
        valid_token = valid_headers["Authorization"].removeprefix("Bearer ")
        tampered = valid_token[:-1] + ("A" if valid_token[-1] != "A" else "B")
        tampered_response = client.get(
            "/api/v1/auth/me", headers={"Authorization": f"Bearer {tampered}"}
        )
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
            secret="segredo-errado-com-mais-de-32-bytes-0001",
            ttl_minutes=60,
        )
        wrong_secret = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {wrong_secret_token}"},
        )
        _assert_error(wrong_secret, 401, "INVALID_TOKEN")

        now = int(datetime.now(UTC).timestamp())
        payload = {
            "sub": str(seed.users["a_admin"].id),
            "tenant_id": str(seed.tenants["a"].id),
            "role": "admin",
            "iat": now,
            "exp": now + 3600,
        }
        missing_jti_token = jwt.encode(payload, settings.jwt_secret, algorithm="HS256")
        missing_jti = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {missing_jti_token}"},
        )
        _assert_error(missing_jti, 401, "INVALID_TOKEN")

        unsigned_token = jwt.encode(payload, key=None, algorithm="none")
        unsigned = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {unsigned_token}"},
        )
        _assert_error(unsigned, 401, "INVALID_TOKEN")

        for response in (
            garbage,
            tampered_response,
            expired,
            wrong_secret,
            missing_jti,
            unsigned,
        ):
            assert response.json()["message"] == "Token inválido ou expirado."
            _assert_no_internal_details(response)

    def test_token_claims_must_match_database_user_tenant_and_role(
        self, client, seed, settings
    ) -> None:
        a_admin = seed.users["a_admin"]
        b_admin = seed.users["b_admin"]
        a_attendant = seed.users["a_attendant"]

        invalid_tokens = [
            create_access_token(
                subject=str(a_admin.id),
                tenant_id=str(seed.tenants["b"].id),
                role="admin",
                secret=settings.jwt_secret,
            ),
            create_access_token(
                subject=str(b_admin.id),
                tenant_id=str(seed.tenants["a"].id),
                role="admin",
                secret=settings.jwt_secret,
            ),
            create_access_token(
                subject=str(a_attendant.id),
                tenant_id=str(seed.tenants["a"].id),
                role="admin",
                secret=settings.jwt_secret,
            ),
            create_access_token(
                subject=str(a_admin.id),
                tenant_id=str(seed.tenants["a"].id),
                role="professional",
                secret=settings.jwt_secret,
            ),
            create_access_token(
                subject=str(uuid.uuid4()),
                tenant_id=str(seed.tenants["a"].id),
                role="admin",
                secret=settings.jwt_secret,
            ),
        ]
        for token in invalid_tokens:
            response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
            _assert_error(response, 401, "INVALID_TOKEN")
            restricted = client.get("/api/v1/users", headers={"Authorization": f"Bearer {token}"})
            _assert_error(restricted, 401, "INVALID_TOKEN")

        b_token = create_access_token(
            subject=str(b_admin.id),
            tenant_id=str(b_admin.tenant_id),
            role="admin",
            secret=settings.jwt_secret,
        )
        own_identity = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {b_token}"})
        assert own_identity.status_code == 200, own_identity.text
        assert own_identity.json()["email"] == b_admin.email

    def test_role_change_invalidates_existing_token(self, client, seed, auth_headers) -> None:
        admin_headers = auth_headers(seed.users["a_admin"])
        attendant = seed.users["a_attendant"]

        login = client.post(
            "/api/v1/auth/login",
            json={"email": attendant.email, "password": seed.password},
        )
        assert login.status_code == 200, login.text
        old_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        changed = client.patch(
            f"/api/v1/users/{attendant.id}",
            headers=admin_headers,
            json={"role": "professional"},
        )
        assert changed.status_code == 200, changed.text
        assert changed.json()["role"] == "professional"

        old_token = client.get("/api/v1/auth/me", headers=old_headers)
        _assert_error(old_token, 401, "INVALID_TOKEN")

        new_login = client.post(
            "/api/v1/auth/login",
            json={"email": attendant.email, "password": seed.password},
        )
        assert new_login.status_code == 200, new_login.text
        assert new_login.json()["user"]["role"] == "professional"
        new_headers = {"Authorization": f"Bearer {new_login.json()['access_token']}"}
        me = client.get("/api/v1/auth/me", headers=new_headers)
        assert me.status_code == 200, me.text
        assert me.json()["role"] == "professional"

    def test_deactivated_user_token_and_login_are_rejected(
        self, client, seed, auth_headers
    ) -> None:
        admin_headers = auth_headers(seed.users["a_admin"])
        attendant = seed.users["a_attendant"]

        login = client.post(
            "/api/v1/auth/login",
            json={"email": attendant.email, "password": seed.password},
        )
        assert login.status_code == 200, login.text
        user_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        deactivated = client.post(
            f"/api/v1/users/{attendant.id}/deactivate",
            headers=admin_headers,
        )
        assert deactivated.status_code == 200, deactivated.text

        for path in ("/api/v1/auth/me", "/api/v1/users", "/api/v1/tenant"):
            response = client.get(path, headers=user_headers)
            _assert_error(response, 401, "INVALID_TOKEN")

        relogin = client.post(
            "/api/v1/auth/login",
            json={"email": attendant.email, "password": seed.password},
        )
        body = _assert_error(relogin, 401, "INVALID_CREDENTIALS")
        assert body["message"] == "E-mail ou senha inválidos."

        reactivated = client.post(
            f"/api/v1/users/{attendant.id}/reactivate",
            headers=admin_headers,
        )
        assert reactivated.status_code == 200, reactivated.text
        fresh_login = client.post(
            "/api/v1/auth/login",
            json={"email": attendant.email, "password": seed.password},
        )
        assert fresh_login.status_code == 200, fresh_login.text

    def test_password_change_gate_allows_only_me_and_change_password(
        self, client, seed, auth_headers
    ) -> None:
        admin_headers = auth_headers(seed.users["a_admin"])
        attendant = seed.users["a_attendant"]

        reset = client.post(
            f"/api/v1/users/{attendant.id}/reset-password",
            headers=admin_headers,
        )
        assert reset.status_code == 200, reset.text
        temporary_password = reset.json()["temporary_password"]

        login = client.post(
            "/api/v1/auth/login",
            json={"email": attendant.email, "password": temporary_password},
        )
        assert login.status_code == 200, login.text
        assert login.json()["must_change_password"] is True
        token_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        me = client.get("/api/v1/auth/me", headers=token_headers)
        assert me.status_code == 200, me.text
        assert me.json()["must_change_password"] is True

        wrong_current = client.post(
            "/api/v1/auth/change-password",
            headers=token_headers,
            json={
                "current_password": seed.password,
                "new_password": "OutraSenhaForte123!",
            },
        )
        body = _assert_error(wrong_current, 422, "VALIDATION_ERROR")
        assert any(error["field"] == "current_password" for error in body["errors"])

        blocked_operations: list[tuple[str, str, dict[str, object] | None]] = [
            ("GET", "/api/v1/tenant", None),
            ("PATCH", "/api/v1/tenant", {"name": "Bloqueado"}),
            ("GET", "/api/v1/users", None),
            ("GET", "/api/v1/tutors", None),
            ("POST", "/api/v1/tutors", _tutor_payload()),
            ("GET", f"/api/v1/tutors/{uuid.uuid4()}/history", None),
            ("GET", f"/api/v1/pets/{uuid.uuid4()}", None),
            ("GET", "/api/v1/services", None),
            ("POST", "/api/v1/services", _service_payload()),
            ("GET", f"/api/v1/services/{uuid.uuid4()}", None),
            ("GET", "/api/v1/appointments", None),
            (
                "POST",
                "/api/v1/appointments",
                _appointment_payload(
                    str(uuid.uuid4()),
                    str(uuid.uuid4()),
                    str(uuid.uuid4()),
                    str(uuid.uuid4()),
                ),
            ),
            ("GET", f"/api/v1/appointments/{uuid.uuid4()}", None),
            (
                "PATCH",
                f"/api/v1/appointments/{uuid.uuid4()}/status",
                {"status": "em_atendimento"},
            ),
            (
                "POST",
                "/api/v1/users",
                _user_payload(email="bloqueado@example.com"),
            ),
            ("GET", f"/api/v1/users/{attendant.id}", None),
            ("POST", f"/api/v1/users/{attendant.id}/deactivate", None),
            ("POST", f"/api/v1/users/{attendant.id}/reset-password", None),
        ]
        for method, path, payload in blocked_operations:
            kwargs: dict[str, Any] = {"headers": token_headers}
            if payload is not None:
                kwargs["json"] = payload
            response = client.request(method, path, **kwargs)
            body = _assert_error(response, 403, "PASSWORD_CHANGE_REQUIRED")
            assert "Troca de senha" in body["message"]
            _assert_no_internal_details(response)

        new_password = "SenhaDefinitiva123!"
        changed = client.post(
            "/api/v1/auth/change-password",
            headers=token_headers,
            json={
                "current_password": temporary_password,
                "new_password": new_password,
            },
        )
        assert changed.status_code == 204, changed.text
        assert changed.content == b""

        me_after = client.get("/api/v1/auth/me", headers=token_headers)
        assert me_after.status_code == 200, me_after.text
        assert me_after.json()["must_change_password"] is False

        forbidden_by_role = client.get("/api/v1/users", headers=token_headers)
        _assert_error(forbidden_by_role, 403, "FORBIDDEN")

        public_health = client.get("/health", headers=token_headers)
        assert public_health.status_code == 200
        assert public_health.json() == {"status": "ok"}


def _us4_product_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": "Produto Isolamento",
        "sku": f"ISO-{uuid.uuid4().hex[:8]}",
        "category": "Rações",
        "price": "19.90",
        "stock_quantity": 4,
        "minimum_stock": 1,
    }
    payload.update(overrides)
    return payload


def _us4_create_product(client, headers, **overrides: object) -> dict[str, Any]:
    response = client.post(
        "/api/v1/products", headers=headers, json=_us4_product_payload(**overrides)
    )
    assert response.status_code == 201, response.text
    return response.json()


def _us4_completed_appointment(
    client,
    headers,
    tutor_id: str,
    pet_id: str,
    service_id: str,
    professional_id: str | uuid.UUID,
    start_at: str,
) -> dict[str, Any]:
    appointment = _create_appointment_resource(
        client,
        headers,
        tutor_id,
        pet_id,
        service_id,
        professional_id,
        start_at=start_at,
    )
    for target in ("em_atendimento", "concluido"):
        transition = client.patch(
            f"/api/v1/appointments/{appointment['id']}/status",
            headers=headers,
            json={"status": target},
        )
        assert transition.status_code == 200, transition.text
        appointment = transition.json()
    return appointment


def _us4_created_completed_appointment(
    client,
    headers,
    service_id: str,
    professional_id: str | uuid.UUID,
    start_at: str,
    *,
    tutor_name: str = "Tutor Isolamento",
    pet_name: str = "Pet Isolamento",
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    tutor = _create_tutor_resource(
        client,
        headers,
        name=tutor_name,
        email=f"tutor.{uuid.uuid4().hex[:8]}@example.com",
    )
    pet = _create_pet_resource(client, headers, tutor["id"], name=pet_name)
    appointment = _us4_completed_appointment(
        client,
        headers,
        tutor["id"],
        pet["id"],
        service_id,
        professional_id,
        start_at,
    )
    return tutor, pet, appointment


def _us4_create_sale(client, headers, payload: dict[str, object]) -> dict[str, Any]:
    response = client.post("/api/v1/sales", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


class TestProductStockSaleIsolation:
    def test_foreign_tenant_product_stock_sale_and_cancel_ids_return_404(
        self, client, seed, auth_headers, db_session
    ) -> None:
        admin_a = auth_headers(seed.users["a_admin"])
        attendant_a = auth_headers(seed.users["a_attendant"])
        admin_b = auth_headers(seed.users["b_admin"])

        b_product = _us4_create_product(
            client,
            admin_b,
            name="Produto Secreto B",
            sku="SECRET-B-1",
            price="25.00",
            stock_quantity=4,
        )
        b_service = _create_service_resource(client, admin_b, name="Serviço Secreto B")
        b_tutor, b_pet, b_appointment = _us4_created_completed_appointment(
            client,
            admin_b,
            b_service["id"],
            seed.users["b_professional"].id,
            "2030-09-01T09:00:00-03:00",
            tutor_name="Tutor Secreto B",
            pet_name="Pet Secreto B",
        )
        b_sale = _us4_create_sale(
            client,
            admin_b,
            {
                "payment_method": "pix",
                "items": [
                    {
                        "item_type": "product",
                        "product_id": b_product["id"],
                        "quantity": 1,
                    }
                ],
            },
        )
        a_product = _us4_create_product(
            client, admin_a, name="Produto Público A", sku="PUBLIC-A-1", stock_quantity=3
        )

        db_session.expire_all()
        b_product_before = db_session.get(Product, uuid.UUID(b_product["id"]))
        b_sale_before = db_session.get(Sale, uuid.UUID(b_sale["id"]))
        assert b_product_before is not None and b_sale_before is not None
        product_snapshot = (
            b_product_before.tenant_id,
            b_product_before.name,
            b_product_before.sku,
            b_product_before.category,
            b_product_before.price,
            b_product_before.stock_quantity,
            b_product_before.minimum_stock,
            b_product_before.is_active,
            b_product_before.updated_at,
        )
        sale_snapshot = (
            b_sale_before.tenant_id,
            b_sale_before.tutor_id,
            b_sale_before.pet_id,
            b_sale_before.payment_method,
            b_sale_before.total_amount,
            b_sale_before.status,
            b_sale_before.created_by_user_id,
            b_sale_before.created_at,
            b_sale_before.cancelled_at,
            b_sale_before.cancelled_by_user_id,
            b_sale_before.updated_at,
        )
        assert b_product_before.stock_quantity == 3
        assert b_sale_before.status == "finalizada"
        db_session.expire_all()
        counts_before = (
            db_session.scalar(select(func.count()).select_from(Product)),
            db_session.scalar(select(func.count()).select_from(Sale)),
            db_session.scalar(select(func.count()).select_from(SaleItem)),
            db_session.scalar(select(func.count()).select_from(StockMovement)),
            db_session.scalar(select(func.count()).select_from(FinancialEntry)),
        )
        assert counts_before == (2, 1, 1, 1, 1)

        operations: list[tuple[dict[str, str], str, str, dict[str, object] | None]] = [
            (admin_a, "GET", f"/api/v1/products/{b_product['id']}", None),
            (
                admin_a,
                "PATCH",
                f"/api/v1/products/{b_product['id']}",
                {"name": "Produto Invadido", "price": "1.00"},
            ),
            (admin_a, "POST", f"/api/v1/products/{b_product['id']}/deactivate", None),
            (admin_a, "POST", f"/api/v1/products/{b_product['id']}/reactivate", None),
            (attendant_a, "GET", f"/api/v1/products/{b_product['id']}", None),
            (admin_a, "GET", f"/api/v1/products/{b_product['id']}/stock-movements", None),
            (
                admin_a,
                "POST",
                f"/api/v1/products/{b_product['id']}/stock-movements",
                {"movement_type": "entry", "quantity_delta": 5, "reason": "Invasão"},
            ),
            (admin_a, "GET", f"/api/v1/sales/{b_sale['id']}", None),
            (attendant_a, "GET", f"/api/v1/sales/{b_sale['id']}", None),
            (admin_a, "POST", f"/api/v1/sales/{b_sale['id']}/cancel", None),
            (
                admin_a,
                "POST",
                "/api/v1/sales",
                {
                    "payment_method": "pix",
                    "items": [
                        {
                            "item_type": "product",
                            "product_id": b_product["id"],
                            "quantity": 1,
                        }
                    ],
                },
            ),
            (
                admin_a,
                "POST",
                "/api/v1/sales",
                {
                    "payment_method": "pix",
                    "items": [
                        {
                            "item_type": "service",
                            "appointment_id": b_appointment["id"],
                        }
                    ],
                },
            ),
            (
                admin_a,
                "POST",
                "/api/v1/sales",
                {
                    "tutor_id": b_tutor["id"],
                    "pet_id": b_pet["id"],
                    "payment_method": "pix",
                    "items": [
                        {
                            "item_type": "product",
                            "product_id": a_product["id"],
                            "quantity": 1,
                        }
                    ],
                },
            ),
            (admin_b, "GET", f"/api/v1/products/{a_product['id']}", None),
        ]
        for headers, method, path, payload in operations:
            kwargs: dict[str, Any] = {"headers": headers}
            if payload is not None:
                kwargs["json"] = payload
            response = client.request(method, path, **kwargs)
            body = _assert_error(response, 404, "NOT_FOUND")
            assert body["message"] == "Recurso não encontrado."
            assert "Secreto" not in response.text
            assert b_product["id"] not in response.text
            _assert_no_internal_details(response)

        db_session.expire_all()
        b_product_after = db_session.get(Product, uuid.UUID(b_product["id"]))
        b_sale_after = db_session.get(Sale, uuid.UUID(b_sale["id"]))
        assert b_product_after is not None and b_sale_after is not None
        assert (
            b_product_after.tenant_id,
            b_product_after.name,
            b_product_after.sku,
            b_product_after.category,
            b_product_after.price,
            b_product_after.stock_quantity,
            b_product_after.minimum_stock,
            b_product_after.is_active,
            b_product_after.updated_at,
        ) == product_snapshot
        assert (
            b_sale_after.tenant_id,
            b_sale_after.tutor_id,
            b_sale_after.pet_id,
            b_sale_after.payment_method,
            b_sale_after.total_amount,
            b_sale_after.status,
            b_sale_after.created_by_user_id,
            b_sale_after.created_at,
            b_sale_after.cancelled_at,
            b_sale_after.cancelled_by_user_id,
            b_sale_after.updated_at,
        ) == sale_snapshot
        db_session.expire_all()
        counts_after = (
            db_session.scalar(select(func.count()).select_from(Product)),
            db_session.scalar(select(func.count()).select_from(Sale)),
            db_session.scalar(select(func.count()).select_from(SaleItem)),
            db_session.scalar(select(func.count()).select_from(StockMovement)),
            db_session.scalar(select(func.count()).select_from(FinancialEntry)),
        )
        assert counts_after == counts_before

        b_product_view = client.get(f"/api/v1/products/{b_product['id']}", headers=admin_b)
        assert b_product_view.status_code == 200
        assert b_product_view.json() == {**b_product, "stock_quantity": 3}
        b_sale_view = client.get(f"/api/v1/sales/{b_sale['id']}", headers=admin_b)
        assert b_sale_view.status_code == 200
        assert b_sale_view.json() == b_sale

    def test_product_listing_and_client_tenant_id_are_scoped_and_rejected(
        self, client, seed, auth_headers
    ) -> None:
        admin_a = auth_headers(seed.users["a_admin"])
        attendant_a = auth_headers(seed.users["a_attendant"])
        admin_b = auth_headers(seed.users["b_admin"])

        a_first = _us4_create_product(client, admin_a, name="Produto Ativo A", sku="ISO-A-1")
        a_second = _us4_create_product(client, admin_a, name="Produto Inativo A", sku="ISO-A-2")
        deactivated = client.post(f"/api/v1/products/{a_second['id']}/deactivate", headers=admin_a)
        assert deactivated.status_code == 200, deactivated.text
        b_product = _us4_create_product(client, admin_b, name="Produto Ativo B", sku="ISO-B-1")

        active_a = client.get("/api/v1/products", headers=admin_a)
        assert active_a.status_code == 200, active_a.text
        active_body = active_a.json()
        assert active_body["total"] == 1
        assert [item["id"] for item in active_body["items"]] == [a_first["id"]]
        assert b_product["id"] not in active_a.text

        attendant_active = client.get("/api/v1/products", headers=attendant_a)
        assert attendant_active.status_code == 200, attendant_active.text
        assert [item["id"] for item in attendant_active.json()["items"]] == [a_first["id"]]

        full_a = client.get("/api/v1/products?include_inactive=true", headers=admin_a)
        assert full_a.status_code == 200, full_a.text
        full_body = full_a.json()
        assert full_body["total"] == 2
        assert {item["id"] for item in full_body["items"]} == {
            a_first["id"],
            a_second["id"],
        }
        assert b_product["id"] not in full_a.text

        full_b = client.get("/api/v1/products?include_inactive=true", headers=admin_b)
        assert full_b.status_code == 200, full_b.text
        assert [item["id"] for item in full_b.json()["items"]] == [b_product["id"]]

        foreign_tenant_id = str(seed.tenants["b"].id)
        for response in (
            client.get(f"/api/v1/products?tenant_id={foreign_tenant_id}", headers=admin_a),
            client.get(
                "/api/v1/products",
                headers={**admin_a, "X-Tenant-Id": foreign_tenant_id},
            ),
            client.post(
                "/api/v1/products",
                headers=admin_a,
                json=_us4_product_payload(name="Proibido", tenant_id=foreign_tenant_id),
            ),
            client.post(
                "/api/v1/sales",
                headers=admin_a,
                json={
                    "payment_method": "cash",
                    "tenant_id": foreign_tenant_id,
                    "items": [
                        {
                            "item_type": "product",
                            "product_id": a_first["id"],
                            "quantity": 1,
                        }
                    ],
                },
            ),
        ):
            body = _assert_error(response, 422, "VALIDATION_ERROR")
            assert body["errors"]
            assert foreign_tenant_id not in response.text
            _assert_no_internal_details(response)

        a_still = client.get(f"/api/v1/products/{a_first['id']}", headers=admin_a)
        assert a_still.status_code == 200
        assert a_still.json() == a_first

    def test_us4_rbac_matrix_and_no_side_effects_for_forbidden_roles(
        self, client, seed, auth_headers, db_session
    ) -> None:
        admin_a = auth_headers(seed.users["a_admin"])
        attendant_a = auth_headers(seed.users["a_attendant"])
        professional_a = auth_headers(seed.users["a_professional"])

        product = _us4_create_product(
            client,
            admin_a,
            name="Produto RBAC",
            sku="ISO-RBAC-1",
            price="30.00",
            stock_quantity=5,
        )
        service = _create_service_resource(client, admin_a, name="Serviço RBAC")
        _, _, appointment = _us4_created_completed_appointment(
            client,
            admin_a,
            service["id"],
            seed.users["a_professional"].id,
            "2030-09-02T09:00:00-03:00",
        )
        sale = _us4_create_sale(
            client,
            attendant_a,
            {
                "payment_method": "pix",
                "items": [
                    {
                        "item_type": "product",
                        "product_id": product["id"],
                        "quantity": 1,
                    }
                ],
            },
        )
        cancel_url = f"/api/v1/sales/{sale['id']}/cancel"
        product_url = f"/api/v1/products/{product['id']}"

        attendant_forbidden: list[tuple[str, str, dict[str, object] | None]] = [
            ("POST", "/api/v1/products", _us4_product_payload(name="Proibido")),
            ("PATCH", product_url, {"name": "Proibido"}),
            ("POST", f"{product_url}/deactivate", None),
            ("POST", f"{product_url}/reactivate", None),
            ("GET", f"{product_url}/stock-movements", None),
            (
                "POST",
                f"{product_url}/stock-movements",
                {"movement_type": "entry", "quantity_delta": 1, "reason": "Proibido"},
            ),
            ("GET", "/api/v1/products?include_inactive=true", None),
            ("POST", cancel_url, None),
        ]
        for method, path, payload in attendant_forbidden:
            kwargs: dict[str, Any] = {"headers": attendant_a}
            if payload is not None:
                kwargs["json"] = payload
            response = client.request(method, path, **kwargs)
            body = _assert_error(response, 403, "FORBIDDEN")
            assert body["message"] == "Você não tem permissão para esta operação."
            _assert_no_internal_details(response)

        for path in (
            "/api/v1/products",
            product_url,
            f"/api/v1/sales/{sale['id']}",
        ):
            response = client.get(path, headers=attendant_a)
            assert response.status_code == 200, response.text

        attendant_sale = client.post(
            "/api/v1/sales",
            headers=attendant_a,
            json={
                "payment_method": "cash",
                "items": [
                    {
                        "item_type": "product",
                        "product_id": product["id"],
                        "quantity": 1,
                    }
                ],
            },
        )
        assert attendant_sale.status_code == 201, attendant_sale.text
        assert _db_product_stock_for_security(db_session, product["id"]) == 3

        professional_forbidden: list[tuple[str, str, dict[str, object] | None]] = [
            ("GET", "/api/v1/products", None),
            ("GET", product_url, None),
            ("POST", "/api/v1/products", _us4_product_payload(name="Proibido P")),
            ("PATCH", product_url, {"name": "Proibido P"}),
            ("POST", f"{product_url}/deactivate", None),
            ("POST", f"{product_url}/reactivate", None),
            ("GET", f"{product_url}/stock-movements", None),
            (
                "POST",
                f"{product_url}/stock-movements",
                {"movement_type": "entry", "quantity_delta": 1, "reason": "Proibido"},
            ),
            (
                "POST",
                "/api/v1/sales",
                {
                    "payment_method": "cash",
                    "items": [
                        {
                            "item_type": "product",
                            "product_id": product["id"],
                            "quantity": 1,
                        }
                    ],
                },
            ),
            ("GET", f"/api/v1/sales/{sale['id']}", None),
            ("POST", cancel_url, None),
        ]
        for method, path, payload in professional_forbidden:
            kwargs = {"headers": professional_a}
            if payload is not None:
                kwargs["json"] = payload
            response = client.request(method, path, **kwargs)
            body = _assert_error(response, 403, "FORBIDDEN")
            assert body["message"] == "Você não tem permissão para esta operação."
            _assert_no_internal_details(response)

        db_session.expire_all()
        product_after_forbidden = _db_product_stock_for_security(db_session, product["id"])
        assert product_after_forbidden == 3
        first_sale_db = db_session.get(Sale, uuid.UUID(sale["id"]))
        assert first_sale_db is not None and first_sale_db.status == "finalizada"
        assert db_session.scalar(select(func.count()).select_from(Sale)) == 2
        assert db_session.scalar(select(func.count()).select_from(StockMovement)) == 2
        assert db_session.scalar(select(func.count()).select_from(FinancialEntry)) == 2
        second_sale_db = db_session.get(Sale, uuid.UUID(attendant_sale.json()["id"]))
        assert second_sale_db is not None and second_sale_db.status == "finalizada"

        cancelled = client.post(cancel_url, headers=admin_a)
        assert cancelled.status_code == 200, cancelled.text
        assert cancelled.json()["status"] == "cancelada"
        assert _db_product_stock_for_security(db_session, product["id"]) == 4
        second_cancelled = client.post(
            f"/api/v1/sales/{attendant_sale.json()['id']}/cancel", headers=admin_a
        )
        assert second_cancelled.status_code == 200, second_cancelled.text
        assert _db_product_stock_for_security(db_session, product["id"]) == 5
        db_session.expire_all()
        assert db_session.scalar(select(func.count()).select_from(StockMovement)) == 4
        assert db_session.scalar(select(func.count()).select_from(FinancialEntry)) == 4


def _db_product_stock_for_security(db_session, product_id: str) -> int:
    db_session.expire_all()
    product = db_session.get(Product, uuid.UUID(product_id))
    assert product is not None
    return product.stock_quantity


def _insert_financial_sale_for_security(
    db_session,
    *,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID,
    amount: str,
    occurred_at: datetime,
    cancelled: bool = False,
) -> uuid.UUID:
    sale_id = uuid.uuid4()
    sale = Sale(
        id=sale_id,
        tenant_id=tenant_id,
        tutor_id=None,
        pet_id=None,
        payment_method="pix",
        total_amount=Decimal(amount),
        status="cancelada" if cancelled else "finalizada",
        created_by_user_id=user_id,
        created_at=occurred_at,
        updated_at=occurred_at,
        cancelled_at=occurred_at if cancelled else None,
        cancelled_by_user_id=user_id if cancelled else None,
    )
    db_session.add(sale)
    db_session.flush()
    return sale_id


class TestFinancialIsolation:
    def test_financial_rbac_denies_attendant_and_professional(
        self, client, seed, auth_headers, db_session
    ) -> None:
        admin_a = auth_headers(seed.users["a_admin"])
        attendant_a = auth_headers(seed.users["a_attendant"])
        professional_a = auth_headers(seed.users["a_professional"])
        period = {"start_date": "2026-12-01", "end_date": "2026-12-31"}

        created = client.post(
            "/api/v1/financial/expenses",
            headers=admin_a,
            json={
                "description": "Despesa Admin",
                "category": "Utilidades",
                "amount": "75.00",
                "date": "2026-12-10",
            },
        )
        assert created.status_code == 201, created.text

        for headers in (attendant_a, professional_a):
            operations: list[
                tuple[str, str, dict[str, object] | None, dict[str, object] | None]
            ] = [
                (
                    "POST",
                    "/api/v1/financial/expenses",
                    {
                        "description": "Despesa Proibida",
                        "category": "Utilidades",
                        "amount": "10.00",
                        "date": "2026-12-10",
                    },
                    None,
                ),
                ("GET", "/api/v1/financial/entries", None, period),
                ("GET", "/api/v1/financial/summary", None, period),
            ]
            for method, path, payload, params in operations:
                kwargs: dict[str, Any] = {"headers": headers}
                if payload is not None:
                    kwargs["json"] = payload
                if params is not None:
                    kwargs["params"] = params
                response = client.request(method, path, **kwargs)
                body = _assert_error(response, 403, "FORBIDDEN")
                assert body["message"] == "Você não tem permissão para esta operação."
                _assert_no_internal_details(response)

        db_session.expire_all()
        assert db_session.scalar(select(func.count()).select_from(FinancialEntry)) == 1

        allowed_entries = client.get("/api/v1/financial/entries", headers=admin_a, params=period)
        assert allowed_entries.status_code == 200, allowed_entries.text
        allowed_summary = client.get("/api/v1/financial/summary", headers=admin_a, params=period)
        assert allowed_summary.status_code == 200, allowed_summary.text
        assert allowed_summary.json()["total_expense"] == "75.00"

    def test_financial_data_and_summaries_are_scoped_to_authenticated_tenant(
        self, client, seed, auth_headers, db_session
    ) -> None:
        admin_a = auth_headers(seed.users["a_admin"])
        admin_b = auth_headers(seed.users["b_admin"])

        expense_a_response = client.post(
            "/api/v1/financial/expenses",
            headers=admin_a,
            json={
                "description": "Despesa Pública A",
                "category": "Utilidades",
                "amount": "111.11",
                "date": "2026-12-15",
            },
        )
        assert expense_a_response.status_code == 201, expense_a_response.text
        expense_a = expense_a_response.json()

        expense_b_response = client.post(
            "/api/v1/financial/expenses",
            headers=admin_b,
            json={
                "description": "Despesa Secreta B",
                "category": "Utilidades",
                "amount": "333.33",
                "date": "2026-12-15",
            },
        )
        assert expense_b_response.status_code == 201, expense_b_response.text
        expense_b = expense_b_response.json()

        tenant_b_id = seed.tenants["b"].id
        user_b_id = seed.users["b_admin"].id
        sale_b_revenue = _insert_financial_sale_for_security(
            db_session,
            tenant_id=tenant_b_id,
            user_id=user_b_id,
            amount="777.00",
            occurred_at=datetime(2026, 12, 15, 15, 0, 0, tzinfo=UTC),
        )
        sale_b_reversal = _insert_financial_sale_for_security(
            db_session,
            tenant_id=tenant_b_id,
            user_id=user_b_id,
            amount="50.00",
            occurred_at=datetime(2026, 12, 16, 14, 0, 0, tzinfo=UTC),
            cancelled=True,
        )
        revenue_b_id = uuid.uuid4()
        reversal_b_id = uuid.uuid4()
        db_session.add_all(
            [
                FinancialEntry(
                    id=revenue_b_id,
                    tenant_id=tenant_b_id,
                    entry_type="revenue",
                    description="Receita Secreta B",
                    category=None,
                    amount=Decimal("777.00"),
                    occurred_at=datetime(2026, 12, 15, 15, 0, 0, tzinfo=UTC),
                    source_sale_id=sale_b_revenue,
                    created_by_user_id=user_b_id,
                    created_at=datetime(2026, 12, 15, 15, 0, 0, tzinfo=UTC),
                ),
                FinancialEntry(
                    id=reversal_b_id,
                    tenant_id=tenant_b_id,
                    entry_type="reversal",
                    description="Estorno Secreto B",
                    category=None,
                    amount=Decimal("50.00"),
                    occurred_at=datetime(2026, 12, 16, 14, 0, 0, tzinfo=UTC),
                    source_sale_id=sale_b_reversal,
                    created_by_user_id=user_b_id,
                    created_at=datetime(2026, 12, 16, 14, 0, 0, tzinfo=UTC),
                ),
            ]
        )
        db_session.commit()

        december = {"start_date": "2026-12-01", "end_date": "2026-12-31"}
        day_15 = {"start_date": "2026-12-15", "end_date": "2026-12-15"}

        for period in (december, day_15):
            entries_a = client.get("/api/v1/financial/entries", headers=admin_a, params=period)
            assert entries_a.status_code == 200, entries_a.text
            entries_body = entries_a.json()
            assert entries_body["total"] == 1
            assert [item["id"] for item in entries_body["items"]] == [expense_a["id"]]
            for leaked in (
                expense_b["id"],
                str(revenue_b_id),
                str(reversal_b_id),
                "Despesa Secreta B",
                "Receita Secreta B",
                "Estorno Secreto B",
                "333.33",
                "777.00",
                "50.00",
            ):
                assert leaked not in entries_a.text

            summary_a = client.get("/api/v1/financial/summary", headers=admin_a, params=period)
            assert summary_a.status_code == 200, summary_a.text
            assert summary_a.json() == {
                "start_date": period["start_date"],
                "end_date": period["end_date"],
                "total_revenue": "0.00",
                "total_expense": "111.11",
                "balance": "-111.11",
            }
            for leaked in (
                expense_b["id"],
                str(revenue_b_id),
                str(reversal_b_id),
                "Despesa Secreta B",
                "Receita Secreta B",
                "Estorno Secreto B",
                "333.33",
                "777.00",
                "50.00",
            ):
                assert leaked not in summary_a.text

        expected_a_entries = {
            "expense": [expense_a["id"]],
            "revenue": [],
            "reversal": [],
        }
        for entry_type, expected_ids in expected_a_entries.items():
            filtered = client.get(
                "/api/v1/financial/entries",
                headers=admin_a,
                params={**december, "entry_type": entry_type},
            )
            assert filtered.status_code == 200, filtered.text
            filtered_body = filtered.json()
            assert filtered_body["total"] == len(expected_ids)
            assert [item["id"] for item in filtered_body["items"]] == expected_ids
            for leaked in (
                expense_b["id"],
                str(revenue_b_id),
                str(reversal_b_id),
                "Secreta B",
                "333.33",
                "777.00",
            ):
                assert leaked not in filtered.text

        summary_b_december = client.get(
            "/api/v1/financial/summary", headers=admin_b, params=december
        )
        assert summary_b_december.status_code == 200, summary_b_december.text
        assert summary_b_december.json() == {
            "start_date": "2026-12-01",
            "end_date": "2026-12-31",
            "total_revenue": "727.00",
            "total_expense": "333.33",
            "balance": "393.67",
        }
        entries_b = client.get("/api/v1/financial/entries", headers=admin_b, params=december)
        assert entries_b.status_code == 200, entries_b.text
        assert entries_b.json()["total"] == 3
        assert {item["id"] for item in entries_b.json()["items"]} == {
            expense_b["id"],
            str(revenue_b_id),
            str(reversal_b_id),
        }

        foreign_tenant_id = str(tenant_b_id)
        rejected_requests = [
            client.get(
                "/api/v1/financial/entries",
                headers=admin_a,
                params={**december, "tenant_id": foreign_tenant_id},
            ),
            client.get(
                "/api/v1/financial/entries",
                headers={**admin_a, "X-Tenant-Id": foreign_tenant_id},
                params=december,
            ),
            client.get(
                "/api/v1/financial/summary",
                headers=admin_a,
                params={**december, "tenant_id": foreign_tenant_id},
            ),
            client.post(
                "/api/v1/financial/expenses",
                headers=admin_a,
                json={
                    "description": "Despesa Invasora",
                    "category": "Utilidades",
                    "amount": "1.00",
                    "date": "2026-12-15",
                    "tenant_id": foreign_tenant_id,
                },
            ),
        ]
        for response in rejected_requests:
            body = _assert_error(response, 422, "VALIDATION_ERROR")
            assert body["errors"]
            assert "Secreta B" not in response.text
            assert foreign_tenant_id not in response.text
            _assert_no_internal_details(response)

        db_session.expire_all()
        assert db_session.scalar(select(func.count()).select_from(FinancialEntry)) == 4
