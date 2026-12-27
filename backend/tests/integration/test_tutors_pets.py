import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select

from app.models import (
    Appointment,
    Pet,
    Product,
    ProductCategory,
    ProductName,
    ProductUnit,
    Sale,
    SaleItem,
    Service,
    Tutor,
)


def _assert_error(response, status_code: int, code: str) -> dict[str, Any]:
    assert response.status_code == status_code, response.text
    body = response.json()
    assert body["code"] == code
    assert isinstance(body["message"], str) and body["message"]
    return body


def _tutor_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": "João Tutor",
        "phone": "+5511999999999",
        "email": "joao.tutor@example.com",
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


def _create_tutor(client, headers: dict[str, str], **overrides: object) -> dict[str, Any]:
    response = client.post(
        "/api/v1/tutors",
        headers=headers,
        json=_tutor_payload(**overrides),
    )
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


def _db_tutor(db_session, tutor_id: str) -> Tutor:
    db_session.expire_all()
    tutor = db_session.get(Tutor, uuid.UUID(tutor_id))
    assert tutor is not None
    return tutor


def _db_pet(db_session, pet_id: str) -> Pet:
    db_session.expire_all()
    pet = db_session.get(Pet, uuid.UUID(pet_id))
    assert pet is not None
    return pet


def _history_ids(body: dict[str, Any]) -> list[str]:
    return [item["id"] for item in body["items"]]


def test_tutor_crud_partial_update_and_validation(client, seed, auth_headers, db_session) -> None:
    attendant_headers = auth_headers(seed.users["a_attendant"])

    created_response = client.post(
        "/api/v1/tutors",
        headers=attendant_headers,
        json=_tutor_payload(
            name="  João Tutor  ",
            phone="  +5511999999999  ",
            email="  Joao.Tutor@Example.COM  ",
            notes="  Prefere contato por WhatsApp  ",
        ),
    )
    assert created_response.status_code == 201, created_response.text
    created = created_response.json()
    assert set(created.keys()) == {
        "id",
        "name",
        "phone",
        "email",
        "notes",
        "is_active",
    }
    assert created["name"] == "João Tutor"
    assert created["phone"] == "+5511999999999"
    assert created["email"] == "Joao.Tutor@Example.COM"
    assert created["notes"] == "Prefere contato por WhatsApp"
    assert created["is_active"] is True

    db_tutor = _db_tutor(db_session, created["id"])
    assert db_tutor.tenant_id == seed.tenants["a"].id
    assert db_tutor.name == "João Tutor"
    assert db_tutor.email == "Joao.Tutor@Example.COM"
    assert db_tutor.notes == "Prefere contato por WhatsApp"

    minimal = _create_tutor(
        client,
        attendant_headers,
        name="Tutor Mínimo",
        phone=None,
        email=None,
        notes=None,
    )
    assert minimal["phone"] is None
    assert minimal["email"] is None
    assert minimal["notes"] is None
    assert minimal["is_active"] is True

    detail = client.get(f"/api/v1/tutors/{created['id']}", headers=attendant_headers)
    assert detail.status_code == 200, detail.text
    assert detail.json() == created

    rename = client.patch(
        f"/api/v1/tutors/{created['id']}",
        headers=attendant_headers,
        json={"name": "  João Renomeado  "},
    )
    assert rename.status_code == 200, rename.text
    assert rename.json()["name"] == "João Renomeado"
    assert rename.json()["phone"] == created["phone"]
    assert rename.json()["email"] == created["email"]
    assert rename.json()["notes"] == created["notes"]

    clear_and_change = client.patch(
        f"/api/v1/tutors/{created['id']}",
        headers=attendant_headers,
        json={
            "phone": None,
            "email": "novo.contato@example.com",
            "notes": None,
        },
    )
    assert clear_and_change.status_code == 200, clear_and_change.text
    assert clear_and_change.json()["phone"] is None
    assert clear_and_change.json()["email"] == "novo.contato@example.com"
    assert clear_and_change.json()["notes"] is None
    assert clear_and_change.json()["name"] == "João Renomeado"

    empty_patch = client.patch(
        f"/api/v1/tutors/{created['id']}",
        headers=attendant_headers,
        json={},
    )
    assert empty_patch.status_code == 200, empty_patch.text
    assert empty_patch.json() == clear_and_change.json()

    blank_optional = client.patch(
        f"/api/v1/tutors/{created['id']}",
        headers=attendant_headers,
        json={"phone": "   ", "email": "", "notes": "  "},
    )
    assert blank_optional.status_code == 200, blank_optional.text
    assert blank_optional.json()["phone"] is None
    assert blank_optional.json()["email"] is None
    assert blank_optional.json()["notes"] is None

    invalid_name = client.patch(
        f"/api/v1/tutors/{created['id']}",
        headers=attendant_headers,
        json={"name": None},
    )
    body = _assert_error(invalid_name, 422, "VALIDATION_ERROR")
    assert any(error["field"] == "name" for error in body["errors"])

    for payload in (
        _tutor_payload(name="   "),
        _tutor_payload(name="n" * 151),
        _tutor_payload(phone="1" * 31),
        _tutor_payload(email="sem-arroba"),
        _tutor_payload(email="a@b"),
        _tutor_payload(notes=123),
        {**_tutor_payload(email="extra.tutor@example.com"), "tenant_id": "x"},
        {**_tutor_payload(email="extra.isactive@example.com"), "is_active": False},
        {**_tutor_payload(email="extra.id@example.com"), "id": str(uuid.uuid4())},
    ):
        response = client.post("/api/v1/tutors", headers=attendant_headers, json=payload)
        body = _assert_error(response, 422, "VALIDATION_ERROR")
        assert body["errors"]
        assert all(error["field"] for error in body["errors"])

    missing_required = client.post("/api/v1/tutors", headers=attendant_headers, json={})
    body = _assert_error(missing_required, 422, "VALIDATION_ERROR")
    assert any(error["field"] == "name" for error in body["errors"])

    for extra_key, extra_value in (
        ("tenant_id", str(seed.tenants["b"].id)),
        ("is_active", False),
        ("id", str(uuid.uuid4())),
        ("desconhecido", "valor"),
    ):
        response = client.patch(
            f"/api/v1/tutors/{created['id']}",
            headers=attendant_headers,
            json={extra_key: extra_value},
        )
        body = _assert_error(response, 422, "VALIDATION_ERROR")
        assert any(error["field"] == extra_key for error in body["errors"])

    unchanged = _db_tutor(db_session, created["id"])
    assert unchanged.name == "João Renomeado"
    assert unchanged.phone is None
    assert unchanged.email is None
    assert unchanged.notes is None

    missing_detail = client.get(f"/api/v1/tutors/{uuid.uuid4()}", headers=attendant_headers)
    body = _assert_error(missing_detail, 404, "NOT_FOUND")
    assert body["message"] == "Recurso não encontrado."

    missing_patch = client.patch(
        f"/api/v1/tutors/{uuid.uuid4()}",
        headers=attendant_headers,
        json={"name": "Fantasma"},
    )
    _assert_error(missing_patch, 404, "NOT_FOUND")


