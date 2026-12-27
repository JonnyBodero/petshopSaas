import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from threading import Barrier
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select

from app.core.time import today_in_timezone
from app.models import Appointment, Service, User

SEED_PASSWORD = "SenhaForte123!"


def _assert_error(response, status_code: int, code: str) -> dict[str, Any]:
    assert response.status_code == status_code, response.text
    body = response.json()
    assert body["code"] == code
    assert isinstance(body["message"], str) and body["message"]
    return body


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


def _tutor_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": "João Tutor",
        "phone": "+5511999999999",
        "email": "joao.agenda@example.com",
        "notes": "Prefere contato por WhatsApp",
    }
    payload.update(overrides)
    return payload


def _pet_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": "Rex",
        "species": "cachorro",
        "breed": "SRD",
        "size": "medium",
        "birth_date": "2022-05-10",
        "weight_kg": "12.50",
        "health_notes": "Alergia a shampoo com perfume",
    }
    payload.update(overrides)
    return payload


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
        "start_at": "2030-01-15T10:00:00-03:00",
        "notes": "Pet ansioso",
    }
    payload.update(overrides)
    return payload


def _create_tutor(client, headers: dict[str, str], **overrides: object) -> dict[str, Any]:
    response = client.post("/api/v1/tutors", headers=headers, json=_tutor_payload(**overrides))
    assert response.status_code == 201, response.text
    return response.json()


def _create_pet(
    client,
    headers: dict[str, str],
    tutor_id: str,
    **overrides: object,
) -> dict[str, Any]:
    response = client.post(
        f"/api/v1/tutors/{tutor_id}/pets",
        headers=headers,
        json=_pet_payload(**overrides),
    )
    assert response.status_code == 201, response.text
    return response.json()


def _create_service(client, headers: dict[str, str], **overrides: object) -> dict[str, Any]:
    response = client.post(
        "/api/v1/services",
        headers=headers,
        json=_service_payload(**overrides),
    )
    assert response.status_code == 201, response.text
    return response.json()


def _create_professional(
    client,
    admin_headers: dict[str, str],
    seed,
    *,
    email: str = "profissional.dois@example.com",
    name: str = "Profissional Dois",
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "name": name,
            "email": email,
            "password": SEED_PASSWORD,
            "role": "professional",
        },
    )
    assert response.status_code == 201, response.text
    created = response.json()
    created["tenant_id"] = str(seed.tenants["a"].id)
    return created


