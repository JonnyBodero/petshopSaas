import uuid
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.core.time import today_in_timezone
from app.models import (
    Appointment,
    FinancialEntry,
    Product,
    ProductCategory,
    ProductUnit,
)

SEED_PASSWORD = "SenhaForte123!"


def _assert_error(response, status_code: int, code: str) -> dict[str, Any]:
    assert response.status_code == status_code, response.text
    body = response.json()
    assert body["code"] == code
    assert isinstance(body["message"], str) and body["message"]
    return body


def _create_service(client, headers, **overrides: object) -> dict[str, Any]:
    payload: dict[str, object] = {
        "name": "Banho",
        "estimated_duration_minutes": 60,
        "price_small": "45.00",
        "price_medium": "60.00",
        "price_large": "80.00",
    }
    payload.update(overrides)
    response = client.post("/api/v1/services", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _create_tutor(client, headers, **overrides: object) -> dict[str, Any]:
    payload: dict[str, object] = {
        "name": "João Tutor",
        "phone": "+5511999999999",
        "email": f"tutor.{uuid.uuid4().hex[:8]}@example.com",
        "notes": "Contato por WhatsApp",
    }
    payload.update(overrides)
    response = client.post("/api/v1/tutors", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _create_pet(client, headers, tutor_id: str, **overrides: object) -> dict[str, Any]:
    payload: dict[str, object] = {
        "name": "Rex",
        "species": "cachorro",
        "breed": "SRD",
        "size": "medium",
        "birth_date": "2022-05-10",
        "weight_kg": "12.50",
    }
    payload.update(overrides)
    response = client.post(f"/api/v1/tutors/{tutor_id}/pets", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _create_professional(client, headers, seed, email: str, name: str) -> dict[str, Any]:
    response = client.post(
        "/api/v1/users",
        headers=headers,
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


def _local(day: date, hour: int, minute: int, timezone_name: str) -> datetime:
    return datetime.combine(day, time(hour, minute), tzinfo=ZoneInfo(timezone_name))


def _create_appointment(
    client,
    headers,
    tutor_id: str,
    pet_id: str,
    service_id: str,
    professional_id: str | uuid.UUID,
    start_at: datetime,
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/appointments",
        headers=headers,
        json={
            "tutor_id": tutor_id,
            "pet_id": pet_id,
            "service_id": service_id,
            "professional_id": str(professional_id),
            "start_at": start_at.isoformat(),
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_pt_br_comma_inputs_are_normalized_to_decimal_without_float(
    client, seed, auth_headers, db_session
) -> None:
    admin = auth_headers(seed.users["a_admin"])
    service_response = client.post(
        "/api/v1/services",
        headers=admin,
        json={
            "name": "Banho Premium",
            "estimated_duration_minutes": 60,
            "price_small": "45,50",
            "price_medium": "1.060,00",
            "price_large": "80,25",
        },
    )
    assert service_response.status_code == 201, service_response.text
    service = service_response.json()
    assert service["price_small"] == "45.50"
    assert service["price_medium"] == "1060.00"
    assert service["price_large"] == "80.25"

    product_response = client.post(
        "/api/v1/products",
        headers=admin,
        json={
            "name": "Ração Premium",
            "sku": "RAC-COMMA",
            "category": "Rações",
            "price": "189,90",
            "unit": "kg",
            "pack_quantity": 2,
            "stock_quantity": 5,
            "minimum_stock": 1,
        },
    )
    assert product_response.status_code == 201, product_response.text
    product = product_response.json()
    assert product["price"] == "189.90"
    assert product["unit"] == "kg"
    assert product["pack_quantity"] == 2
    db_session.expire_all()
    stored_product = db_session.get(Product, uuid.UUID(product["id"]))
    assert stored_product is not None
    assert stored_product.price == Decimal("189.90")

    tutor = _create_tutor(client, admin)
    pet_response = client.post(
        f"/api/v1/tutors/{tutor['id']}/pets",
        headers=admin,
        json={
            "name": "Rex",
            "species": "cachorro",
            "size": "medium",
            "weight_kg": "12,5",
        },
    )
    assert pet_response.status_code == 201, pet_response.text
    assert pet_response.json()["weight_kg"] == "12.50"

    expense_response = client.post(
        "/api/v1/financial/expenses",
        headers=admin,
        json={
            "description": "Energia",
            "category": "Utilidades",
            "amount": "240,00",
            "date": "2026-12-20",
        },
    )
    assert expense_response.status_code == 201, expense_response.text
    assert expense_response.json()["amount"] == "240.00"


def test_last_active_admin_delete_demote_and_deactivate_are_blocked(
    client, seed, auth_headers
) -> None:
    admin = seed.users["a_admin"]
    admin_headers = auth_headers(admin)

    _assert_error(
        client.delete(f"/api/v1/users/{admin.id}", headers=admin_headers),
        409,
        "LAST_ADMIN_REQUIRED",
    )
    _assert_error(
        client.patch(
            f"/api/v1/users/{admin.id}",
            headers=admin_headers,
            json={"role": "attendant"},
        ),
        409,
        "LAST_ADMIN_REQUIRED",
    )
    _assert_error(
        client.post(f"/api/v1/users/{admin.id}/deactivate", headers=admin_headers),
        409,
        "LAST_ADMIN_REQUIRED",
    )

    create_second = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "name": "Segundo Admin",
            "email": "segundo.admin.regra@example.com",
            "password": SEED_PASSWORD,
            "role": "admin",
        },
    )
    assert create_second.status_code == 201, create_second.text
    second = create_second.json()
    second_headers = auth_headers(
        {"id": second["id"], "tenant_id": seed.tenants["a"].id, "role": "admin"}
    )
    _assert_error(
        client.delete(f"/api/v1/users/{admin.id}", headers=second_headers),
        405,
        "METHOD_NOT_ALLOWED",
    )
    deactivate_first = client.post(
        f"/api/v1/users/{admin.id}/deactivate", headers=second_headers
    )
    assert deactivate_first.status_code == 200, deactivate_first.text
    _assert_error(
        client.post(f"/api/v1/users/{second['id']}/deactivate", headers=second_headers),
        409,
        "LAST_ADMIN_REQUIRED",
    )
    _assert_error(
        client.delete(f"/api/v1/users/{second['id']}", headers=second_headers),
        409,
        "LAST_ADMIN_REQUIRED",
    )


def test_professional_deactivation_blocked_by_open_appointments(
    client, seed, auth_headers
) -> None:
    admin = auth_headers(seed.users["a_admin"])
    attendant = auth_headers(seed.users["a_attendant"])
    professional = seed.users["a_professional"]
    timezone_name = seed.tenants["a"].timezone
    day = today_in_timezone(timezone_name) + timedelta(days=4)

    service = _create_service(client, admin)
    tutor = _create_tutor(client, attendant)
    pet = _create_pet(client, attendant, tutor["id"])
    appointment = _create_appointment(
        client,
        attendant,
        tutor["id"],
        pet["id"],
        service["id"],
        professional.id,
        _local(day, 10, 0, timezone_name),
    )

    blocked = client.post(f"/api/v1/users/{professional.id}/deactivate", headers=admin)
    body = _assert_error(blocked, 409, "PROFESSIONAL_HAS_OPEN_APPOINTMENTS")
    assert "agendamentos em aberto" in body["message"].lower()

    assert (
        client.patch(
            f"/api/v1/appointments/{appointment['id']}/status",
            headers=attendant,
            json={"status": "em_atendimento"},
        ).status_code
        == 200
    )
    _assert_error(
        client.post(f"/api/v1/users/{professional.id}/deactivate", headers=admin),
        409,
        "PROFESSIONAL_HAS_OPEN_APPOINTMENTS",
    )

    assert (
        client.patch(
            f"/api/v1/appointments/{appointment['id']}/status",
            headers=attendant,
            json={"status": "cancelado"},
        ).status_code
        == 200
    )
    assert (
        client.post(f"/api/v1/users/{professional.id}/deactivate", headers=admin).status_code
        == 200
    )


def test_appointment_creation_revalidates_past_and_configurable_margin(
    client, seed, auth_headers, monkeypatch
) -> None:
    admin = auth_headers(seed.users["a_admin"])
    attendant = auth_headers(seed.users["a_attendant"])
    professional = seed.users["a_professional"]
    timezone_name = seed.tenants["a"].timezone
    day = today_in_timezone(timezone_name) + timedelta(days=6)
    service = _create_service(client, admin)
    tutor = _create_tutor(client, attendant)
    pet = _create_pet(client, attendant, tutor["id"])

    past_payload = {
        "tutor_id": tutor["id"],
        "pet_id": pet["id"],
        "service_id": service["id"],
        "professional_id": str(professional.id),
        "start_at": "2020-01-01T10:00:00-03:00",
    }
    past = client.post("/api/v1/appointments", headers=attendant, json=past_payload)
    past_body = _assert_error(past, 422, "APPOINTMENT_IN_PAST")
    assert past_body["errors"][0]["field"] == "start_at"

    near_past = datetime.now(UTC) - timedelta(minutes=1)
    near_past_response = client.post(
        "/api/v1/appointments",
        headers=attendant,
        json={**past_payload, "start_at": near_past.isoformat()},
    )
    _assert_error(near_past_response, 422, "APPOINTMENT_IN_PAST")

    future = _create_appointment(
        client,
        attendant,
        tutor["id"],
        pet["id"],
        service["id"],
        professional.id,
        _local(day, 10, 0, timezone_name),
    )
    assert future["status"] == "agendado"

    class MarginSettings:
        appointment_min_lead_minutes = 120

    monkeypatch.setattr(
        "app.services.appointment_service.get_settings", lambda: MarginSettings()
    )
    within_margin = datetime.now(UTC) + timedelta(minutes=30)
    margin_response = client.post(
        "/api/v1/appointments",
        headers=attendant,
        json={**past_payload, "start_at": within_margin.isoformat()},
    )
    margin_body = _assert_error(margin_response, 422, "APPOINTMENT_IN_PAST")
    assert "antecedência" in margin_body["message"].lower()


def test_appointment_update_changes_fields_revalidates_conflict_and_status(
    client, seed, auth_headers
) -> None:
    admin = auth_headers(seed.users["a_admin"])
    attendant = auth_headers(seed.users["a_attendant"])
    professional = seed.users["a_professional"]
    second_professional = _create_professional(
        client, admin, seed, "prof.update@example.com", "Dra. Update"
    )
    timezone_name = seed.tenants["a"].timezone
    day = today_in_timezone(timezone_name) + timedelta(days=8)
    service = _create_service(client, admin)
    tutor = _create_tutor(client, attendant)
    rex = _create_pet(client, attendant, tutor["id"], name="Rex")
    mimi = _create_pet(client, attendant, tutor["id"], name="Mimi")
    other_tutor = _create_tutor(client, attendant, name="Outro Tutor")
    other_pet = _create_pet(client, attendant, other_tutor["id"], name="Outro Pet")

    target = _create_appointment(
        client,
        attendant,
        tutor["id"],
        rex["id"],
        service["id"],
        professional.id,
        _local(day, 10, 0, timezone_name),
    )
    other = _create_appointment(
        client,
        attendant,
        tutor["id"],
        mimi["id"],
        service["id"],
        second_professional["id"],
        _local(day, 10, 0, timezone_name),
    )

    updated_response = client.patch(
        f"/api/v1/appointments/{target['id']}",
        headers=attendant,
        json={
            "pet_id": mimi["id"],
            "professional_id": second_professional["id"],
            "start_at": _local(day, 11, 0, timezone_name).isoformat(),
            "notes": "Editado",
        },
    )
    assert updated_response.status_code == 200, updated_response.text
    updated = updated_response.json()
    assert updated["pet_id"] == mimi["id"]
    assert updated["professional_id"] == second_professional["id"]
    assert updated["start_at"] == _local(day, 11, 0, timezone_name).isoformat(timespec="seconds")
    assert updated["notes"] == "Editado"
    assert updated["pet"]["name"] == "Mimi"

    self_update = client.patch(
        f"/api/v1/appointments/{target['id']}",
        headers=attendant,
        json={"pet_id": rex["id"], "professional_id": second_professional["id"]},
    )
    assert self_update.status_code == 200, self_update.text
    assert self_update.json()["pet_id"] == rex["id"]

    conflict = client.patch(
        f"/api/v1/appointments/{target['id']}",
        headers=attendant,
        json={
            "professional_id": second_professional["id"],
            "start_at": _local(day, 10, 0, timezone_name).isoformat(),
        },
    )
    conflict_body = _assert_error(conflict, 409, "APPOINTMENT_CONFLICT")
    assert "conflito" in conflict_body["message"].lower()
    assert other["id"] != target["id"]

    wrong_tutor = client.patch(
        f"/api/v1/appointments/{target['id']}",
        headers=admin,
        json={"pet_id": other_pet["id"]},
    )
    _assert_error(wrong_tutor, 422, "VALIDATION_ERROR")

    past_update = client.patch(
        f"/api/v1/appointments/{target['id']}",
        headers=admin,
        json={"start_at": "2020-01-01T10:00:00-03:00"},
    )
    _assert_error(past_update, 422, "APPOINTMENT_IN_PAST")

    empty_update = client.patch(
        f"/api/v1/appointments/{target['id']}", headers=admin, json={}
    )
    _assert_error(empty_update, 422, "VALIDATION_ERROR")

    forbidden = client.patch(
        f"/api/v1/appointments/{target['id']}",
        headers=auth_headers(seed.users["a_professional"]),
        json={"pet_id": mimi["id"]},
    )
    _assert_error(forbidden, 403, "FORBIDDEN")

    started = client.patch(
        f"/api/v1/appointments/{other['id']}/status",
        headers=attendant,
        json={"status": "em_atendimento"},
    )
    assert started.status_code == 200
    not_editable = client.patch(
        f"/api/v1/appointments/{other['id']}",
        headers=admin,
        json={"start_at": _local(day, 12, 0, timezone_name).isoformat()},
    )
    _assert_error(not_editable, 422, "APPOINTMENT_NOT_EDITABLE")

    foreign = client.patch(
        f"/api/v1/appointments/{uuid.uuid4()}",
        headers=admin,
        json={"notes": "Fantasma"},
    )
    _assert_error(foreign, 404, "NOT_FOUND")


def test_appointment_period_filter_requires_data_inicial_and_validates_range(
    client, seed, auth_headers
) -> None:
    admin = auth_headers(seed.users["a_admin"])
    attendant = auth_headers(seed.users["a_attendant"])
    professional = seed.users["a_professional"]
    timezone_name = seed.tenants["a"].timezone
    day = today_in_timezone(timezone_name) + timedelta(days=9)
    service = _create_service(client, admin)
    tutor = _create_tutor(client, attendant)
    pet = _create_pet(client, attendant, tutor["id"])

    first = _create_appointment(
        client,
        attendant,
        tutor["id"],
        pet["id"],
        service["id"],
        professional.id,
        _local(day, 9, 0, timezone_name),
    )
    second = _create_appointment(
        client,
        attendant,
        tutor["id"],
        pet["id"],
        service["id"],
        professional.id,
        _local(day + timedelta(days=2), 11, 0, timezone_name),
    )
    third = _create_appointment(
        client,
        attendant,
        tutor["id"],
        pet["id"],
        service["id"],
        professional.id,
        _local(day + timedelta(days=4), 14, 0, timezone_name),
    )
    assert (
        client.patch(
            f"/api/v1/appointments/{third['id']}/status",
            headers=attendant,
            json={"status": "cancelado"},
        ).status_code
        == 200
    )

    missing = client.get("/api/v1/appointments", headers=attendant)
    missing_body = _assert_error(missing, 422, "VALIDATION_ERROR")
    assert any(error["field"] == "data_inicial" for error in missing_body["errors"])

    invalid_range = client.get(
        "/api/v1/appointments",
        headers=attendant,
        params={
            "data_inicial": (day + timedelta(days=1)).isoformat(),
            "data_final": day.isoformat(),
        },
    )
    invalid_body = _assert_error(invalid_range, 422, "INVALID_PERIOD")
    assert "data inicial" in invalid_body["message"].lower()

    same_day = client.get(
        "/api/v1/appointments",
        headers=attendant,
        params={"data_inicial": day.isoformat()},
    )
    assert same_day.status_code == 200, same_day.text
    assert [item["id"] for item in same_day.json()["items"]] == [first["id"]]

    period = client.get(
        "/api/v1/appointments",
        headers=attendant,
        params={
            "data_inicial": day.isoformat(),
            "data_final": (day + timedelta(days=2)).isoformat(),
            "profissional": str(professional.id),
        },
    )
    assert period.status_code == 200, period.text
    assert {item["id"] for item in period.json()["items"]} == {first["id"], second["id"]}

    by_status = client.get(
        "/api/v1/appointments",
        headers=attendant,
        params={
            "data_inicial": day.isoformat(),
            "data_final": (day + timedelta(days=4)).isoformat(),
            "status": "cancelado",
        },
    )
    assert by_status.status_code == 200, by_status.text
    assert [item["id"] for item in by_status.json()["items"]] == [third["id"]]

    professional_list = client.get(
        "/api/v1/appointments",
        headers=auth_headers(professional),
        params={"data_inicial": day.isoformat()},
    )
    _assert_error(professional_list, 403, "FORBIDDEN")


def test_financial_entries_use_legible_descriptions_from_relations(
    client, seed, auth_headers, db_session
) -> None:
    admin = auth_headers(seed.users["a_admin"])
    attendant = auth_headers(seed.users["a_attendant"])
    professional = seed.users["a_professional"]
    timezone_name = seed.tenants["a"].timezone
    today = today_in_timezone(timezone_name)
    day = today + timedelta(days=3)

    product = client.post(
        "/api/v1/products",
        headers=admin,
        json={
            "name": "Ração Premium 10kg",
            "sku": "RAC-FIN",
            "category": "Rações",
            "price": "189,90",
            "stock_quantity": 5,
            "minimum_stock": 1,
        },
    )
    assert product.status_code == 201, product.text
    product_body = product.json()
    service = _create_service(client, admin, name="Banho")
    tutor = _create_tutor(client, attendant, name="João Financeiro")
    pet = _create_pet(client, attendant, tutor["id"], name="Rex")

    appointment = _create_appointment(
        client,
        attendant,
        tutor["id"],
        pet["id"],
        service["id"],
        professional.id,
        _local(day, 10, 0, timezone_name),
    )
    for target in ("em_atendimento", "concluido"):
        response = client.patch(
            f"/api/v1/appointments/{appointment['id']}/status",
            headers=attendant,
            json={"status": target},
        )
        assert response.status_code == 200, response.text

    sale_response = client.post(
        "/api/v1/sales",
        headers=attendant,
        json={
            "tutor_id": tutor["id"],
            "pet_id": pet["id"],
            "payment_method": "pix",
            "items": [
                {"item_type": "product", "product_id": product_body["id"], "quantity": 2},
                {"item_type": "service", "appointment_id": appointment["id"]},
            ],
        },
    )
    assert sale_response.status_code == 201, sale_response.text
    sale = sale_response.json()
    sale_id = sale["id"]

    period = {
        "start_date": (today - timedelta(days=1)).isoformat(),
        "end_date": (today + timedelta(days=1)).isoformat(),
    }
    entries_response = client.get("/api/v1/financial/entries", headers=admin, params=period)
    assert entries_response.status_code == 200, entries_response.text
    entries = entries_response.json()["items"]
    assert len(entries) == 1
    revenue = entries[0]
    description = revenue["description"]
    for expected in ("Ração Premium 10kg", "2x", "João Financeiro", "Banho", "Rex"):
        assert expected in description
    assert sale_id not in description
    assert sale_id[:8] not in description

    db_session.expire_all()
    stored = db_session.get(FinancialEntry, uuid.UUID(revenue["id"]))
    assert stored is not None
    assert sale_id not in stored.description
    assert "Ração Premium 10kg" in stored.description
    assert "João Financeiro" in stored.description

    cancel = client.post(f"/api/v1/sales/{sale_id}/cancel", headers=admin)
    assert cancel.status_code == 200, cancel.text
    after_cancel = client.get("/api/v1/financial/entries", headers=admin, params=period)
    assert after_cancel.status_code == 200, after_cancel.text
    by_type = {item["entry_type"]: item for item in after_cancel.json()["items"]}
    assert set(by_type) == {"revenue", "reversal"}
    assert by_type["reversal"]["description"].startswith("Estorno:")
    assert "Banho" in by_type["reversal"]["description"]
    assert sale_id not in by_type["reversal"]["description"]


def test_auxiliary_catalogs_tenant_scoped_crud_and_pet_product_links(
    client, seed, auth_headers, db_session
) -> None:
    admin_a = auth_headers(seed.users["a_admin"])
    attendant_a = auth_headers(seed.users["a_attendant"])
    professional_a = auth_headers(seed.users["a_professional"])
    admin_b = auth_headers(seed.users["b_admin"])

    register = client.post(
        "/api/v1/tenants/register",
        json={
            "tenant_name": "Petshop Unidades",
            "timezone": "America/Sao_Paulo",
            "admin_name": "Admin Unidades",
            "admin_email": "admin.unidades@example.com",
            "admin_password": SEED_PASSWORD,
        },
    )
    assert register.status_code == 201, register.text
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin.unidades@example.com", "password": SEED_PASSWORD},
    )
    assert login.status_code == 200, login.text
    new_admin_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    default_units = client.get(
        "/api/v1/product-units", headers=new_admin_headers, params={"limit": 100}
    )
    assert default_units.status_code == 200, default_units.text
    assert {item["name"] for item in default_units.json()["items"]} >= {
        "un",
        "kg",
        "g",
        "L",
        "ml",
        "cx",
        "pct",
    }

    category = client.post(
        "/api/v1/product-categories", headers=admin_a, json={"name": "Rações"}
    )
    assert category.status_code == 201, category.text
    category_body = category.json()
    duplicate_category = client.post(
        "/api/v1/product-categories", headers=admin_a, json={"name": "  rações "}
    )
    _assert_error(duplicate_category, 409, "REFERENCE_ALREADY_EXISTS")
    forbidden_category = client.post(
        "/api/v1/product-categories", headers=attendant_a, json={"name": "Proibida"}
    )
    _assert_error(forbidden_category, 403, "FORBIDDEN")
    assert client.get(
        f"/api/v1/product-categories/{category_body['id']}", headers=admin_b
    ).status_code == 404

    unit = client.post("/api/v1/product-units", headers=admin_a, json={"name": "fardo"})
    assert unit.status_code == 201, unit.text
    unit_body = unit.json()
    assert client.get("/api/v1/product-units", headers=attendant_a).status_code == 200
    assert (
        client.get(f"/api/v1/product-units/{unit_body['id']}", headers=admin_b).status_code
        == 404
    )

    product = client.post(
        "/api/v1/products",
        headers=admin_a,
        json={
            "name": "Ração Fardo",
            "sku": "RAC-FARDO",
            "category_id": category_body["id"],
            "unit_id": unit_body["id"],
            "pack_quantity": 12,
            "price": "999,90",
            "stock_quantity": 3,
            "minimum_stock": 1,
        },
    )
    assert product.status_code == 201, product.text
    product_body = product.json()
    assert product_body["category_id"] == category_body["id"]
    assert product_body["category"] == "Rações"
    assert product_body["unit_id"] == unit_body["id"]
    assert product_body["unit"] == "fardo"
    assert product_body["pack_quantity"] == 12
    stored_product = db_session.get(Product, uuid.UUID(product_body["id"]))
    assert stored_product is not None
    assert stored_product.category_id == uuid.UUID(category_body["id"])
    assert stored_product.unit_id == uuid.UUID(unit_body["id"])

    species = client.post("/api/v1/pet-species", headers=attendant_a, json={"name": "cachorro"})
    assert species.status_code == 201, species.text
    species_body = species.json()
    breed = client.post(
        "/api/v1/pet-breeds",
        headers=attendant_a,
        json={"species_id": species_body["id"], "name": "SRD"},
    )
    assert breed.status_code == 201, breed.text
    breed_body = breed.json()
    duplicate_breed = client.post(
        "/api/v1/pet-breeds",
        headers=attendant_a,
        json={"species_id": species_body["id"], "name": "srd"},
    )
    _assert_error(duplicate_breed, 409, "REFERENCE_ALREADY_EXISTS")
    assert (
        client.post(
            "/api/v1/pet-species",
            headers=professional_a,
            json={"name": "Proibida"},
        ).status_code
        == 403
    )
    assert (
        client.get(f"/api/v1/pet-species/{species_body['id']}", headers=admin_b).status_code
        == 404
    )
    filtered_breeds = client.get(
        "/api/v1/pet-breeds",
        headers=attendant_a,
        params={"species_id": species_body["id"]},
    )
    assert filtered_breeds.status_code == 200, filtered_breeds.text
    assert [item["id"] for item in filtered_breeds.json()["items"]] == [breed_body["id"]]

    tutor = _create_tutor(client, attendant_a)
    pet_response = client.post(
        f"/api/v1/tutors/{tutor['id']}/pets",
        headers=attendant_a,
        json={
            "name": "Rex",
            "species_id": species_body["id"],
            "breed_id": breed_body["id"],
            "size": "medium",
        },
    )
    assert pet_response.status_code == 201, pet_response.text
    pet = pet_response.json()
    assert pet["species"] == "cachorro"
    assert pet["species_id"] == species_body["id"]
    assert pet["breed"] == "SRD"
    assert pet["breed_id"] == breed_body["id"]

    other_species = client.post(
        "/api/v1/pet-species", headers=admin_a, json={"name": "gato"}
    ).json()
    mismatch = client.post(
        f"/api/v1/tutors/{tutor['id']}/pets",
        headers=attendant_a,
        json={
            "name": "Mimi",
            "species_id": other_species["id"],
            "breed_id": breed_body["id"],
            "size": "small",
        },
    )
    _assert_error(mismatch, 422, "VALIDATION_ERROR")

    assert (
        client.get("/api/v1/product-categories", headers=admin_b).json()["items"] == []
    )
    assert client.get("/api/v1/pet-species", headers=admin_b).json()["items"] == []

    db_session.expire_all()
    stored_category = db_session.get(ProductCategory, uuid.UUID(category_body["id"]))
    stored_unit = db_session.get(ProductUnit, uuid.UUID(unit_body["id"]))
    assert stored_category is not None and stored_category.tenant_id == seed.tenants["a"].id
    assert stored_unit is not None and stored_unit.tenant_id == seed.tenants["a"].id
    assert db_session.scalars(select(Appointment)).all() == []


def test_product_names_and_auxiliary_delete_restrict_rules(
    client, seed, auth_headers
) -> None:
    admin_a = auth_headers(seed.users["a_admin"])
    attendant_a = auth_headers(seed.users["a_attendant"])
    admin_b = auth_headers(seed.users["b_admin"])

    product_name = client.post(
        "/api/v1/product-names", headers=admin_a, json={"name": "Ração Premium 10kg"}
    )
    assert product_name.status_code == 201, product_name.text
    product_name_body = product_name.json()
    assert set(product_name_body.keys()) == {"id", "name", "is_active"}
    assert product_name_body["name"] == "Ração Premium 10kg"

    duplicate_name = client.post(
        "/api/v1/product-names", headers=admin_a, json={"name": "  ração premium 10kg "}
    )
    _assert_error(duplicate_name, 409, "REFERENCE_ALREADY_EXISTS")
    _assert_error(
        client.post("/api/v1/product-names", headers=attendant_a, json={"name": "Proibido"}),
        403,
        "FORBIDDEN",
    )
    assert client.get("/api/v1/product-names", headers=attendant_a).status_code == 200
    assert (
        client.get(f"/api/v1/product-names/{product_name_body['id']}", headers=admin_b).status_code
        == 404
    )
    assert client.get("/api/v1/product-names", headers=admin_b).json()["items"] == []

    category = client.post(
        "/api/v1/product-categories", headers=admin_a, json={"name": "Rações"}
    ).json()
    unit = client.post(
        "/api/v1/product-units", headers=admin_a, json={"name": "un"}
    ).json()
    product = client.post(
        "/api/v1/products",
        headers=admin_a,
        json={
            "name_id": product_name_body["id"],
            "sku": "RAC-NAME-1",
            "category_id": category["id"],
            "unit_id": unit["id"],
            "pack_quantity": 1,
            "price": "10,00",
            "stock_quantity": 1,
        },
    )
    assert product.status_code == 201, product.text
    product_body = product.json()
    assert product_body["name_id"] == product_name_body["id"]
    assert product_body["name"] == "Ração Premium 10kg"

    second_name = client.post(
        "/api/v1/product-names", headers=admin_a, json={"name": "Ração Premium 15kg"}
    ).json()
    renamed = client.patch(
        f"/api/v1/product-names/{second_name['id']}",
        headers=admin_a,
        json={"name": "Ração Premium 15kg Especial"},
    )
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["name"] == "Ração Premium 15kg Especial"
    deactivated = client.post(
        f"/api/v1/product-names/{second_name['id']}/deactivate", headers=admin_a
    )
    assert deactivated.status_code == 200
    assert deactivated.json()["is_active"] is False
    reactivated = client.post(
        f"/api/v1/product-names/{second_name['id']}/reactivate", headers=admin_a
    )
    assert reactivated.status_code == 200
    assert reactivated.json()["is_active"] is True

    product_updated = client.patch(
        f"/api/v1/products/{product_body['id']}",
        headers=admin_a,
        json={"name_id": second_name["id"]},
    )
    assert product_updated.status_code == 200, product_updated.text
    assert product_updated.json()["name_id"] == second_name["id"]
    assert product_updated.json()["name"] == "Ração Premium 15kg Especial"

    _assert_error(
        client.delete(f"/api/v1/product-names/{second_name['id']}", headers=admin_a),
        409,
        "REFERENCE_IN_USE",
    )
    _assert_error(
        client.delete(f"/api/v1/product-categories/{category['id']}", headers=admin_a),
        409,
        "REFERENCE_IN_USE",
    )
    _assert_error(
        client.delete(f"/api/v1/product-units/{unit['id']}", headers=admin_a),
        409,
        "REFERENCE_IN_USE",
    )

    unused_name = client.post(
        "/api/v1/product-names", headers=admin_a, json={"name": "Nome Sem Uso"}
    ).json()
    assert (
        client.delete(f"/api/v1/product-names/{unused_name['id']}", headers=admin_a).status_code
        == 204
    )
    _assert_error(
        client.get(f"/api/v1/product-names/{unused_name['id']}", headers=admin_a),
        404,
        "NOT_FOUND",
    )


def test_expense_auxiliary_crud_and_expense_link(client, seed, auth_headers) -> None:
    admin_a = auth_headers(seed.users["a_admin"])
    attendant_a = auth_headers(seed.users["a_attendant"])
    admin_b = auth_headers(seed.users["b_admin"])

    _assert_error(
        client.get("/api/v1/expense-descriptions", headers=attendant_a),
        403,
        "FORBIDDEN",
    )
    _assert_error(
        client.post(
            "/api/v1/expense-categories", headers=attendant_a, json={"name": "Proibida"}
        ),
        403,
        "FORBIDDEN",
    )

    description = client.post(
        "/api/v1/expense-descriptions",
        headers=admin_a,
        json={"name": "Energia elétrica"},
    )
    assert description.status_code == 201, description.text
    description_body = description.json()
    assert description_body["name"] == "Energia elétrica"
    _assert_error(
        client.post(
            "/api/v1/expense-descriptions",
            headers=admin_a,
            json={"name": "energia elétrica"},
        ),
        409,
        "REFERENCE_ALREADY_EXISTS",
    )

    category = client.post(
        "/api/v1/expense-categories", headers=admin_a, json={"name": "Utilidades"}
    )
    assert category.status_code == 201, category.text
    category_body = category.json()

    expense = client.post(
        "/api/v1/financial/expenses",
        headers=admin_a,
        json={
            "description_id": description_body["id"],
            "category_id": category_body["id"],
            "amount": "240,00",
            "date": "2026-12-20",
        },
    )
    assert expense.status_code == 201, expense.text
    expense_body = expense.json()
    assert expense_body["description_id"] == description_body["id"]
    assert expense_body["description"] == "Energia elétrica"
    assert expense_body["category_id"] == category_body["id"]
    assert expense_body["category"] == "Utilidades"

    entries = client.get(
        "/api/v1/financial/entries",
        headers=admin_a,
        params={"start_date": "2026-12-20", "end_date": "2026-12-20"},
    )
    assert entries.status_code == 200, entries.text
    matching = next(item for item in entries.json()["items"] if item["id"] == expense_body["id"])
    assert matching["description_id"] == description_body["id"]
    assert matching["category_id"] == category_body["id"]

    _assert_error(
        client.delete(
            f"/api/v1/expense-descriptions/{description_body['id']}", headers=admin_a
        ),
        409,
        "REFERENCE_IN_USE",
    )
    _assert_error(
        client.delete(f"/api/v1/expense-categories/{category_body['id']}", headers=admin_a),
        409,
        "REFERENCE_IN_USE",
    )

    other_description = client.post(
        "/api/v1/expense-descriptions", headers=admin_a, json={"name": "Água"}
    ).json()
    assert (
        client.patch(
            f"/api/v1/expense-descriptions/{other_description['id']}",
            headers=admin_a,
            json={"name": "Água mineral"},
        ).json()["name"]
        == "Água mineral"
    )
    assert (
        client.post(
            f"/api/v1/expense-descriptions/{other_description['id']}/deactivate",
            headers=admin_a,
        ).json()["is_active"]
        is False
    )
    assert (
        client.post(
            f"/api/v1/expense-descriptions/{other_description['id']}/reactivate",
            headers=admin_a,
        ).json()["is_active"]
        is True
    )
    assert (
        client.delete(
            f"/api/v1/expense-descriptions/{other_description['id']}", headers=admin_a
        ).status_code
        == 204
    )
    assert client.get("/api/v1/expense-categories", headers=admin_b).json()["items"] == []
    assert (
        client.get(
            f"/api/v1/expense-categories/{category_body['id']}", headers=admin_b
        ).status_code
        == 404
    )


def test_pet_breed_update_and_auxiliary_delete_restrict_rules(
    client, seed, auth_headers
) -> None:
    attendant = auth_headers(seed.users["a_attendant"])
    admin_b = auth_headers(seed.users["b_admin"])

    dog = client.post("/api/v1/pet-species", headers=attendant, json={"name": "cachorro"}).json()
    cat = client.post("/api/v1/pet-species", headers=attendant, json={"name": "gato"}).json()
    breed = client.post(
        "/api/v1/pet-breeds",
        headers=attendant,
        json={"species_id": dog["id"], "name": "SRD"},
    )
    assert breed.status_code == 201, breed.text
    breed_body = breed.json()

    moved = client.patch(
        f"/api/v1/pet-breeds/{breed_body['id']}",
        headers=attendant,
        json={"name": "Sem Raça Definida", "species_id": cat["id"]},
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()["species_id"] == cat["id"]
    assert moved.json()["name"] == "Sem Raça Definida"

    tutor = _create_tutor(client, attendant)
    pet_response = client.post(
        f"/api/v1/tutors/{tutor['id']}/pets",
        headers=attendant,
        json={
            "name": "Mimi",
            "species_id": cat["id"],
            "breed_id": breed_body["id"],
            "size": "small",
        },
    )
    assert pet_response.status_code == 201, pet_response.text

    _assert_error(
        client.delete(f"/api/v1/pet-breeds/{breed_body['id']}", headers=attendant),
        409,
        "REFERENCE_IN_USE",
    )
    _assert_error(
        client.delete(f"/api/v1/pet-species/{cat['id']}", headers=attendant),
        409,
        "REFERENCE_IN_USE",
    )
    unused_species = client.post(
        "/api/v1/pet-species", headers=attendant, json={"name": "coelho"}
    ).json()
    assert (
        client.delete(f"/api/v1/pet-species/{unused_species['id']}", headers=attendant).status_code
        == 204
    )
    assert (
        client.get(f"/api/v1/pet-species/{dog['id']}", headers=admin_b).status_code == 404
    )