def test_tutor_search_partial_case_insensitive_pagination_and_include_inactive(
    client, seed, auth_headers
) -> None:
    headers = auth_headers(seed.users["a_attendant"])

    ana = _create_tutor(
        client,
        headers,
        name="Ana Paula",
        phone="+5511911111111",
        email="ana.paula@example.com",
    )
    bruno = _create_tutor(
        client,
        headers,
        name="Bruno Silva",
        phone="+5511922222222",
        email="bruno.silva@example.com",
    )
    carla = _create_tutor(
        client,
        headers,
        name="Carla Souza",
        phone="+5511933333333",
        email="carla.souza@example.com",
    )
    daniela = _create_tutor(
        client,
        headers,
        name="Daniela Lima",
        phone="+5511944444444",
        email="daniela.lima@example.com",
    )

    deactivate = client.post(f"/api/v1/tutors/{daniela['id']}/deactivate", headers=headers)
    assert deactivate.status_code == 200, deactivate.text
    assert deactivate.json()["is_active"] is False

    default_list = client.get("/api/v1/tutors", headers=headers)
    assert default_list.status_code == 200, default_list.text
    default_body = default_list.json()
    assert default_body["total"] == 3
    assert default_body["limit"] == 50
    assert default_body["offset"] == 0
    assert {item["id"] for item in default_body["items"]} == {
        ana["id"],
        bruno["id"],
        carla["id"],
    }

    inactive_list = client.get("/api/v1/tutors?include_inactive=true", headers=headers)
    assert inactive_list.status_code == 200, inactive_list.text
    assert inactive_list.json()["total"] == 4
    assert {item["id"] for item in inactive_list.json()["items"]} == {
        ana["id"],
        bruno["id"],
        carla["id"],
        daniela["id"],
    }

    search_cases = {
        "ANA": {ana["id"]},
        "paula": {ana["id"]},
        "BRUNO": {bruno["id"]},
        "+551193333": {carla["id"]},
        "DANIELA.LIMA": set(),
        "EXAMPLE.COM": {ana["id"], bruno["id"], carla["id"]},
    }
    for query, expected_ids in search_cases.items():
        response = client.get(
            "/api/v1/tutors",
            headers=headers,
            params={"q": query},
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["total"] == len(expected_ids), (query, body)
        assert {item["id"] for item in body["items"]} == expected_ids

    inactive_search = client.get(
        "/api/v1/tutors",
        headers=headers,
        params={"q": "DANIELA.LIMA@EXAMPLE", "include_inactive": "true"},
    )
    assert inactive_search.status_code == 200, inactive_search.text
    assert inactive_search.json()["total"] == 1
    assert inactive_search.json()["items"][0]["id"] == daniela["id"]

    blank_search = client.get("/api/v1/tutors", headers=headers, params={"q": "   "})
    assert blank_search.status_code == 200, blank_search.text
    assert blank_search.json()["total"] == 3

    first_page = client.get(
        "/api/v1/tutors", headers=headers, params={"limit": 2, "offset": 0}
    ).json()
    second_page = client.get(
        "/api/v1/tutors", headers=headers, params={"limit": 2, "offset": 2}
    ).json()
    assert first_page["total"] == second_page["total"] == 3
    assert len(first_page["items"]) == 2
    assert len(second_page["items"]) == 1
    paged_ids = [item["id"] for item in first_page["items"] + second_page["items"]]
    assert len(paged_ids) == len(set(paged_ids)) == 3
    assert set(paged_ids) == {ana["id"], bruno["id"], carla["id"]}

    past_end = client.get(
        "/api/v1/tutors", headers=headers, params={"limit": 2, "offset": 10}
    ).json()
    assert past_end["items"] == []
    assert past_end["total"] == 3

    for query in ("limit=0", "limit=101", "offset=-1"):
        invalid = client.get(f"/api/v1/tutors?{query}", headers=headers)
        body = _assert_error(invalid, 422, "VALIDATION_ERROR")
        field = query.split("=")[0]
        assert any(error["field"] == field for error in body["errors"])


def test_tutor_and_pet_soft_delete_reactivation_and_delete_returns_405(
    client, seed, auth_headers, db_session
) -> None:
    headers = auth_headers(seed.users["a_attendant"])
    tutor = _create_tutor(client, headers, name="Tutor Ciclo", email="ciclo@example.com")
    pet = _create_pet(client, headers, tutor["id"], name="Pet Ciclo")

    deactivated_pet = client.post(f"/api/v1/pets/{pet['id']}/deactivate", headers=headers)
    assert deactivated_pet.status_code == 200, deactivated_pet.text
    assert deactivated_pet.json()["is_active"] is False
    assert _db_pet(db_session, pet["id"]).is_active is False

    repeated_deactivate = client.post(f"/api/v1/pets/{pet['id']}/deactivate", headers=headers)
    assert repeated_deactivate.status_code == 200
    assert repeated_deactivate.json()["is_active"] is False

    default_pets = client.get(f"/api/v1/tutors/{tutor['id']}/pets", headers=headers)
    assert default_pets.status_code == 200, default_pets.text
    assert default_pets.json()["total"] == 0
    assert default_pets.json()["items"] == []

    all_pets = client.get(
        f"/api/v1/tutors/{tutor['id']}/pets?include_inactive=true",
        headers=headers,
    )
    assert all_pets.status_code == 200, all_pets.text
    assert all_pets.json()["total"] == 1
    assert all_pets.json()["items"][0]["id"] == pet["id"]
    assert all_pets.json()["items"][0]["is_active"] is False

    inactive_pet_detail = client.get(f"/api/v1/pets/{pet['id']}", headers=headers)
    assert inactive_pet_detail.status_code == 200, inactive_pet_detail.text
    assert inactive_pet_detail.json()["is_active"] is False

    reactivated_pet = client.post(f"/api/v1/pets/{pet['id']}/reactivate", headers=headers)
    assert reactivated_pet.status_code == 200, reactivated_pet.text
    assert reactivated_pet.json()["is_active"] is True
    assert _db_pet(db_session, pet["id"]).is_active is True

    repeated_reactivate = client.post(f"/api/v1/pets/{pet['id']}/reactivate", headers=headers)
    assert repeated_reactivate.status_code == 200
    assert repeated_reactivate.json()["is_active"] is True

    deactivated_tutor = client.post(f"/api/v1/tutors/{tutor['id']}/deactivate", headers=headers)
    assert deactivated_tutor.status_code == 200, deactivated_tutor.text
    assert deactivated_tutor.json()["is_active"] is False
    assert _db_tutor(db_session, tutor["id"]).is_active is False

    default_tutors = client.get("/api/v1/tutors", headers=headers)
    assert default_tutors.json()["total"] == 0

    inactive_tutors = client.get("/api/v1/tutors?include_inactive=true", headers=headers)
    assert inactive_tutors.json()["total"] == 1
    assert inactive_tutors.json()["items"][0]["id"] == tutor["id"]

    still_lists_pets = client.get(f"/api/v1/tutors/{tutor['id']}/pets", headers=headers)
    assert still_lists_pets.status_code == 200
    assert still_lists_pets.json()["total"] == 1

    reactivated_tutor = client.post(f"/api/v1/tutors/{tutor['id']}/reactivate", headers=headers)
    assert reactivated_tutor.status_code == 200, reactivated_tutor.text
    assert reactivated_tutor.json()["is_active"] is True

    for path in (
        f"/api/v1/tutors/{tutor['id']}",
        f"/api/v1/tutors/{tutor['id']}/pets",
        f"/api/v1/pets/{pet['id']}",
        "/api/v1/tutors",
    ):
        response = client.delete(path, headers=headers)
        body = _assert_error(response, 405, "METHOD_NOT_ALLOWED")
        assert body["message"] == "Método não permitido."

    assert _db_tutor(db_session, tutor["id"]) is not None
    assert _db_pet(db_session, pet["id"]) is not None


def test_nested_pet_crud_partial_update_and_validation(
    client, seed, auth_headers, db_session
) -> None:
    headers = auth_headers(seed.users["a_attendant"])
    tutor = _create_tutor(client, headers, name="Tutor dos Pets", email="pets.tutor@example.com")
    second_tutor = _create_tutor(
        client, headers, name="Outro Tutor", email="outro.tutor@example.com"
    )

    created_response = client.post(
        f"/api/v1/tutors/{tutor['id']}/pets",
        headers=headers,
        json=_pet_payload(
            name="  Rex  ",
            species="  cachorro  ",
            breed="  SRD  ",
            size="medium",
            birth_date="2022-05-10",
            weight_kg="12.5",
            health_notes="  Alergia a shampoo com perfume  ",
        ),
    )
    assert created_response.status_code == 201, created_response.text
    created = created_response.json()
    assert set(created.keys()) == {
        "id",
        "tutor_id",
        "name",
        "species",
        "species_id",
        "breed",
        "breed_id",
        "size",
        "birth_date",
        "weight_kg",
        "health_notes",
        "is_active",
    }
    assert created["tutor_id"] == tutor["id"]
    assert created["name"] == "Rex"
    assert created["species"] == "cachorro"
    assert created["breed"] == "SRD"
    assert created["size"] == "medium"
    assert created["birth_date"] == "2022-05-10"
    assert created["weight_kg"] == "12.50"
    assert created["health_notes"] == "Alergia a shampoo com perfume"
    assert created["is_active"] is True

    db_pet = _db_pet(db_session, created["id"])
    assert db_pet.tenant_id == seed.tenants["a"].id
    assert db_pet.tutor_id == uuid.UUID(tutor["id"])
    assert db_pet.weight_kg == Decimal("12.50")
    assert db_pet.birth_date == date(2022, 5, 10)

    minimal = _create_pet(
        client,
        headers,
        tutor["id"],
        name="Mimi",
        species="gato",
        breed=None,
        size="small",
        birth_date=None,
        weight_kg=None,
        health_notes=None,
    )
    assert minimal["tutor_id"] == tutor["id"]
    assert minimal["breed"] is None
    assert minimal["birth_date"] is None
    assert minimal["weight_kg"] is None
    assert minimal["health_notes"] is None
    assert minimal["is_active"] is True

    list_pets = client.get(f"/api/v1/tutors/{tutor['id']}/pets", headers=headers)
    assert list_pets.status_code == 200, list_pets.text
    list_body = list_pets.json()
    assert list_body["total"] == 2
    assert list_body["limit"] == 50
    assert list_body["offset"] == 0
    assert {item["id"] for item in list_body["items"]} == {
        created["id"],
        minimal["id"],
    }

    paged = client.get(
        f"/api/v1/tutors/{tutor['id']}/pets?limit=1&offset=1", headers=headers
    ).json()
    assert paged["total"] == 2
    assert len(paged["items"]) == 1
    assert paged["items"][0]["id"] in {created["id"], minimal["id"]}

    other_tutor_pets = client.get(f"/api/v1/tutors/{second_tutor['id']}/pets", headers=headers)
    assert other_tutor_pets.status_code == 200, other_tutor_pets.text
    assert other_tutor_pets.json()["total"] == 0
    assert other_tutor_pets.json()["items"] == []

    detail = client.get(f"/api/v1/pets/{created['id']}", headers=headers)
    assert detail.status_code == 200, detail.text
    assert detail.json() == created

    updated = client.patch(
        f"/api/v1/pets/{created['id']}",
        headers=headers,
        json={
            "name": "  Rex Atualizado  ",
            "species": "  cão  ",
            "breed": "  Vira-lata  ",
            "size": "large",
            "birth_date": "2021-01-31",
            "weight_kg": "7.25",
            "health_notes": "  Sem alergias  ",
        },
    )
    assert updated.status_code == 200, updated.text
    updated_body = updated.json()
    assert updated_body["name"] == "Rex Atualizado"
    assert updated_body["species"] == "cão"
    assert updated_body["breed"] == "Vira-lata"
    assert updated_body["size"] == "large"
    assert updated_body["birth_date"] == "2021-01-31"
    assert updated_body["weight_kg"] == "7.25"
    assert updated_body["health_notes"] == "Sem alergias"
    assert updated_body["tutor_id"] == tutor["id"]
    assert _db_pet(db_session, created["id"]).weight_kg == Decimal("7.25")

    cleared = client.patch(
        f"/api/v1/pets/{created['id']}",
        headers=headers,
        json={
            "breed": None,
            "birth_date": None,
            "weight_kg": None,
            "health_notes": None,
        },
    )
    assert cleared.status_code == 200, cleared.text
    cleared_body = cleared.json()
    assert cleared_body["breed"] is None
    assert cleared_body["birth_date"] is None
    assert cleared_body["weight_kg"] is None
    assert cleared_body["health_notes"] is None
    assert cleared_body["name"] == "Rex Atualizado"
    assert cleared_body["size"] == "large"

    empty_patch = client.patch(f"/api/v1/pets/{created['id']}", headers=headers, json={})
    assert empty_patch.status_code == 200, empty_patch.text
    assert empty_patch.json() == cleared_body

    before = _db_pet(db_session, created["id"])
    snapshot = (
        before.name,
        before.species,
        before.breed,
        before.size,
        before.birth_date,
        before.weight_kg,
        before.health_notes,
        before.tutor_id,
        before.is_active,
    )

    invalid_create_cases: list[tuple[dict[str, object], str]] = [
        (_pet_payload(name="   "), "name"),
        (_pet_payload(name="p" * 121), "name"),
        (_pet_payload(species="   "), "species"),
        (_pet_payload(species="s" * 61), "species"),
        (_pet_payload(breed="b" * 81), "breed"),
        (_pet_payload(size="giant"), "size"),
        (_pet_payload(size=""), "size"),
        (_pet_payload(birth_date="31-01-2021"), "birth_date"),
        (_pet_payload(weight_kg="-1.00"), "weight_kg"),
        (_pet_payload(weight_kg="12.345"), "weight_kg"),
        (_pet_payload(weight_kg="10000.00"), "weight_kg"),
        (_pet_payload(weight_kg=12.5), "weight_kg"),
        (_pet_payload(weight_kg="abc"), "weight_kg"),
        (
            {**_pet_payload(name="Extra Tenant"), "tenant_id": str(seed.tenants["b"].id)},
            "tenant_id",
        ),
        (
            {**_pet_payload(name="Extra Tutor"), "tutor_id": second_tutor["id"]},
            "tutor_id",
        ),
        ({**_pet_payload(name="Extra Ativo"), "is_active": False}, "is_active"),
    ]
    for payload, expected_field in invalid_create_cases:
        response = client.post(
            f"/api/v1/tutors/{tutor['id']}/pets",
            headers=headers,
            json=payload,
        )
        body = _assert_error(response, 422, "VALIDATION_ERROR")
        assert any(error["field"] == expected_field for error in body["errors"]), (
            expected_field,
            body,
        )

    missing_fields = client.post(
        f"/api/v1/tutors/{tutor['id']}/pets",
        headers=headers,
        json={},
    )
    body = _assert_error(missing_fields, 422, "VALIDATION_ERROR")
    missing_names = {error["field"] for error in body["errors"]}
    assert {"name", "species", "size"} <= missing_names

    invalid_update_cases: list[tuple[dict[str, object], str]] = [
        ({"name": "   "}, "name"),
        ({"name": None}, "name"),
        ({"species": ""}, "species"),
        ({"species": None}, "species"),
        ({"size": "giant"}, "size"),
        ({"size": None}, "size"),
        ({"birth_date": "data-invalida"}, "birth_date"),
        ({"weight_kg": "-0.01"}, "weight_kg"),
        ({"weight_kg": "12.345"}, "weight_kg"),
        ({"weight_kg": 12.5}, "weight_kg"),
        ({"weight_kg": "99999.99"}, "weight_kg"),
        ({"tenant_id": str(seed.tenants["b"].id)}, "tenant_id"),
        ({"tutor_id": second_tutor["id"]}, "tutor_id"),
        ({"is_active": False}, "is_active"),
        ({"id": str(uuid.uuid4())}, "id"),
    ]
    for payload, expected_field in invalid_update_cases:
        response = client.patch(f"/api/v1/pets/{created['id']}", headers=headers, json=payload)
        body = _assert_error(response, 422, "VALIDATION_ERROR")
        assert any(error["field"] == expected_field for error in body["errors"]), (
            expected_field,
            body,
        )

    after = _db_pet(db_session, created["id"])
    assert (
        after.name,
        after.species,
        after.breed,
        after.size,
        after.birth_date,
        after.weight_kg,
        after.health_notes,
        after.tutor_id,
        after.is_active,
    ) == snapshot

    for query in ("limit=0", "limit=101", "offset=-1"):
        invalid_page = client.get(f"/api/v1/tutors/{tutor['id']}/pets?{query}", headers=headers)
        body = _assert_error(invalid_page, 422, "VALIDATION_ERROR")
        field = query.split("=")[0]
        assert any(error["field"] == field for error in body["errors"])

    for missing_id in (uuid.uuid4(),):
        for method, path, payload in (
            ("GET", f"/api/v1/pets/{missing_id}", None),
            ("PATCH", f"/api/v1/pets/{missing_id}", {"name": "Fantasma"}),
            ("POST", f"/api/v1/pets/{missing_id}/deactivate", None),
            ("POST", f"/api/v1/pets/{missing_id}/reactivate", None),
            ("GET", f"/api/v1/pets/{missing_id}/history", None),
        ):
            kwargs: dict[str, Any] = {"headers": headers}
            if payload is not None:
                kwargs["json"] = payload
            response = client.request(method, path, **kwargs)
            _assert_error(response, 404, "NOT_FOUND")
        for method, path, payload in (
            ("GET", f"/api/v1/tutors/{missing_id}/pets", None),
            ("POST", f"/api/v1/tutors/{missing_id}/pets", _pet_payload()),
            ("GET", f"/api/v1/tutors/{missing_id}/history", None),
        ):
            kwargs = {"headers": headers}
            if payload is not None:
                kwargs["json"] = payload
            response = client.request(method, path, **kwargs)
            _assert_error(response, 404, "NOT_FOUND")


def test_pet_creation_rejects_inactive_tutor(client, seed, auth_headers, db_session) -> None:
    headers = auth_headers(seed.users["a_attendant"])
    tutor = _create_tutor(client, headers, name="Tutor Inativo", email="inativo.tutor@example.com")
    deactivate = client.post(f"/api/v1/tutors/{tutor['id']}/deactivate", headers=headers)
    assert deactivate.status_code == 200

    before_pets = int(db_session.scalar(select(func.count()).select_from(Pet)) or 0)
    blocked = client.post(
        f"/api/v1/tutors/{tutor['id']}/pets",
        headers=headers,
        json=_pet_payload(name="Pet Bloqueado"),
    )
    body = _assert_error(blocked, 422, "INACTIVE_REFERENCE")
    assert body["message"]
    assert "Tutor" in body["message"] or "tutor" in body["message"]
    db_session.expire_all()
    after_pets = int(db_session.scalar(select(func.count()).select_from(Pet)) or 0)
    assert after_pets == before_pets

    reactivate = client.post(f"/api/v1/tutors/{tutor['id']}/reactivate", headers=headers)
    assert reactivate.status_code == 200
    allowed = _create_pet(client, headers, tutor["id"], name="Pet Permitido")
    assert allowed["is_active"] is True


def test_empty_tutor_and_pet_history(client, seed, auth_headers) -> None:
    headers = auth_headers(seed.users["a_attendant"])
    tutor = _create_tutor(
        client, headers, name="Tutor Sem Histórico", email="sem.historico@example.com"
    )
    pet = _create_pet(client, headers, tutor["id"], name="Pet Sem Histórico")

    for path in (
        f"/api/v1/tutors/{tutor['id']}/history",
        f"/api/v1/pets/{pet['id']}/history",
    ):
        response = client.get(path, headers=headers)
        assert response.status_code == 200, response.text
        assert response.json() == {
            "items": [],
            "total": 0,
            "limit": 50,
            "offset": 0,
        }

        paged_empty = client.get(path, headers=headers, params={"limit": 10, "offset": 0})
        assert paged_empty.status_code == 200
        assert paged_empty.json() == {
            "items": [],
            "total": 0,
            "limit": 10,
            "offset": 0,
        }

        for query in ("limit=0", "limit=101", "offset=-1"):
            invalid = client.get(f"{path}?{query}", headers=headers)
            body = _assert_error(invalid, 422, "VALIDATION_ERROR")
            field = query.split("=")[0]
            assert any(error["field"] == field for error in body["errors"])


def _seed_history_records(
    db_session,
    seed,
    *,
    tutor_id: uuid.UUID,
    rex_id: uuid.UUID,
    mimi_id: uuid.UUID,
) -> dict[str, Any]:
    tenant_id = seed.tenants["a"].id
    admin_id = seed.users["a_admin"].id
    attendant_id = seed.users["a_attendant"].id
    professional_id = seed.users["a_professional"].id

    service = Service(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name="Banho",
        estimated_duration_minutes=60,
        price_small=Decimal("40.00"),
        price_medium=Decimal("60.00"),
        price_large=Decimal("80.00"),
        is_active=True,
    )
    product_name = ProductName(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name="Ração Premium",
        is_active=True,
    )
    category = ProductCategory(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name="Rações",
        is_active=True,
    )
    unit = ProductUnit(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name="un",
        is_active=True,
    )
    db_session.add_all([service, product_name, category, unit])
    db_session.flush()
    product = Product(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name_id=product_name.id,
        name="Ração Premium",
        sku="HIST-RAC-1",
        category_id=category.id,
        category="Rações",
        unit_id=unit.id,
        pack_quantity=1,
        price=Decimal("50.00"),
        stock_quantity=10,
        minimum_stock=2,
        is_active=True,
    )
    db_session.add(product)
    db_session.flush()

    a1 = Appointment(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        tutor_id=tutor_id,
        pet_id=rex_id,
        service_id=service.id,
        professional_id=professional_id,
        start_at=datetime(2026, 12, 20, 13, 0, tzinfo=UTC),
        duration_minutes=60,
        status="concluido",
    )
    a2 = Appointment(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        tutor_id=tutor_id,
        pet_id=mimi_id,
        service_id=service.id,
        professional_id=professional_id,
        start_at=datetime(2026, 12, 22, 14, 0, tzinfo=UTC),
        duration_minutes=60,
        status="agendado",
    )
    a3 = Appointment(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        tutor_id=tutor_id,
        pet_id=mimi_id,
        service_id=service.id,
        professional_id=professional_id,
        start_at=datetime(2026, 12, 23, 15, 0, tzinfo=UTC),
        duration_minutes=60,
        status="concluido",
    )
    db_session.add_all([a1, a2, a3])
    db_session.flush()

    s1 = Sale(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        tutor_id=tutor_id,
        pet_id=rex_id,
        payment_method="pix",
        total_amount=Decimal("110.00"),
        status="finalizada",
        created_by_user_id=attendant_id,
        created_at=datetime(2026, 12, 21, 15, 0, tzinfo=UTC),
        cancelled_at=None,
        cancelled_by_user_id=None,
    )
    s2 = Sale(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        tutor_id=None,
        pet_id=None,
        payment_method="cash",
        total_amount=Decimal("50.00"),
        status="finalizada",
        created_by_user_id=admin_id,
        created_at=datetime(2026, 12, 23, 16, 30, tzinfo=UTC),
        cancelled_at=None,
        cancelled_by_user_id=None,
    )
    s3 = Sale(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        tutor_id=tutor_id,
        pet_id=mimi_id,
        payment_method="debit_card",
        total_amount=Decimal("30.00"),
        status="cancelada",
        created_by_user_id=attendant_id,
        created_at=datetime(2026, 12, 19, 12, 0, tzinfo=UTC),
        cancelled_at=datetime(2026, 12, 19, 13, 0, tzinfo=UTC),
        cancelled_by_user_id=admin_id,
    )
    db_session.add_all([s1, s2, s3])
    db_session.flush()

    db_session.add_all(
        [
            SaleItem(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                sale_id=s1.id,
                item_type="service",
                product_id=None,
                appointment_id=a1.id,
                description="Banho",
                quantity=1,
                unit_price=Decimal("60.00"),
                subtotal=Decimal("60.00"),
            ),
            SaleItem(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                sale_id=s1.id,
                item_type="product",
                product_id=product.id,
                appointment_id=None,
                description="Ração Premium",
                quantity=1,
                unit_price=Decimal("50.00"),
                subtotal=Decimal("50.00"),
            ),
            SaleItem(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                sale_id=s2.id,
                item_type="service",
                product_id=None,
                appointment_id=a3.id,
                description="Banho",
                quantity=1,
                unit_price=Decimal("50.00"),
                subtotal=Decimal("50.00"),
            ),
        ]
    )
    db_session.commit()
    return {
        "service": service,
        "product": product,
        "a1": a1,
        "a2": a2,
        "a3": a3,
        "s1": s1,
        "s2": s2,
        "s3": s3,
    }


def test_tutor_and_pet_history_union_order_values_and_inactive_references(
    client, seed, auth_headers, db_session
) -> None:
    headers = auth_headers(seed.users["a_attendant"])
    admin_headers = auth_headers(seed.users["a_admin"])
    tutor = _create_tutor(client, headers, name="Tutor Histórico", email="historico@example.com")
    rex = _create_pet(
        client,
        headers,
        tutor["id"],
        name="Rex",
        species="cachorro",
        size="medium",
    )
    mimi = _create_pet(
        client,
        headers,
        tutor["id"],
        name="Mimi",
        species="gato",
        size="small",
        breed=None,
        birth_date=None,
        weight_kg=None,
        health_notes=None,
    )
    seeded = _seed_history_records(
        db_session,
        seed,
        tutor_id=uuid.UUID(tutor["id"]),
        rex_id=uuid.UUID(rex["id"]),
        mimi_id=uuid.UUID(mimi["id"]),
    )

    tutor_history = client.get(f"/api/v1/tutors/{tutor['id']}/history", headers=headers)
    assert tutor_history.status_code == 200, tutor_history.text
    tutor_body = tutor_history.json()
    assert tutor_body["total"] == 6
    assert tutor_body["limit"] == 50
    assert tutor_body["offset"] == 0
    assert _history_ids(tutor_body) == [
        str(seeded["s2"].id),
        str(seeded["a3"].id),
        str(seeded["a2"].id),
        str(seeded["s1"].id),
        str(seeded["a1"].id),
        str(seeded["s3"].id),
    ]
    by_id = {item["id"]: item for item in tutor_body["items"]}
    expected_timetz = "-03:00"
    assert by_id[str(seeded["a1"].id)] == {
        "type": "appointment",
        "id": str(seeded["a1"].id),
        "occurred_at": f"2026-12-20T10:00:00{expected_timetz}",
        "description": "Banho — Rex",
        "status": "concluido",
        "amount": "60.00",
    }
    assert by_id[str(seeded["a2"].id)] == {
        "type": "appointment",
        "id": str(seeded["a2"].id),
        "occurred_at": f"2026-12-22T11:00:00{expected_timetz}",
        "description": "Banho — Mimi",
        "status": "agendado",
        "amount": None,
    }
    assert by_id[str(seeded["a3"].id)] == {
        "type": "appointment",
        "id": str(seeded["a3"].id),
        "occurred_at": f"2026-12-23T12:00:00{expected_timetz}",
        "description": "Banho — Mimi",
        "status": "concluido",
        "amount": "50.00",
    }
    assert by_id[str(seeded["s1"].id)] == {
        "type": "sale",
        "id": str(seeded["s1"].id),
        "occurred_at": f"2026-12-21T12:00:00{expected_timetz}",
        "description": "Banho, Ração Premium",
        "status": "finalizada",
        "amount": "110.00",
    }
    assert by_id[str(seeded["s2"].id)] == {
        "type": "sale",
        "id": str(seeded["s2"].id),
        "occurred_at": f"2026-12-23T13:30:00{expected_timetz}",
        "description": "Banho",
        "status": "finalizada",
        "amount": "50.00",
    }
    assert by_id[str(seeded["s3"].id)] == {
        "type": "sale",
        "id": str(seeded["s3"].id),
        "occurred_at": f"2026-12-19T09:00:00{expected_timetz}",
        "description": "Venda",
        "status": "cancelada",
        "amount": "30.00",
    }
    assert all(
        set(item.keys()) == {"type", "id", "occurred_at", "description", "status", "amount"}
        for item in tutor_body["items"]
    )

    rex_history = client.get(f"/api/v1/pets/{rex['id']}/history", headers=headers)
    assert rex_history.status_code == 200, rex_history.text
    assert _history_ids(rex_history.json()) == [
        str(seeded["s1"].id),
        str(seeded["a1"].id),
    ]
    assert rex_history.json()["total"] == 2
    rex_items = {item["id"]: item for item in rex_history.json()["items"]}
    assert rex_items[str(seeded["a1"].id)]["description"] == "Banho — Rex"
    assert rex_items[str(seeded["a1"].id)]["amount"] == "60.00"
    assert rex_items[str(seeded["s1"].id)]["amount"] == "110.00"

    mimi_history = client.get(f"/api/v1/pets/{mimi['id']}/history", headers=headers)
    assert mimi_history.status_code == 200, mimi_history.text
    assert _history_ids(mimi_history.json()) == [
        str(seeded["s2"].id),
        str(seeded["a3"].id),
        str(seeded["a2"].id),
        str(seeded["s3"].id),
    ]
    assert mimi_history.json()["total"] == 4

    page_one = client.get(
        f"/api/v1/tutors/{tutor['id']}/history?limit=2&offset=0",
        headers=headers,
    ).json()
    page_two = client.get(
        f"/api/v1/tutors/{tutor['id']}/history?limit=2&offset=2",
        headers=headers,
    ).json()
    page_three = client.get(
        f"/api/v1/tutors/{tutor['id']}/history?limit=2&offset=4",
        headers=headers,
    ).json()
    past_end = client.get(
        f"/api/v1/tutors/{tutor['id']}/history?limit=2&offset=6",
        headers=headers,
    ).json()
    assert page_one["total"] == page_two["total"] == page_three["total"] == 6
    assert _history_ids(page_one) == [str(seeded["s2"].id), str(seeded["a3"].id)]
    assert _history_ids(page_two) == [str(seeded["a2"].id), str(seeded["s1"].id)]
    assert _history_ids(page_three) == [str(seeded["a1"].id), str(seeded["s3"].id)]
    assert past_end["items"] == []
    assert past_end["total"] == 6
    assert len({item["id"] for item in tutor_body["items"]}) == 6

    pet_page = client.get(
        f"/api/v1/pets/{mimi['id']}/history?limit=1&offset=1",
        headers=headers,
    ).json()
    assert pet_page["total"] == 4
    assert _history_ids(pet_page) == [str(seeded["a3"].id)]

    deactivate_tutor = client.post(f"/api/v1/tutors/{tutor['id']}/deactivate", headers=headers)
    assert deactivate_tutor.status_code == 200
    deactivate_rex = client.post(f"/api/v1/pets/{rex['id']}/deactivate", headers=headers)
    assert deactivate_rex.status_code == 200

    service = db_session.get(Service, seeded["service"].id)
    product = db_session.get(Product, seeded["product"].id)
    assert service is not None and product is not None
    service.is_active = False
    product.is_active = False
    db_session.commit()

    tutor_history_after = client.get(f"/api/v1/tutors/{tutor['id']}/history", headers=headers)
    assert tutor_history_after.status_code == 200, tutor_history_after.text
    assert tutor_history_after.json() == tutor_body
    rex_history_after = client.get(f"/api/v1/pets/{rex['id']}/history", headers=headers)
    assert rex_history_after.status_code == 200, rex_history_after.text
    assert rex_history_after.json() == rex_history.json()

    inactive_tutor_detail = client.get(f"/api/v1/tutors/{tutor['id']}", headers=headers)
    assert inactive_tutor_detail.status_code == 200
    assert inactive_tutor_detail.json()["is_active"] is False
    inactive_pet_detail = client.get(f"/api/v1/pets/{rex['id']}", headers=headers)
    assert inactive_pet_detail.status_code == 200
    assert inactive_pet_detail.json()["is_active"] is False

    tz_update = client.patch(
        "/api/v1/tenant",
        headers=admin_headers,
        json={"timezone": "America/Manaus"},
    )
    assert tz_update.status_code == 200, tz_update.text
    manaus_page = client.get(
        f"/api/v1/tutors/{tutor['id']}/history?limit=1&offset=0",
        headers=headers,
    ).json()
    assert manaus_page["items"][0]["occurred_at"] == "2026-12-23T12:30:00-04:00"
    manaus_rex = client.get(
        f"/api/v1/pets/{rex['id']}/history?limit=1&offset=0",
        headers=headers,
    ).json()
    assert manaus_rex["items"][0]["occurred_at"] == "2026-12-21T11:00:00-04:00"

    for path in (
        f"/api/v1/tutors/{tutor['id']}/history?limit=0",
        f"/api/v1/tutors/{tutor['id']}/history?limit=101",
        f"/api/v1/tutors/{tutor['id']}/history?offset=-1",
        f"/api/v1/pets/{rex['id']}/history?limit=0",
    ):
        invalid = client.get(path, headers=headers)
        _assert_error(invalid, 422, "VALIDATION_ERROR")