def _create_appointment(
    client,
    headers: dict[str, str],
    tutor_id: str,
    pet_id: str,
    service_id: str,
    professional_id: str | uuid.UUID,
    **overrides: object,
) -> dict[str, Any]:
    payload = _appointment_payload(
        tutor_id,
        pet_id,
        service_id,
        str(professional_id),
        **overrides,
    )
    response = client.post("/api/v1/appointments", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _booking_resources(
    client,
    seed,
    *,
    admin_headers: dict[str, str],
    attendant_headers: dict[str, str],
    service_overrides: dict[str, object] | None = None,
    tutor_overrides: dict[str, object] | None = None,
    pet_overrides: dict[str, object] | None = None,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    service = _create_service(client, admin_headers, **(service_overrides or {}))
    tutor = _create_tutor(client, attendant_headers, **(tutor_overrides or {}))
    pet = _create_pet(client, attendant_headers, tutor["id"], **(pet_overrides or {}))
    return service, tutor, pet


def _local_datetime(day: date, hour: int, minute: int, timezone_name: str) -> datetime:
    return datetime.combine(day, time(hour, minute), tzinfo=ZoneInfo(timezone_name))


def _insert_appointment_db(
    db_session,
    *,
    tenant_id: uuid.UUID,
    tutor_id: str,
    pet_id: str,
    service_id: str,
    professional_id: str | uuid.UUID,
    start_at: datetime,
    status: str = "agendado",
    duration_minutes: int = 60,
) -> dict[str, Any]:
    appointment = Appointment(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        tutor_id=uuid.UUID(tutor_id),
        pet_id=uuid.UUID(pet_id),
        service_id=uuid.UUID(service_id),
        professional_id=uuid.UUID(str(professional_id)),
        start_at=start_at,
        duration_minutes=duration_minutes,
        status=status,
        notes=None,
    )
    db_session.add(appointment)
    db_session.commit()
    return {"id": str(appointment.id)}


def _db_appointment(db_session, appointment_id: str) -> Appointment:
    db_session.expire_all()
    appointment = db_session.get(Appointment, uuid.UUID(appointment_id))
    assert appointment is not None
    return appointment


def test_service_crud_partial_update_validation_and_delete_returns_405(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant_headers = auth_headers(seed.users["a_attendant"])
    professional_headers = auth_headers(seed.users["a_professional"])

    created_response = client.post(
        "/api/v1/services",
        headers=admin_headers,
        json=_service_payload(name="  Banho Completo  "),
    )
    assert created_response.status_code == 201, created_response.text
    created = created_response.json()
    assert set(created.keys()) == {
        "id",
        "name",
        "estimated_duration_minutes",
        "price_small",
        "price_medium",
        "price_large",
        "is_active",
    }
    assert created["name"] == "Banho Completo"
    assert created["estimated_duration_minutes"] == 60
    assert created["price_small"] == "45.00"
    assert created["price_medium"] == "60.00"
    assert created["price_large"] == "80.00"
    assert created["is_active"] is True

    db_service = db_session.get(Service, uuid.UUID(created["id"]))
    assert db_service is not None
    assert db_service.tenant_id == seed.tenants["a"].id
    assert db_service.name == "Banho Completo"
    assert db_service.estimated_duration_minutes == 60
    assert db_service.price_small == Decimal("45.00")
    assert db_service.price_medium == Decimal("60.00")
    assert db_service.price_large == Decimal("80.00")
    assert db_service.is_active is True

    zero_price = _create_service(
        client,
        admin_headers,
        name="Tosa Higiênica",
        estimated_duration_minutes=30,
        price_small="0.00",
        price_medium="0.00",
        price_large="0.00",
    )
    assert zero_price["price_medium"] == "0.00"
    assert zero_price["is_active"] is True

    invalid_payloads: list[dict[str, object]] = [
        {
            "estimated_duration_minutes": 60,
            "price_small": "45.00",
            "price_medium": "60.00",
            "price_large": "80.00",
        },
        _service_payload(name=""),
        _service_payload(name="   "),
        _service_payload(name="x" * 121),
        _service_payload(estimated_duration_minutes=0),
        _service_payload(estimated_duration_minutes=-10),
        _service_payload(estimated_duration_minutes=True),
        _service_payload(name="Preço Negativo", price_small="-0.01"),
        _service_payload(name="Preço Decimal Inválido", price_medium="60.0"),
        _service_payload(name="Preço Float", price_large=80.0),
        _service_payload(tenant_id=str(uuid.uuid4())),
        _service_payload(name="Inativo na Criação", is_active=False),
        _service_payload(name="Campo Desconhecido", extra="x"),
    ]
    without_price = _service_payload(name="Sem Preço")
    del without_price["price_small"]
    invalid_payloads.append(without_price)

    for payload in invalid_payloads:
        response = client.post("/api/v1/services", headers=admin_headers, json=payload)
        body = _assert_error(response, 422, "VALIDATION_ERROR")
        assert body["errors"]
        assert "traceback" not in response.text.lower()

    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(Service)) == 2

    list_response = client.get("/api/v1/services", headers=attendant_headers)
    assert list_response.status_code == 200, list_response.text
    listed = list_response.json()
    assert listed["total"] == 2
    assert listed["limit"] == 50
    assert listed["offset"] == 0
    assert [item["id"] for item in listed["items"]] == [created["id"], zero_price["id"]]

    detail = client.get(f"/api/v1/services/{created['id']}", headers=attendant_headers)
    assert detail.status_code == 200, detail.text
    assert detail.json() == created

    attendant_forbidden = client.get(
        "/api/v1/services?include_inactive=true", headers=attendant_headers
    )
    forbidden_body = _assert_error(attendant_forbidden, 403, "FORBIDDEN")
    assert forbidden_body["message"] == "Você não tem permissão para esta operação."

    forbidden_operations: list[tuple[str, str, dict[str, object] | None]] = [
        ("POST", "/api/v1/services", _service_payload(name="Proibido")),
        ("PATCH", f"/api/v1/services/{created['id']}", {"name": "Proibido"}),
        ("POST", f"/api/v1/services/{created['id']}/deactivate", None),
        ("POST", f"/api/v1/services/{created['id']}/reactivate", None),
    ]
    for method, path, payload in forbidden_operations:
        kwargs: dict[str, Any] = {"headers": attendant_headers}
        if payload is not None:
            kwargs["json"] = payload
        response = client.request(method, path, **kwargs)
        body = _assert_error(response, 403, "FORBIDDEN")
        assert body["message"] == "Você não tem permissão para esta operação."

    professional_operations: list[tuple[str, str, dict[str, object] | None]] = [
        ("POST", "/api/v1/services", _service_payload(name="Proibido Profissional")),
        ("GET", "/api/v1/services", None),
        ("GET", f"/api/v1/services/{created['id']}", None),
        ("PATCH", f"/api/v1/services/{created['id']}", {"name": "Proibido Profissional"}),
        ("POST", f"/api/v1/services/{created['id']}/deactivate", None),
        ("POST", f"/api/v1/services/{created['id']}/reactivate", None),
    ]
    for method, path, payload in professional_operations:
        kwargs = {"headers": professional_headers}
        if payload is not None:
            kwargs["json"] = payload
        response = client.request(method, path, **kwargs)
        body = _assert_error(response, 403, "FORBIDDEN")
        assert body["message"] == "Você não tem permissão para esta operação."

    partial = client.patch(
        f"/api/v1/services/{created['id']}",
        headers=admin_headers,
        json={"price_medium": "70.00"},
    )
    assert partial.status_code == 200, partial.text
    partial_body = partial.json()
    assert partial_body["name"] == "Banho Completo"
    assert partial_body["estimated_duration_minutes"] == 60
    assert partial_body["price_small"] == "45.00"
    assert partial_body["price_medium"] == "70.00"
    assert partial_body["price_large"] == "80.00"

    empty_patch = client.patch(
        f"/api/v1/services/{created['id']}",
        headers=admin_headers,
        json={},
    )
    assert empty_patch.status_code == 200, empty_patch.text
    assert empty_patch.json() == partial_body

    renamed = client.patch(
        f"/api/v1/services/{created['id']}",
        headers=admin_headers,
        json={
            "name": "  Banho Premium  ",
            "estimated_duration_minutes": 90,
            "price_small": "50.00",
            "price_medium": "75.00",
            "price_large": "95.00",
        },
    )
    assert renamed.status_code == 200, renamed.text
    renamed_body = renamed.json()
    assert renamed_body["name"] == "Banho Premium"
    assert renamed_body["estimated_duration_minutes"] == 90
    assert renamed_body["price_small"] == "50.00"
    assert renamed_body["price_medium"] == "75.00"
    assert renamed_body["price_large"] == "95.00"

    invalid_updates: list[dict[str, object]] = [
        {"name": None},
        {"name": "   "},
        {"name": "x" * 121},
        {"estimated_duration_minutes": None},
        {"estimated_duration_minutes": 0},
        {"estimated_duration_minutes": -1},
        {"price_small": None},
        {"price_medium": "-0.01"},
        {"price_medium": "75.0"},
        {"price_large": 95.0},
        {"tenant_id": str(uuid.uuid4())},
        {"is_active": False},
        {"id": str(uuid.uuid4())},
        {"unknown": "x"},
    ]
    for payload in invalid_updates:
        response = client.patch(
            f"/api/v1/services/{created['id']}",
            headers=admin_headers,
            json=payload,
        )
        body = _assert_error(response, 422, "VALIDATION_ERROR")
        assert body["errors"]

    unchanged = client.get(f"/api/v1/services/{created['id']}", headers=attendant_headers)
    assert unchanged.status_code == 200, unchanged.text
    assert unchanged.json() == renamed_body

    deactivated = client.post(
        f"/api/v1/services/{created['id']}/deactivate",
        headers=admin_headers,
    )
    assert deactivated.status_code == 200, deactivated.text
    assert deactivated.json()["is_active"] is False

    detail_inactive = client.get(f"/api/v1/services/{created['id']}", headers=attendant_headers)
    assert detail_inactive.status_code == 200, detail_inactive.text
    assert detail_inactive.json()["is_active"] is False

    active_list = client.get("/api/v1/services", headers=admin_headers)
    assert active_list.status_code == 200, active_list.text
    assert [item["id"] for item in active_list.json()["items"]] == [zero_price["id"]]
    assert active_list.json()["total"] == 1

    full_list = client.get("/api/v1/services?include_inactive=true", headers=admin_headers)
    assert full_list.status_code == 200, full_list.text
    full_body = full_list.json()
    assert full_body["total"] == 2
    assert [item["id"] for item in full_body["items"]] == [created["id"], zero_price["id"]]

    paginated = client.get(
        "/api/v1/services?include_inactive=true&limit=1&offset=1",
        headers=admin_headers,
    )
    assert paginated.status_code == 200, paginated.text
    paginated_body = paginated.json()
    assert paginated_body["total"] == 2
    assert paginated_body["limit"] == 1
    assert paginated_body["offset"] == 1
    assert [item["id"] for item in paginated_body["items"]] == [zero_price["id"]]

    reactivated = client.post(
        f"/api/v1/services/{created['id']}/reactivate",
        headers=admin_headers,
    )
    assert reactivated.status_code == 200, reactivated.text
    assert reactivated.json()["is_active"] is True

    active_after = client.get("/api/v1/services", headers=admin_headers)
    assert active_after.status_code == 200, active_after.text
    assert active_after.json()["total"] == 2

    delete_response = client.delete(f"/api/v1/services/{created['id']}", headers=admin_headers)
    delete_body = _assert_error(delete_response, 405, "METHOD_NOT_ALLOWED")
    assert delete_body["message"] == "Método não permitido."


def test_appointment_creation_validation_references_and_duration_snapshot(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant_headers = auth_headers(seed.users["a_attendant"])
    professional_id = seed.users["a_professional"].id

    service, tutor, pet = _booking_resources(
        client,
        seed,
        admin_headers=admin_headers,
        attendant_headers=attendant_headers,
    )
    other_tutor = _create_tutor(
        client,
        attendant_headers,
        name="Outro Tutor",
        email="outro.tutor@example.com",
    )
    other_pet = _create_pet(
        client,
        attendant_headers,
        other_tutor["id"],
        name="Outro Pet",
    )

    created_response = client.post(
        "/api/v1/appointments",
        headers=attendant_headers,
        json=_appointment_payload(
            tutor["id"],
            pet["id"],
            service["id"],
            str(professional_id),
            start_at="2030-01-15T10:00:00-03:00",
            notes="  Pet ansioso  ",
        ),
    )
    assert created_response.status_code == 201, created_response.text
    created = created_response.json()
    assert set(created.keys()) == {
        "id",
        "tutor_id",
        "pet_id",
        "service_id",
        "professional_id",
        "start_at",
        "duration_minutes",
        "status",
        "notes",
        "pet",
        "tutor",
        "service",
        "created_at",
        "updated_at",
    }
    assert created["tutor_id"] == tutor["id"]
    assert created["pet_id"] == pet["id"]
    assert created["service_id"] == service["id"]
    assert created["professional_id"] == str(professional_id)
    assert created["start_at"] == "2030-01-15T10:00:00-03:00"
    assert created["duration_minutes"] == 60
    assert created["status"] == "agendado"
    assert created["notes"] == "Pet ansioso"
    assert created["created_at"].endswith("-03:00")
    assert created["updated_at"].endswith("-03:00")
    assert created["pet"] == {
        "id": pet["id"],
        "name": pet["name"],
        "species": pet["species"],
        "breed": pet["breed"],
        "size": pet["size"],
    }
    assert created["tutor"] == {
        "id": tutor["id"],
        "name": tutor["name"],
        "phone": tutor["phone"],
    }
    assert created["service"] == {"id": service["id"], "name": service["name"]}

    db_created = _db_appointment(db_session, created["id"])
    assert db_created.tenant_id == seed.tenants["a"].id
    assert db_created.start_at.astimezone(UTC) == datetime(2030, 1, 15, 13, 0, tzinfo=UTC)
    assert db_created.duration_minutes == 60
    assert db_created.status == "agendado"
    assert db_created.notes == "Pet ansioso"

    service_updated = client.patch(
        f"/api/v1/services/{service['id']}",
        headers=admin_headers,
        json={"estimated_duration_minutes": 90, "price_medium": "99.00"},
    )
    assert service_updated.status_code == 200, service_updated.text

    persisted = client.get(f"/api/v1/appointments/{created['id']}", headers=attendant_headers)
    assert persisted.status_code == 200, persisted.text
    persisted_body = persisted.json()
    assert persisted_body["duration_minutes"] == 60
    assert persisted_body["service"]["name"] == service["name"]

    next_appointment = _create_appointment(
        client,
        attendant_headers,
        tutor["id"],
        pet["id"],
        service["id"],
        professional_id,
        start_at="2030-01-15T11:00:00-03:00",
        notes=None,
    )
    assert next_appointment["duration_minutes"] == 90
    assert next_appointment["notes"] is None

    invalid_payloads: list[dict[str, object]] = [
        _appointment_payload(
            tutor["id"],
            pet["id"],
            service["id"],
            str(professional_id),
            start_at="2030-01-16T10:00:00",
        ),
        _appointment_payload(
            tutor["id"],
            pet["id"],
            service["id"],
            str(professional_id),
            start_at="data-inválida",
        ),
        _appointment_payload(
            tutor["id"],
            pet["id"],
            service["id"],
            str(professional_id),
            tenant_id=str(uuid.uuid4()),
        ),
        _appointment_payload(
            tutor["id"],
            pet["id"],
            service["id"],
            str(professional_id),
            duration_minutes=30,
        ),
        _appointment_payload(
            tutor["id"],
            pet["id"],
            service["id"],
            str(professional_id),
            status="concluido",
        ),
        _appointment_payload(
            tutor["id"],
            pet["id"],
            service["id"],
            str(professional_id),
            is_active=False,
        ),
        _appointment_payload(
            tutor["id"],
            pet["id"],
            service["id"],
            str(professional_id),
            unknown="x",
        ),
        _appointment_payload(
            "não-é-uuid",
            pet["id"],
            service["id"],
            str(professional_id),
        ),
    ]
    missing_tutor = _appointment_payload(
        tutor["id"], pet["id"], service["id"], str(professional_id)
    )
    del missing_tutor["tutor_id"]
    invalid_payloads.append(missing_tutor)
    missing_service = _appointment_payload(
        tutor["id"], pet["id"], service["id"], str(professional_id)
    )
    del missing_service["service_id"]
    invalid_payloads.append(missing_service)
    missing_pet = _appointment_payload(tutor["id"], pet["id"], service["id"], str(professional_id))
    del missing_pet["pet_id"]
    invalid_payloads.append(missing_pet)
    missing_professional = _appointment_payload(
        tutor["id"], pet["id"], service["id"], str(professional_id)
    )
    del missing_professional["professional_id"]
    invalid_payloads.append(missing_professional)
    missing_start = _appointment_payload(
        tutor["id"], pet["id"], service["id"], str(professional_id)
    )
    del missing_start["start_at"]
    invalid_payloads.append(missing_start)

    for payload in invalid_payloads:
        response = client.post("/api/v1/appointments", headers=attendant_headers, json=payload)
        body = _assert_error(response, 422, "VALIDATION_ERROR")
        assert body["errors"]

    db_session.expire_all()
    count_after_invalid = db_session.scalar(select(func.count()).select_from(Appointment))
    assert count_after_invalid == 2

    missing_reference_payloads = [
        _appointment_payload(str(uuid.uuid4()), pet["id"], service["id"], str(professional_id)),
        _appointment_payload(tutor["id"], str(uuid.uuid4()), service["id"], str(professional_id)),
        _appointment_payload(tutor["id"], pet["id"], str(uuid.uuid4()), str(professional_id)),
        _appointment_payload(tutor["id"], pet["id"], service["id"], str(uuid.uuid4())),
    ]
    for payload in missing_reference_payloads:
        response = client.post("/api/v1/appointments", headers=attendant_headers, json=payload)
        body = _assert_error(response, 404, "NOT_FOUND")
        assert body["message"] == "Recurso não encontrado."

    b_admin_headers = auth_headers(seed.users["b_admin"])
    b_service = _create_service(client, b_admin_headers, name="Serviço B")
    b_tutor = _create_tutor(client, b_admin_headers, name="Tutor B", email="tutor.b@example.com")
    b_pet = _create_pet(client, b_admin_headers, b_tutor["id"], name="Pet B")
    foreign_reference_payloads = [
        _appointment_payload(b_tutor["id"], pet["id"], service["id"], str(professional_id)),
        _appointment_payload(tutor["id"], b_pet["id"], service["id"], str(professional_id)),
        _appointment_payload(tutor["id"], pet["id"], b_service["id"], str(professional_id)),
        _appointment_payload(
            tutor["id"],
            pet["id"],
            service["id"],
            str(seed.users["b_professional"].id),
        ),
    ]
    for payload in foreign_reference_payloads:
        response = client.post("/api/v1/appointments", headers=attendant_headers, json=payload)
        body = _assert_error(response, 404, "NOT_FOUND")
        assert body["message"] == "Recurso não encontrado."

    wrong_pet_tutor = client.post(
        "/api/v1/appointments",
        headers=attendant_headers,
        json=_appointment_payload(
            tutor["id"],
            other_pet["id"],
            service["id"],
            str(professional_id),
            start_at="2030-01-17T10:00:00-03:00",
        ),
    )
    wrong_pet_body = _assert_error(wrong_pet_tutor, 422, "VALIDATION_ERROR")
    assert "pet" in wrong_pet_body["message"].lower()

    for wrong_role_user in ("a_attendant", "a_admin"):
        wrong_role = client.post(
            "/api/v1/appointments",
            headers=attendant_headers,
            json=_appointment_payload(
                tutor["id"],
                pet["id"],
                service["id"],
                str(seed.users[wrong_role_user].id),
                start_at="2030-01-17T11:00:00-03:00",
            ),
        )
        wrong_role_body = _assert_error(wrong_role, 422, "VALIDATION_ERROR")
        assert "profissional" in wrong_role_body["message"].lower()

    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(Appointment)) == 2

    deactivated_tutor = client.post(
        f"/api/v1/tutors/{tutor['id']}/deactivate", headers=attendant_headers
    )
    assert deactivated_tutor.status_code == 200, deactivated_tutor.text
    inactive_tutor = client.post(
        "/api/v1/appointments",
        headers=attendant_headers,
        json=_appointment_payload(
            tutor["id"],
            pet["id"],
            service["id"],
            str(professional_id),
            start_at="2030-01-18T09:00:00-03:00",
        ),
    )
    inactive_tutor_body = _assert_error(inactive_tutor, 422, "INACTIVE_REFERENCE")
    assert "tutor" in inactive_tutor_body["message"].lower()
    assert (
        client.post(
            f"/api/v1/tutors/{tutor['id']}/reactivate", headers=attendant_headers
        ).status_code
        == 200
    )

    deactivated_pet = client.post(f"/api/v1/pets/{pet['id']}/deactivate", headers=attendant_headers)
    assert deactivated_pet.status_code == 200, deactivated_pet.text
    inactive_pet = client.post(
        "/api/v1/appointments",
        headers=attendant_headers,
        json=_appointment_payload(
            tutor["id"],
            pet["id"],
            service["id"],
            str(professional_id),
            start_at="2030-01-18T09:00:00-03:00",
        ),
    )
    inactive_pet_body = _assert_error(inactive_pet, 422, "INACTIVE_REFERENCE")
    assert "pet" in inactive_pet_body["message"].lower()
    assert (
        client.post(f"/api/v1/pets/{pet['id']}/reactivate", headers=attendant_headers).status_code
        == 200
    )

    deactivated_service = client.post(
        f"/api/v1/services/{service['id']}/deactivate", headers=admin_headers
    )
    assert deactivated_service.status_code == 200, deactivated_service.text
    inactive_service = client.post(
        "/api/v1/appointments",
        headers=attendant_headers,
        json=_appointment_payload(
            tutor["id"],
            pet["id"],
            service["id"],
            str(professional_id),
            start_at="2030-01-18T09:00:00-03:00",
        ),
    )
    inactive_service_body = _assert_error(inactive_service, 422, "INACTIVE_REFERENCE")
    assert "servi" in inactive_service_body["message"].lower()
    assert (
        client.post(
            f"/api/v1/services/{service['id']}/reactivate", headers=admin_headers
        ).status_code
        == 200
    )

    blocked_professional = client.post(
        f"/api/v1/users/{professional_id}/deactivate", headers=admin_headers
    )
    blocked_body = _assert_error(blocked_professional, 409, "PROFESSIONAL_HAS_OPEN_APPOINTMENTS")
    assert "agendamentos em aberto" in blocked_body["message"].lower()
    assert (
        client.patch(
            f"/api/v1/appointments/{next_appointment['id']}/status",
            headers=attendant_headers,
            json={"status": "cancelado"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/appointments/{created['id']}/status",
            headers=attendant_headers,
            json={"status": "em_atendimento"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/appointments/{created['id']}/status",
            headers=attendant_headers,
            json={"status": "concluido"},
        ).status_code
        == 200
    )
    deactivated_professional = client.post(
        f"/api/v1/users/{professional_id}/deactivate", headers=admin_headers
    )
    assert deactivated_professional.status_code == 200, deactivated_professional.text
    inactive_professional = client.post(
        "/api/v1/appointments",
        headers=attendant_headers,
        json=_appointment_payload(
            tutor["id"],
            pet["id"],
            service["id"],
            str(professional_id),
            start_at="2030-01-18T09:00:00-03:00",
        ),
    )
    inactive_professional_body = _assert_error(inactive_professional, 422, "INACTIVE_REFERENCE")
    assert "profissional" in inactive_professional_body["message"].lower()
    assert (
        client.post(
            f"/api/v1/users/{professional_id}/reactivate", headers=admin_headers
        ).status_code
        == 200
    )

    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(Appointment)) == 2

    admin_created = client.post(
        "/api/v1/appointments",
        headers=admin_headers,
        json=_appointment_payload(
            tutor["id"],
            pet["id"],
            service["id"],
            str(professional_id),
            start_at="2030-01-19T10:00:00-03:00",
        ),
    )
    assert admin_created.status_code == 201, admin_created.text
    assert admin_created.json()["status"] == "agendado"


def test_appointment_conflict_boundaries_message_and_cancellation_releases_slot(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant_headers = auth_headers(seed.users["a_attendant"])
    professional = seed.users["a_professional"]
    second_professional = _create_professional(client, admin_headers, seed)

    service, tutor, pet = _booking_resources(
        client,
        seed,
        admin_headers=admin_headers,
        attendant_headers=attendant_headers,
    )

    base = _create_appointment(
        client,
        attendant_headers,
        tutor["id"],
        pet["id"],
        service["id"],
        professional.id,
        start_at="2030-02-10T10:00:00-03:00",
    )

    for conflicting_start in (
        "2030-02-10T10:30:00-03:00",
        "2030-02-10T10:59:00-03:00",
        "2030-02-10T09:30:00-03:00",
    ):
        response = client.post(
            "/api/v1/appointments",
            headers=attendant_headers,
            json=_appointment_payload(
                tutor["id"],
                pet["id"],
                service["id"],
                str(professional.id),
                start_at=conflicting_start,
            ),
        )
        body = _assert_error(response, 409, "APPOINTMENT_CONFLICT")
        message = body["message"]
        assert professional.name in message
        assert "10:00" in message
        assert "conflito" in message.lower()
        assert "traceback" not in response.text.lower()

    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(Appointment)) == 1

    touching_end = _create_appointment(
        client,
        attendant_headers,
        tutor["id"],
        pet["id"],
        service["id"],
        professional.id,
        start_at="2030-02-10T11:00:00-03:00",
    )
    touching_start = _create_appointment(
        client,
        attendant_headers,
        tutor["id"],
        pet["id"],
        service["id"],
        professional.id,
        start_at="2030-02-10T09:00:00-03:00",
    )
    assert touching_end["status"] == "agendado"
    assert touching_start["status"] == "agendado"

    other_professional = _create_appointment(
        client,
        attendant_headers,
        tutor["id"],
        pet["id"],
        service["id"],
        second_professional["id"],
        start_at="2030-02-10T10:00:00-03:00",
    )
    conflict_second = client.post(
        "/api/v1/appointments",
        headers=attendant_headers,
        json=_appointment_payload(
            tutor["id"],
            pet["id"],
            service["id"],
            second_professional["id"],
            start_at="2030-02-10T10:30:00-03:00",
        ),
    )
    conflict_second_body = _assert_error(conflict_second, 409, "APPOINTMENT_CONFLICT")
    assert second_professional["name"] in conflict_second_body["message"]

    cancelled = client.patch(
        f"/api/v1/appointments/{other_professional['id']}/status",
        headers=attendant_headers,
        json={"status": "cancelado"},
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelado"

    after_cancel = _create_appointment(
        client,
        attendant_headers,
        tutor["id"],
        pet["id"],
        service["id"],
        second_professional["id"],
        start_at="2030-02-10T10:30:00-03:00",
    )
    assert after_cancel["status"] == "agendado"
    assert after_cancel["duration_minutes"] == 60

    still_blocked = client.post(
        "/api/v1/appointments",
        headers=attendant_headers,
        json=_appointment_payload(
            tutor["id"],
            pet["id"],
            service["id"],
            str(professional.id),
            start_at="2030-02-10T10:15:00-03:00",
        ),
    )
    _assert_error(still_blocked, 409, "APPOINTMENT_CONFLICT")

    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(Appointment)) == 5
    assert base["id"] != after_cancel["id"]


def test_appointment_status_transitions_and_validation(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant_headers = auth_headers(seed.users["a_attendant"])
    professional_id = seed.users["a_professional"].id

    service, tutor, pet = _booking_resources(
        client,
        seed,
        admin_headers=admin_headers,
        attendant_headers=attendant_headers,
    )

    first = _create_appointment(
        client,
        attendant_headers,
        tutor["id"],
        pet["id"],
        service["id"],
        professional_id,
        start_at="2030-03-01T10:00:00-03:00",
    )

    invalid_initial_transitions = [
        ({"status": "concluido"}, 422, "INVALID_STATUS_TRANSITION"),
        ({"status": "agendado"}, 422, "INVALID_STATUS_TRANSITION"),
        ({"status": "inexistente"}, 422, "VALIDATION_ERROR"),
        ({}, 422, "VALIDATION_ERROR"),
        ({"status": "em_atendimento", "tenant_id": str(uuid.uuid4())}, 422, "VALIDATION_ERROR"),
        ({"status": "em_atendimento", "appointment_id": first["id"]}, 422, "VALIDATION_ERROR"),
    ]
    for payload, expected_status, expected_code in invalid_initial_transitions:
        response = client.patch(
            f"/api/v1/appointments/{first['id']}/status",
            headers=attendant_headers,
            json=payload,
        )
        _assert_error(response, expected_status, expected_code)

    assert _db_appointment(db_session, first["id"]).status == "agendado"

    started = client.patch(
        f"/api/v1/appointments/{first['id']}/status",
        headers=attendant_headers,
        json={"status": "em_atendimento"},
    )
    assert started.status_code == 200, started.text
    started_body = started.json()
    assert started_body["status"] == "em_atendimento"
    assert started_body["updated_at"].endswith("-03:00")
    assert _db_appointment(db_session, first["id"]).status == "em_atendimento"

    for invalid_target in ("agendado", "em_atendimento"):
        response = client.patch(
            f"/api/v1/appointments/{first['id']}/status",
            headers=attendant_headers,
            json={"status": invalid_target},
        )
        body = _assert_error(response, 422, "INVALID_STATUS_TRANSITION")
        assert "transi" in body["message"].lower()

    completed = client.patch(
        f"/api/v1/appointments/{first['id']}/status",
        headers=admin_headers,
        json={"status": "concluido"},
    )
    assert completed.status_code == 200, completed.text
    assert completed.json()["status"] == "concluido"

    for terminal_target in ("em_atendimento", "cancelado", "concluido"):
        response = client.patch(
            f"/api/v1/appointments/{first['id']}/status",
            headers=admin_headers,
            json={"status": terminal_target},
        )
        _assert_error(response, 422, "INVALID_STATUS_TRANSITION")
    assert _db_appointment(db_session, first["id"]).status == "concluido"

    second = _create_appointment(
        client,
        attendant_headers,
        tutor["id"],
        pet["id"],
        service["id"],
        professional_id,
        start_at="2030-03-01T12:00:00-03:00",
    )
    cancelled = client.patch(
        f"/api/v1/appointments/{second['id']}/status",
        headers=admin_headers,
        json={"status": "cancelado"},
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelado"
    for target in ("agendado", "em_atendimento", "concluido", "cancelado"):
        response = client.patch(
            f"/api/v1/appointments/{second['id']}/status",
            headers=attendant_headers,
            json={"status": target},
        )
        _assert_error(response, 422, "INVALID_STATUS_TRANSITION")
    assert _db_appointment(db_session, second["id"]).status == "cancelado"

    third = _create_appointment(
        client,
        attendant_headers,
        tutor["id"],
        pet["id"],
        service["id"],
        professional_id,
        start_at="2030-03-01T14:00:00-03:00",
    )
    in_service = client.patch(
        f"/api/v1/appointments/{third['id']}/status",
        headers=attendant_headers,
        json={"status": "em_atendimento"},
    )
    assert in_service.status_code == 200, in_service.text
    cancelled_in_service = client.patch(
        f"/api/v1/appointments/{third['id']}/status",
        headers=attendant_headers,
        json={"status": "cancelado"},
    )
    assert cancelled_in_service.status_code == 200, cancelled_in_service.text
    assert cancelled_in_service.json()["status"] == "cancelado"

    detail = client.get(f"/api/v1/appointments/{first['id']}", headers=attendant_headers)
    assert detail.status_code == 200, detail.text
    assert detail.json()["status"] == "concluido"
    assert detail.json()["pet"]["name"] == pet["name"]

    delete_response = client.delete(f"/api/v1/appointments/{first['id']}", headers=admin_headers)
    delete_body = _assert_error(delete_response, 405, "METHOD_NOT_ALLOWED")
    assert delete_body["message"] == "Método não permitido."

    direct_patch = client.patch(
        f"/api/v1/appointments/{first['id']}",
        headers=admin_headers,
        json={"status": "cancelado"},
    )
    _assert_error(direct_patch, 422, "VALIDATION_ERROR")


def test_appointment_filters_local_day_timezone_pagination_and_inactive_summaries(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant_headers = auth_headers(seed.users["a_attendant"])
    professional = seed.users["a_professional"]
    second_professional = _create_professional(client, admin_headers, seed)

    service, tutor, pet = _booking_resources(
        client,
        seed,
        admin_headers=admin_headers,
        attendant_headers=attendant_headers,
    )

    timezone_name = seed.tenants["a"].timezone
    day = today_in_timezone(timezone_name) + timedelta(days=5)
    previous_day = day - timedelta(days=1)

    previous_local = _local_datetime(previous_day, 22, 30, timezone_name)
    early_local = _local_datetime(day, 0, 15, timezone_name)
    morning_local = _local_datetime(day, 9, 0, timezone_name)
    other_professional_local = _local_datetime(day, 11, 0, timezone_name)
    afternoon_local = _local_datetime(day, 15, 0, timezone_name)

    assert previous_local.astimezone(UTC).date() == day
    assert early_local.astimezone(UTC).date() == day

    previous = _create_appointment(
        client,
        attendant_headers,
        tutor["id"],
        pet["id"],
        service["id"],
        professional.id,
        start_at=previous_local.isoformat(),
    )
    early = _create_appointment(
        client,
        attendant_headers,
        tutor["id"],
        pet["id"],
        service["id"],
        professional.id,
        start_at=early_local.isoformat(),
    )
    morning = _create_appointment(
        client,
        attendant_headers,
        tutor["id"],
        pet["id"],
        service["id"],
        professional.id,
        start_at=morning_local.isoformat(),
    )
    other_professional = _create_appointment(
        client,
        attendant_headers,
        tutor["id"],
        pet["id"],
        service["id"],
        second_professional["id"],
        start_at=other_professional_local.isoformat(),
    )
    afternoon = _create_appointment(
        client,
        attendant_headers,
        tutor["id"],
        pet["id"],
        service["id"],
        professional.id,
        start_at=afternoon_local.isoformat(),
    )

    assert (
        client.patch(
            f"/api/v1/appointments/{previous['id']}/status",
            headers=attendant_headers,
            json={"status": "cancelado"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/appointments/{afternoon['id']}/status",
            headers=attendant_headers,
            json={"status": "em_atendimento"},
        ).status_code
        == 200
    )

    day_response = client.get(
        "/api/v1/appointments", headers=attendant_headers, params={"date": day.isoformat()}
    )
    assert day_response.status_code == 200, day_response.text
    day_body = day_response.json()
    assert day_body["total"] == 4
    assert day_body["limit"] == 50
    assert day_body["offset"] == 0
    assert [item["id"] for item in day_body["items"]] == [
        early["id"],
        morning["id"],
        other_professional["id"],
        afternoon["id"],
    ]
    assert day_body["items"][0]["start_at"] == early_local.isoformat(timespec="seconds")
    assert day_body["items"][0]["start_at"].endswith("-03:00")
    assert day_body["items"][0]["duration_minutes"] == 60
    assert day_body["items"][0]["pet"] == {
        "id": pet["id"],
        "name": pet["name"],
        "species": pet["species"],
        "breed": pet["breed"],
        "size": pet["size"],
    }
    assert day_body["items"][0]["tutor"] == {
        "id": tutor["id"],
        "name": tutor["name"],
        "phone": tutor["phone"],
    }
    assert day_body["items"][0]["service"] == {
        "id": service["id"],
        "name": service["name"],
    }

    default_date_response = client.get("/api/v1/appointments", headers=attendant_headers)
    _assert_error(default_date_response, 422, "VALIDATION_ERROR")
    all_period_response = client.get(
        "/api/v1/appointments",
        headers=attendant_headers,
        params={"data_inicial": day.isoformat()},
    )
    assert all_period_response.status_code == 200, all_period_response.text
    assert [item["id"] for item in all_period_response.json()["items"]] == [
        early["id"],
        morning["id"],
        other_professional["id"],
        afternoon["id"],
    ]

    previous_response = client.get(
        "/api/v1/appointments",
        headers=attendant_headers,
        params={"date": previous_day.isoformat()},
    )
    assert previous_response.status_code == 200, previous_response.text
    previous_body = previous_response.json()
    assert previous_body["total"] == 1
    assert [item["id"] for item in previous_body["items"]] == [previous["id"]]
    assert previous_body["items"][0]["status"] == "cancelado"
    assert previous_body["items"][0]["start_at"] == previous_local.isoformat(timespec="seconds")

    by_professional = client.get(
        "/api/v1/appointments",
        headers=attendant_headers,
        params={"date": day.isoformat(), "professional_id": second_professional["id"]},
    )
    assert by_professional.status_code == 200, by_professional.text
    assert [item["id"] for item in by_professional.json()["items"]] == [other_professional["id"]]

    by_status = client.get(
        "/api/v1/appointments",
        headers=attendant_headers,
        params={"date": day.isoformat(), "status": "em_atendimento"},
    )
    assert by_status.status_code == 200, by_status.text
    assert [item["id"] for item in by_status.json()["items"]] == [afternoon["id"]]

    combined = client.get(
        "/api/v1/appointments",
        headers=attendant_headers,
        params={
            "date": day.isoformat(),
            "professional_id": str(professional.id),
            "status": "agendado",
        },
    )
    assert combined.status_code == 200, combined.text
    assert [item["id"] for item in combined.json()["items"]] == [early["id"], morning["id"]]

    paginated = client.get(
        "/api/v1/appointments",
        headers=attendant_headers,
        params={"date": day.isoformat(), "limit": 2, "offset": 1},
    )
    assert paginated.status_code == 200, paginated.text
    paginated_body = paginated.json()
    assert paginated_body["total"] == 4
    assert paginated_body["limit"] == 2
    assert paginated_body["offset"] == 1
    assert [item["id"] for item in paginated_body["items"]] == [
        morning["id"],
        other_professional["id"],
    ]

    empty_professional = client.get(
        "/api/v1/appointments",
        headers=attendant_headers,
        params={"date": day.isoformat(), "professional_id": str(uuid.uuid4())},
    )
    assert empty_professional.status_code == 200, empty_professional.text
    assert empty_professional.json()["total"] == 0
    assert empty_professional.json()["items"] == []

    invalid_queries: list[dict[str, str]] = [
        {"date": "2030-13-40"},
        {"date": "hoje"},
        {"status": "invalido"},
        {"professional_id": "nao-e-uuid"},
        {"limit": "101"},
        {"limit": "0"},
        {"offset": "-1"},
        {"date": day.isoformat(), "limit": "2", "offset": "-2"},
    ]
    for params in invalid_queries:
        response = client.get("/api/v1/appointments", headers=attendant_headers, params=params)
        _assert_error(response, 422, "VALIDATION_ERROR")

    db_session.expire_all()
    stored_previous = _db_appointment(db_session, previous["id"])
    assert stored_previous.tenant_id == seed.tenants["a"].id
    assert stored_previous.start_at.astimezone(UTC) == previous_local.astimezone(UTC)
    assert stored_previous.start_at.astimezone(UTC).date() == day

    assert (
        client.post(
            f"/api/v1/tutors/{tutor['id']}/deactivate", headers=attendant_headers
        ).status_code
        == 200
    )
    assert (
        client.post(f"/api/v1/pets/{pet['id']}/deactivate", headers=attendant_headers).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/services/{service['id']}/deactivate", headers=admin_headers
        ).status_code
        == 200
    )

    detail = client.get(f"/api/v1/appointments/{early['id']}", headers=attendant_headers)
    assert detail.status_code == 200, detail.text
    detail_body = detail.json()
    assert detail_body["pet"]["name"] == pet["name"]
    assert detail_body["tutor"]["name"] == tutor["name"]
    assert detail_body["service"]["name"] == service["name"]

    list_after_inactivation = client.get(
        "/api/v1/appointments",
        headers=attendant_headers,
        params={"date": day.isoformat()},
    )
    assert list_after_inactivation.status_code == 200, list_after_inactivation.text
    assert list_after_inactivation.json()["total"] == 4
    assert all(
        item["pet"]["name"] == pet["name"]
        and item["tutor"]["name"] == tutor["name"]
        and item["service"]["name"] == service["name"]
        for item in list_after_inactivation.json()["items"]
    )


def test_professional_daily_view_restrictions_and_appointment_rbac(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant_headers = auth_headers(seed.users["a_attendant"])
    professional = seed.users["a_professional"]
    professional_headers = auth_headers(professional)
    second_professional = _create_professional(client, admin_headers, seed)
    second_professional_headers = auth_headers(second_professional)

    service, tutor, pet = _booking_resources(
        client,
        seed,
        admin_headers=admin_headers,
        attendant_headers=attendant_headers,
    )

    timezone_name = seed.tenants["a"].timezone
    today = today_in_timezone(timezone_name)
    tomorrow = today + timedelta(days=1)
    tenant_id = seed.tenants["a"].id

    own_today = _insert_appointment_db(
        db_session,
        tenant_id=tenant_id,
        tutor_id=tutor["id"],
        pet_id=pet["id"],
        service_id=service["id"],
        professional_id=professional.id,
        start_at=_local_datetime(today, 9, 0, timezone_name),
    )
    own_today_completed = _insert_appointment_db(
        db_session,
        tenant_id=tenant_id,
        tutor_id=tutor["id"],
        pet_id=pet["id"],
        service_id=service["id"],
        professional_id=professional.id,
        start_at=_local_datetime(today, 13, 0, timezone_name),
        status="concluido",
    )
    own_other_day = _create_appointment(
        client,
        attendant_headers,
        tutor["id"],
        pet["id"],
        service["id"],
        professional.id,
        start_at=_local_datetime(tomorrow, 9, 0, timezone_name).isoformat(),
    )
    other_professional_today = _insert_appointment_db(
        db_session,
        tenant_id=tenant_id,
        tutor_id=tutor["id"],
        pet_id=pet["id"],
        service_id=service["id"],
        professional_id=second_professional["id"],
        start_at=_local_datetime(today, 11, 0, timezone_name),
    )

    professional_list = client.get("/api/v1/appointments", headers=professional_headers)
    assert professional_list.status_code == 200, professional_list.text
    professional_list_body = professional_list.json()
    assert professional_list_body["total"] == 2
    assert [item["id"] for item in professional_list_body["items"]] == [
        own_today["id"],
        own_today_completed["id"],
    ]
    assert all(
        item["professional_id"] == str(professional.id) for item in professional_list_body["items"]
    )

    by_status = client.get(
        "/api/v1/appointments",
        headers=professional_headers,
        params={"status": "concluido"},
    )
    assert by_status.status_code == 200, by_status.text
    assert [item["id"] for item in by_status.json()["items"]] == [own_today_completed["id"]]

    by_own_id = client.get(
        "/api/v1/appointments",
        headers=professional_headers,
        params={"professional_id": str(professional.id), "date": today.isoformat()},
    )
    assert by_own_id.status_code == 200, by_own_id.text
    assert by_own_id.json()["total"] == 2

    forbidden_professional_queries: list[dict[str, str]] = [
        {"professional_id": str(second_professional["id"])},
        {"date": today.isoformat(), "professional_id": str(second_professional["id"])},
        {"date": tomorrow.isoformat()},
        {"date": (today - timedelta(days=1)).isoformat()},
        {"date": tomorrow.isoformat(), "professional_id": str(professional.id)},
    ]
    for params in forbidden_professional_queries:
        response = client.get("/api/v1/appointments", headers=professional_headers, params=params)
        body = _assert_error(response, 403, "FORBIDDEN")
        assert body["message"] == "Você não tem permissão para esta operação."

    invalid_query = client.get(
        "/api/v1/appointments",
        headers=professional_headers,
        params={"date": "data-invalida"},
    )
    _assert_error(invalid_query, 422, "VALIDATION_ERROR")
    invalid_status_query = client.get(
        "/api/v1/appointments",
        headers=professional_headers,
        params={"status": "invalido"},
    )
    _assert_error(invalid_status_query, 422, "VALIDATION_ERROR")

    own_detail = client.get(f"/api/v1/appointments/{own_today['id']}", headers=professional_headers)
    assert own_detail.status_code == 200, own_detail.text
    assert own_detail.json()["id"] == own_today["id"]
    assert own_detail.json()["pet"]["name"] == pet["name"]

    own_other_day_detail = client.get(
        f"/api/v1/appointments/{own_other_day['id']}", headers=professional_headers
    )
    assert own_other_day_detail.status_code == 200, own_other_day_detail.text

    other_detail = client.get(
        f"/api/v1/appointments/{other_professional_today['id']}",
        headers=professional_headers,
    )
    other_body = _assert_error(other_detail, 403, "FORBIDDEN")
    assert other_body["message"] == "Você não tem permissão para esta operação."
    assert pet["name"] not in other_detail.text
    assert tutor["name"] not in other_detail.text

    other_before = _db_appointment(db_session, other_professional_today["id"])
    other_snapshot = (
        other_before.status,
        other_before.updated_at,
        other_before.professional_id,
    )
    other_status_update = client.patch(
        f"/api/v1/appointments/{other_professional_today['id']}/status",
        headers=professional_headers,
        json={"status": "em_atendimento"},
    )
    other_update_body = _assert_error(other_status_update, 403, "FORBIDDEN")
    assert other_update_body["message"] == "Você não tem permissão para esta operação."
    other_after = _db_appointment(db_session, other_professional_today["id"])
    assert (
        other_after.status,
        other_after.updated_at,
        other_after.professional_id,
    ) == other_snapshot

    own_status_update = client.patch(
        f"/api/v1/appointments/{own_today['id']}/status",
        headers=professional_headers,
        json={"status": "em_atendimento"},
    )
    assert own_status_update.status_code == 200, own_status_update.text
    assert own_status_update.json()["status"] == "em_atendimento"
    assert _db_appointment(db_session, own_today["id"]).status == "em_atendimento"

    backward = client.patch(
        f"/api/v1/appointments/{own_today['id']}/status",
        headers=professional_headers,
        json={"status": "agendado"},
    )
    _assert_error(backward, 422, "INVALID_STATUS_TRANSITION")

    second_own_update = client.patch(
        f"/api/v1/appointments/{other_professional_today['id']}/status",
        headers=second_professional_headers,
        json={"status": "em_atendimento"},
    )
    assert second_own_update.status_code == 200, second_own_update.text
    assert second_own_update.json()["status"] == "em_atendimento"

    professional_create = client.post(
        "/api/v1/appointments",
        headers=professional_headers,
        json=_appointment_payload(
            tutor["id"],
            pet["id"],
            service["id"],
            str(professional.id),
            start_at=_local_datetime(today, 16, 0, timezone_name).isoformat(),
        ),
    )
    professional_create_body = _assert_error(professional_create, 403, "FORBIDDEN")
    assert professional_create_body["message"] == "Você não tem permissão para esta operação."

    admin_tomorrow = client.get(
        "/api/v1/appointments",
        headers=admin_headers,
        params={"date": tomorrow.isoformat()},
    )
    assert admin_tomorrow.status_code == 200, admin_tomorrow.text
    assert [item["id"] for item in admin_tomorrow.json()["items"]] == [own_other_day["id"]]

    attendant_filter = client.get(
        "/api/v1/appointments",
        headers=attendant_headers,
        params={
            "date": today.isoformat(),
            "professional_id": second_professional["id"],
        },
    )
    assert attendant_filter.status_code == 200, attendant_filter.text
    assert [item["id"] for item in attendant_filter.json()["items"]] == [
        other_professional_today["id"]
    ]

    attendant_target = _insert_appointment_db(
        db_session,
        tenant_id=tenant_id,
        tutor_id=tutor["id"],
        pet_id=pet["id"],
        service_id=service["id"],
        professional_id=professional.id,
        start_at=_local_datetime(today, 16, 0, timezone_name),
    )
    attendant_update = client.patch(
        f"/api/v1/appointments/{attendant_target['id']}/status",
        headers=attendant_headers,
        json={"status": "em_atendimento"},
    )
    assert attendant_update.status_code == 200, attendant_update.text
    assert attendant_update.json()["status"] == "em_atendimento"

    admin_update = client.patch(
        f"/api/v1/appointments/{own_today_completed['id']}/status",
        headers=admin_headers,
        json={"status": "cancelado"},
    )
    _assert_error(admin_update, 422, "INVALID_STATUS_TRANSITION")

    db_session.expire_all()
    assert (
        db_session.scalar(
            select(func.count())
            .select_from(Appointment)
            .where(Appointment.tenant_id == seed.tenants["a"].id)
        )
        == 5
    )


def test_concurrent_appointments_for_same_professional_only_one_succeeds(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant_headers = auth_headers(seed.users["a_attendant"])
    professional = seed.users["a_professional"]

    service, tutor, pet = _booking_resources(
        client,
        seed,
        admin_headers=admin_headers,
        attendant_headers=attendant_headers,
    )

    timezone_name = seed.tenants["a"].timezone
    start_at = _local_datetime(
        today_in_timezone(timezone_name) + timedelta(days=2), 10, 0, timezone_name
    ).isoformat()
    payload = _appointment_payload(
        tutor["id"],
        pet["id"],
        service["id"],
        str(professional.id),
        start_at=start_at,
    )

    workers = 4
    barrier = Barrier(workers)

    def book(_: int) -> tuple[int, dict[str, Any]]:
        barrier.wait(timeout=15)
        response = client.post("/api/v1/appointments", headers=attendant_headers, json=payload)
        return response.status_code, response.json()

    with ThreadPoolExecutor(max_workers=workers) as executor:
        results = list(executor.map(book, range(workers)))

    statuses = [status for status, _ in results]
    assert statuses.count(201) == 1, results
    assert statuses.count(409) == workers - 1, results
    assert all(status in {201, 409} for status in statuses), results

    for status, body in results:
        if status == 201:
            assert body["status"] == "agendado"
            assert body["duration_minutes"] == 60
        else:
            assert body["code"] == "APPOINTMENT_CONFLICT"
            assert professional.name in body["message"]
            assert "conflito" in body["message"].lower()
            assert "10:00" in body["message"]
            assert "traceback" not in body["message"].lower()

    db_session.expire_all()
    appointments = db_session.scalars(
        select(Appointment).where(
            Appointment.tenant_id == seed.tenants["a"].id,
            Appointment.professional_id == professional.id,
        )
    ).all()
    assert len(appointments) == 1
    assert appointments[0].status == "agendado"
    assert appointments[0].start_at.astimezone(UTC) == _local_datetime(
        today_in_timezone(timezone_name) + timedelta(days=2),
        10,
        0,
        timezone_name,
    ).astimezone(UTC)
    assert (
        db_session.scalar(
            select(func.count())
            .select_from(Appointment)
            .where(Appointment.tenant_id == seed.tenants["a"].id)
        )
        == 1
    )
    assert db_session.scalar(select(func.count()).select_from(User)) >= 4
