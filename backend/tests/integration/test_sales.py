import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC
from decimal import Decimal
from threading import Barrier
from typing import Any

from sqlalchemy import func, select

from app.models import (
    Appointment,
    FinancialEntry,
    Product,
    Sale,
    SaleItem,
    StockMovement,
)


def _assert_error(response, status_code: int, code: str) -> dict[str, Any]:
    assert response.status_code == status_code, response.text
    body = response.json()
    assert body["code"] == code
    assert isinstance(body["message"], str) and body["message"]
    return body


def _product_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": "Ração Premium 10kg",
        "sku": f"SKU-{uuid.uuid4().hex[:8]}",
        "category": "Rações",
        "price": "189.90",
        "stock_quantity": 5,
        "minimum_stock": 1,
    }
    payload.update(overrides)
    return payload


def _create_product(client, headers, **overrides: object) -> dict[str, Any]:
    response = client.post("/api/v1/products", headers=headers, json=_product_payload(**overrides))
    assert response.status_code == 201, response.text
    return response.json()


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


def _create_service(client, headers, **overrides: object) -> dict[str, Any]:
    response = client.post("/api/v1/services", headers=headers, json=_service_payload(**overrides))
    assert response.status_code == 201, response.text
    return response.json()


def _tutor_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": "João Tutor",
        "phone": "+5511999999999",
        "email": f"tutor.{uuid.uuid4().hex[:8]}@example.com",
        "notes": "Contato por WhatsApp",
    }
    payload.update(overrides)
    return payload


def _create_tutor(client, headers, **overrides: object) -> dict[str, Any]:
    response = client.post("/api/v1/tutors", headers=headers, json=_tutor_payload(**overrides))
    assert response.status_code == 201, response.text
    return response.json()


def _pet_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": "Rex",
        "species": "cachorro",
        "breed": "SRD",
        "size": "medium",
        "birth_date": "2022-05-10",
        "weight_kg": "12.50",
        "health_notes": "Sem observações",
    }
    payload.update(overrides)
    return payload


def _create_pet(client, headers, tutor_id: str, **overrides: object) -> dict[str, Any]:
    response = client.post(
        f"/api/v1/tutors/{tutor_id}/pets",
        headers=headers,
        json=_pet_payload(**overrides),
    )
    assert response.status_code == 201, response.text
    return response.json()


def _create_appointment(
    client,
    headers,
    tutor_id: str,
    pet_id: str,
    service_id: str,
    professional_id: str | uuid.UUID,
    start_at: str,
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/appointments",
        headers=headers,
        json={
            "tutor_id": tutor_id,
            "pet_id": pet_id,
            "service_id": service_id,
            "professional_id": str(professional_id),
            "start_at": start_at,
            "notes": "Atendimento para venda",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _complete_appointment(client, headers, appointment_id: str) -> dict[str, Any]:
    for target in ("em_atendimento", "concluido"):
        response = client.patch(
            f"/api/v1/appointments/{appointment_id}/status",
            headers=headers,
            json={"status": target},
        )
        assert response.status_code == 200, response.text
    return response.json()


def _create_completed_appointment(
    client,
    scheduling_headers,
    tutor_id: str,
    pet_id: str,
    service_id: str,
    professional_id: str | uuid.UUID,
    start_at: str,
) -> dict[str, Any]:
    appointment = _create_appointment(
        client,
        scheduling_headers,
        tutor_id,
        pet_id,
        service_id,
        professional_id,
        start_at,
    )
    return _complete_appointment(client, scheduling_headers, appointment["id"])


def _product_item(product_id: str, quantity: int = 1, **extra: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "item_type": "product",
        "product_id": product_id,
        "quantity": quantity,
    }
    payload.update(extra)
    return payload


def _service_item(appointment_id: str, **extra: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "item_type": "service",
        "appointment_id": appointment_id,
    }
    payload.update(extra)
    return payload


def _sale_payload(
    items: list[dict[str, object]],
    *,
    payment_method: str = "pix",
    **overrides: object,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "payment_method": payment_method,
        "items": items,
    }
    payload.update(overrides)
    return payload


def _create_sale(client, headers, payload: dict[str, object]) -> dict[str, Any]:
    response = client.post("/api/v1/sales", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _db_counts(db_session) -> dict[str, int]:
    db_session.expire_all()
    return {
        "sales": int(db_session.scalar(select(func.count()).select_from(Sale)) or 0),
        "items": int(db_session.scalar(select(func.count()).select_from(SaleItem)) or 0),
        "movements": int(db_session.scalar(select(func.count()).select_from(StockMovement)) or 0),
        "entries": int(db_session.scalar(select(func.count()).select_from(FinancialEntry)) or 0),
    }


def _db_product(db_session, product_id: str) -> Product:
    db_session.expire_all()
    product = db_session.get(Product, uuid.UUID(product_id))
    assert product is not None
    return product


def _item_by_type(body: dict[str, Any], item_type: str) -> dict[str, Any]:
    matches = [item for item in body["items"] if item["item_type"] == item_type]
    assert len(matches) == 1
    return matches[0]


def test_sale_product_and_service_exact_total_snapshots_stock_and_revenue(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant_headers = auth_headers(seed.users["a_attendant"])
    professional = seed.users["a_professional"]

    product = _create_product(
        client,
        admin_headers,
        name="Ração Premium 10kg",
        price="189.90",
        stock_quantity=5,
        minimum_stock=1,
    )
    service = _create_service(
        client,
        admin_headers,
        name="Banho",
        price_small="45.00",
        price_medium="60.00",
        price_large="80.00",
    )
    tutor = _create_tutor(client, attendant_headers)
    pet = _create_pet(client, attendant_headers, tutor["id"], name="Rex", size="medium")
    appointment = _create_completed_appointment(
        client,
        attendant_headers,
        tutor["id"],
        pet["id"],
        service["id"],
        professional.id,
        "2030-01-15T10:00:00-03:00",
    )

    product_updated = client.patch(
        f"/api/v1/products/{product['id']}",
        headers=admin_headers,
        json={"price": "199.90"},
    )
    assert product_updated.status_code == 200, product_updated.text
    service_updated = client.patch(
        f"/api/v1/services/{service['id']}",
        headers=admin_headers,
        json={"name": "Banho Premium", "price_medium": "70.50"},
    )
    assert service_updated.status_code == 200, service_updated.text

    payload = _sale_payload(
        [_product_item(product["id"], 2), _service_item(appointment["id"])],
        payment_method="pix",
        tutor_id=tutor["id"],
        pet_id=pet["id"],
    )
    response = client.post("/api/v1/sales", headers=attendant_headers, json=payload)
    assert response.status_code == 201, response.text
    sale = response.json()
    assert set(sale.keys()) == {
        "id",
        "tutor_id",
        "pet_id",
        "payment_method",
        "total_amount",
        "status",
        "created_by_user_id",
        "created_at",
        "cancelled_at",
        "cancelled_by_user_id",
        "items",
    }
    assert sale["tutor_id"] == tutor["id"]
    assert sale["pet_id"] == pet["id"]
    assert sale["payment_method"] == "pix"
    assert sale["total_amount"] == "470.30"
    assert sale["status"] == "finalizada"
    assert sale["created_by_user_id"] == str(seed.users["a_attendant"].id)
    assert sale["created_at"].endswith("-03:00")
    assert sale["cancelled_at"] is None
    assert sale["cancelled_by_user_id"] is None
    assert len(sale["items"]) == 2

    product_item = _item_by_type(sale, "product")
    assert set(product_item.keys()) == {
        "id",
        "item_type",
        "product_id",
        "appointment_id",
        "description",
        "quantity",
        "unit_price",
        "subtotal",
    }
    assert product_item["product_id"] == product["id"]
    assert product_item["appointment_id"] is None
    assert product_item["description"] == "Ração Premium 10kg"
    assert product_item["quantity"] == 2
    assert product_item["unit_price"] == "199.90"
    assert product_item["subtotal"] == "399.80"

    service_item = _item_by_type(sale, "service")
    assert service_item["product_id"] is None
    assert service_item["appointment_id"] == appointment["id"]
    assert service_item["description"] == "Banho Premium"
    assert service_item["quantity"] == 1
    assert service_item["unit_price"] == "70.50"
    assert service_item["subtotal"] == "70.50"

    db_session.expire_all()
    db_sale = db_session.get(Sale, uuid.UUID(sale["id"]))
    assert db_sale is not None
    assert db_sale.tenant_id == seed.tenants["a"].id
    assert db_sale.tutor_id == uuid.UUID(tutor["id"])
    assert db_sale.pet_id == uuid.UUID(pet["id"])
    assert db_sale.payment_method == "pix"
    assert db_sale.total_amount == Decimal("470.30")
    assert db_sale.status == "finalizada"
    assert db_sale.created_by_user_id == seed.users["a_attendant"].id
    assert db_sale.created_at.astimezone(UTC).tzinfo == UTC
    assert db_sale.cancelled_at is None
    assert db_sale.cancelled_by_user_id is None

    db_items = db_session.scalars(select(SaleItem).where(SaleItem.sale_id == db_sale.id)).all()
    assert len(db_items) == 2
    assert {item.description for item in db_items} == {"Ração Premium 10kg", "Banho Premium"}
    assert {item.unit_price for item in db_items} == {
        Decimal("199.90"),
        Decimal("70.50"),
    }
    assert {item.subtotal for item in db_items} == {
        Decimal("399.80"),
        Decimal("70.50"),
    }

    db_product = _db_product(db_session, product["id"])
    assert db_product.stock_quantity == 3

    db_session.expire_all()
    movements = db_session.scalars(select(StockMovement)).all()
    assert len(movements) == 1
    movement = movements[0]
    assert movement.tenant_id == seed.tenants["a"].id
    assert movement.product_id == db_product.id
    assert movement.movement_type == "sale_out"
    assert movement.quantity_delta == -2
    assert movement.balance_after == 3
    assert movement.sale_id == db_sale.id
    assert movement.created_by_user_id == seed.users["a_attendant"].id
    assert movement.reason
    assert movement.created_at.astimezone(UTC).tzinfo == UTC

    entries = db_session.scalars(select(FinancialEntry)).all()
    assert len(entries) == 1
    revenue = entries[0]
    assert revenue.tenant_id == seed.tenants["a"].id
    assert revenue.entry_type == "revenue"
    assert revenue.amount == Decimal("470.30")
    assert revenue.source_sale_id == db_sale.id
    assert revenue.created_by_user_id == seed.users["a_attendant"].id
    assert revenue.occurred_at == db_sale.created_at
    assert revenue.category is None
    assert revenue.description

    db_appointment = db_session.get(Appointment, uuid.UUID(appointment["id"]))
    assert db_appointment is not None
    assert db_appointment.status == "concluido"

    for headers in (admin_headers, attendant_headers):
        detail = client.get(f"/api/v1/sales/{sale['id']}", headers=headers)
        assert detail.status_code == 200, detail.text
        assert detail.json() == sale

    product_after = client.get(f"/api/v1/products/{product['id']}", headers=admin_headers)
    assert product_after.status_code == 200, product_after.text
    assert product_after.json()["stock_quantity"] == 3
    assert product_after.json()["low_stock"] is False


def test_sale_payment_methods_and_service_price_by_pet_size(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant_headers = auth_headers(seed.users["a_attendant"])
    professional = seed.users["a_professional"]

    service = _create_service(
        client,
        admin_headers,
        name="Tosa",
        estimated_duration_minutes=30,
        price_small="11.10",
        price_medium="22.20",
        price_large="33.30",
    )
    tutor = _create_tutor(client, attendant_headers)
    pets = {
        "small": _create_pet(client, attendant_headers, tutor["id"], name="Pequeno", size="small"),
        "medium": _create_pet(client, attendant_headers, tutor["id"], name="Médio", size="medium"),
        "large": _create_pet(client, attendant_headers, tutor["id"], name="Grande", size="large"),
    }
    times = {"small": 9, "medium": 10, "large": 11}
    expected_prices = {"small": "11.10", "medium": "22.20", "large": "33.30"}
    cases = [
        ("small", "cash"),
        ("medium", "debit_card"),
        ("large", "credit_card"),
    ]

    for size, method in cases:
        appointment = _create_completed_appointment(
            client,
            attendant_headers,
            tutor["id"],
            pets[size]["id"],
            service["id"],
            professional.id,
            f"2030-02-10T{times[size]:02d}:00:00-03:00",
        )
        payload = _sale_payload(
            [_service_item(appointment["id"])],
            payment_method=method,
            tutor_id=tutor["id"],
            pet_id=pets[size]["id"],
        )
        sale = _create_sale(client, attendant_headers, payload)
        assert sale["payment_method"] == method
        assert sale["total_amount"] == expected_prices[size]
        assert sale["pet_id"] == pets[size]["id"]
        item = sale["items"][0]
        assert item["item_type"] == "service"
        assert item["quantity"] == 1
        assert item["unit_price"] == expected_prices[size]
        assert item["subtotal"] == expected_prices[size]
        assert item["description"] == "Tosa"

    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(Sale)) == 3
    assert db_session.scalar(select(func.count()).select_from(SaleItem)) == 3
    assert db_session.scalar(select(func.count()).select_from(FinancialEntry)) == 3


def test_zero_total_sale_records_revenue_zero_and_product_only_header_optional(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant_headers = auth_headers(seed.users["a_attendant"])

    free_product = _create_product(
        client,
        admin_headers,
        name="Amostra Grátis",
        price="0.00",
        stock_quantity=2,
        minimum_stock=0,
    )
    paid_product = _create_product(
        client,
        admin_headers,
        name="Brinquedo",
        price="12.34",
        stock_quantity=3,
        minimum_stock=0,
    )

    zero_payload = _sale_payload(
        [_product_item(free_product["id"], 1)],
        payment_method="cash",
    )
    zero_sale = _create_sale(client, attendant_headers, zero_payload)
    assert zero_sale["tutor_id"] is None
    assert zero_sale["pet_id"] is None
    assert zero_sale["payment_method"] == "cash"
    assert zero_sale["total_amount"] == "0.00"
    assert zero_sale["status"] == "finalizada"
    item = zero_sale["items"][0]
    assert item["description"] == "Amostra Grátis"
    assert item["quantity"] == 1
    assert item["unit_price"] == "0.00"
    assert item["subtotal"] == "0.00"
    assert _db_product(db_session, free_product["id"]).stock_quantity == 1

    db_session.expire_all()
    zero_sale_db = db_session.get(Sale, uuid.UUID(zero_sale["id"]))
    assert zero_sale_db is not None
    assert zero_sale_db.total_amount == Decimal("0.00")
    revenue = db_session.scalars(
        select(FinancialEntry).where(FinancialEntry.source_sale_id == zero_sale_db.id)
    ).one()
    assert revenue.entry_type == "revenue"
    assert revenue.amount == Decimal("0.00")
    movement = db_session.scalars(
        select(StockMovement).where(StockMovement.sale_id == zero_sale_db.id)
    ).one()
    assert movement.movement_type == "sale_out"
    assert movement.quantity_delta == -1
    assert movement.balance_after == 1

    tutor = _create_tutor(client, attendant_headers)
    pet = _create_pet(client, attendant_headers, tutor["id"], name="Bolinha")
    headed_payload = _sale_payload(
        [_product_item(paid_product["id"], 1)],
        payment_method="cash",
        tutor_id=tutor["id"],
        pet_id=pet["id"],
    )
    headed_sale = _create_sale(client, attendant_headers, headed_payload)
    assert headed_sale["tutor_id"] == tutor["id"]
    assert headed_sale["pet_id"] == pet["id"]
    assert headed_sale["total_amount"] == "12.34"
    assert headed_sale["items"][0]["unit_price"] == "12.34"
    assert _db_product(db_session, paid_product["id"]).stock_quantity == 2

    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(Sale)) == 2
    assert db_session.scalar(select(func.count()).select_from(SaleItem)) == 2


def test_sale_header_rules_inheritance_and_multi_service_history(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant_headers = auth_headers(seed.users["a_attendant"])
    professional = seed.users["a_professional"]

    product = _create_product(
        client, admin_headers, name="Petisco", price="5.00", stock_quantity=10
    )
    service = _create_service(
        client,
        admin_headers,
        name="Consulta",
        estimated_duration_minutes=30,
        price_small="20.00",
        price_medium="30.00",
        price_large="40.00",
    )
    tutor_one = _create_tutor(client, attendant_headers, name="Tutor Um")
    pet_one = _create_pet(client, attendant_headers, tutor_one["id"], name="Pet Um")
    tutor_two = _create_tutor(client, attendant_headers, name="Tutor Dois")
    pet_two = _create_pet(client, attendant_headers, tutor_two["id"], name="Pet Dois")

    appointment_one = _create_completed_appointment(
        client,
        attendant_headers,
        tutor_one["id"],
        pet_one["id"],
        service["id"],
        professional.id,
        "2030-03-01T09:00:00-03:00",
    )
    appointment_two = _create_completed_appointment(
        client,
        attendant_headers,
        tutor_two["id"],
        pet_two["id"],
        service["id"],
        professional.id,
        "2030-03-01T10:00:00-03:00",
    )
    appointment_three = _create_completed_appointment(
        client,
        attendant_headers,
        tutor_one["id"],
        pet_one["id"],
        service["id"],
        professional.id,
        "2030-03-01T11:00:00-03:00",
    )
    appointment_four = _create_completed_appointment(
        client,
        attendant_headers,
        tutor_one["id"],
        pet_one["id"],
        service["id"],
        professional.id,
        "2030-03-01T13:00:00-03:00",
    )

    invalid_payloads: list[tuple[dict[str, object], str]] = [
        (
            _sale_payload(
                [_product_item(product["id"], 1)],
                pet_id=pet_one["id"],
            ),
            "pet",
        ),
        (
            _sale_payload(
                [_product_item(product["id"], 1)],
                tutor_id=tutor_one["id"],
                pet_id=pet_two["id"],
            ),
            "tutor",
        ),
        (
            _sale_payload(
                [_service_item(appointment_two["id"])],
                tutor_id=tutor_one["id"],
                pet_id=pet_one["id"],
            ),
            "agendamento",
        ),
        (
            _sale_payload(
                [_service_item(appointment_one["id"])],
                tutor_id=tutor_two["id"],
                pet_id=pet_two["id"],
            ),
            "agendamento",
        ),
        (
            _sale_payload(
                [_service_item(appointment_one["id"])],
                tutor_id=tutor_two["id"],
            ),
            "agendamento",
        ),
    ]
    for payload, expected_fragment in invalid_payloads:
        response = client.post("/api/v1/sales", headers=attendant_headers, json=payload)
        body = _assert_error(response, 422, "VALIDATION_ERROR")
        assert expected_fragment in body["message"].lower()
    assert _db_counts(db_session) == {
        "sales": 0,
        "items": 0,
        "movements": 0,
        "entries": 0,
    }

    inherited_sale = _create_sale(
        client,
        attendant_headers,
        _sale_payload(
            [_service_item(appointment_one["id"]), _product_item(product["id"], 1)],
            payment_method="pix",
        ),
    )
    assert inherited_sale["tutor_id"] == tutor_one["id"]
    assert inherited_sale["pet_id"] == pet_one["id"]
    assert inherited_sale["total_amount"] == "35.00"

    multi_pair_sale = _create_sale(
        client,
        attendant_headers,
        _sale_payload(
            [_service_item(appointment_two["id"]), _service_item(appointment_three["id"])],
            payment_method="cash",
        ),
    )
    assert multi_pair_sale["tutor_id"] is None
    assert multi_pair_sale["pet_id"] is None
    assert multi_pair_sale["total_amount"] == "60.00"
    assert len(multi_pair_sale["items"]) == 2

    tutor_only_sale = _create_sale(
        client,
        attendant_headers,
        _sale_payload(
            [_service_item(appointment_four["id"])],
            payment_method="debit_card",
            tutor_id=tutor_one["id"],
        ),
    )
    assert tutor_only_sale["tutor_id"] == tutor_one["id"]
    assert tutor_only_sale["pet_id"] is None
    assert tutor_only_sale["total_amount"] == "30.00"

    for tutor, pet in ((tutor_one, pet_one), (tutor_two, pet_two)):
        tutor_history = client.get(
            f"/api/v1/tutors/{tutor['id']}/history", headers=attendant_headers
        )
        assert tutor_history.status_code == 200, tutor_history.text
        tutor_sales = [item for item in tutor_history.json()["items"] if item["type"] == "sale"]
        tutor_sale_ids = {item["id"] for item in tutor_sales}
        assert multi_pair_sale["id"] in tutor_sale_ids
        pet_history = client.get(f"/api/v1/pets/{pet['id']}/history", headers=attendant_headers)
        assert pet_history.status_code == 200, pet_history.text
        pet_sales = [item for item in pet_history.json()["items"] if item["type"] == "sale"]
        assert multi_pair_sale["id"] in {item["id"] for item in pet_sales}
        history_sale = next(item for item in tutor_sales if item["id"] == multi_pair_sale["id"])
        assert history_sale["status"] == "finalizada"
        assert history_sale["amount"] == "60.00"

    tutor_one_sales = [
        item
        for item in client.get(
            f"/api/v1/tutors/{tutor_one['id']}/history", headers=attendant_headers
        ).json()["items"]
        if item["type"] == "sale"
    ]
    assert {item["id"] for item in tutor_one_sales} >= {
        inherited_sale["id"],
        multi_pair_sale["id"],
        tutor_only_sale["id"],
    }

    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(Sale)) == 3
    assert db_session.scalar(select(func.count()).select_from(SaleItem)) == 5


def test_sale_validation_non_concluded_already_sold_and_cancelled_release(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant_headers = auth_headers(seed.users["a_attendant"])
    professional = seed.users["a_professional"]

    product = _create_product(
        client, admin_headers, name="Shampoo", price="20.00", stock_quantity=10
    )
    service = _create_service(
        client,
        admin_headers,
        name="Banho",
        estimated_duration_minutes=30,
        price_small="15.00",
        price_medium="25.00",
        price_large="35.00",
    )
    tutor = _create_tutor(client, attendant_headers)
    pet = _create_pet(client, attendant_headers, tutor["id"], size="medium")

    completed = _create_completed_appointment(
        client,
        attendant_headers,
        tutor["id"],
        pet["id"],
        service["id"],
        professional.id,
        "2030-04-01T09:00:00-03:00",
    )
    scheduled = _create_appointment(
        client,
        attendant_headers,
        tutor["id"],
        pet["id"],
        service["id"],
        professional.id,
        "2030-04-01T10:00:00-03:00",
    )
    in_progress = _create_appointment(
        client,
        attendant_headers,
        tutor["id"],
        pet["id"],
        service["id"],
        professional.id,
        "2030-04-01T11:00:00-03:00",
    )
    assert (
        client.patch(
            f"/api/v1/appointments/{in_progress['id']}/status",
            headers=attendant_headers,
            json={"status": "em_atendimento"},
        ).status_code
        == 200
    )
    cancelled_appointment = _create_appointment(
        client,
        attendant_headers,
        tutor["id"],
        pet["id"],
        service["id"],
        professional.id,
        "2030-04-01T12:00:00-03:00",
    )
    assert (
        client.patch(
            f"/api/v1/appointments/{cancelled_appointment['id']}/status",
            headers=attendant_headers,
            json={"status": "cancelado"},
        ).status_code
        == 200
    )

    invalid_payloads: list[dict[str, object]] = [
        _sale_payload([]),
        {"items": [_product_item(product["id"], 1)]},
        _sale_payload([_product_item(product["id"], 1)], payment_method="boleto"),
        _sale_payload([_product_item(product["id"], 0)]),
        _sale_payload([_product_item(product["id"], -1)]),
        _sale_payload([_product_item(product["id"], 1.5)]),
        _sale_payload([_product_item(product["id"], True)]),
        _sale_payload([_product_item(product["id"], "1")]),
        _sale_payload([_service_item(completed["id"], quantity=2)]),
        _sale_payload([_service_item(completed["id"], quantity=0)]),
        _sale_payload([_service_item(completed["id"], quantity=True)]),
        _sale_payload(
            [
                _product_item(product["id"], 1),
                _product_item(product["id"], 2),
            ]
        ),
        _sale_payload(
            [
                _service_item(completed["id"]),
                _service_item(completed["id"]),
            ]
        ),
        _sale_payload([_product_item(product["id"], 1, unit_price="1.00")]),
        _sale_payload([_product_item(product["id"], 1, subtotal="1.00")]),
        _sale_payload([_product_item(product["id"], 1, price="1.00")]),
        _sale_payload([_product_item(product["id"], 1, tenant_id=str(uuid.uuid4()))]),
        _sale_payload([_product_item(product["id"], 1)], total_amount="20.00"),
        _sale_payload([_product_item(product["id"], 1)], tenant_id=str(uuid.uuid4())),
        _sale_payload([{"item_type": "product", "product_id": product["id"]}]),
        _sale_payload(
            [
                {
                    "item_type": "service",
                    "appointment_id": completed["id"],
                    "product_id": product["id"],
                }
            ]
        ),
        _sale_payload([{"item_type": "other", "product_id": product["id"], "quantity": 1}]),
        _sale_payload([_product_item(product["id"], 1)], status="cancelada"),
    ]
    for payload in invalid_payloads:
        response = client.post("/api/v1/sales", headers=attendant_headers, json=payload)
        body = _assert_error(response, 422, "VALIDATION_ERROR")
        assert body["errors"]

    assert _db_counts(db_session) == {
        "sales": 0,
        "items": 0,
        "movements": 0,
        "entries": 0,
    }

    for appointment in (scheduled, in_progress, cancelled_appointment):
        response = client.post(
            "/api/v1/sales",
            headers=attendant_headers,
            json=_sale_payload([_service_item(appointment["id"])]),
        )
        body = _assert_error(response, 422, "VALIDATION_ERROR")
        assert "conclu" in body["message"].lower()

    first_sale = _create_sale(
        client,
        attendant_headers,
        _sale_payload(
            [_product_item(product["id"], 1), _service_item(completed["id"])],
            tutor_id=tutor["id"],
            pet_id=pet["id"],
        ),
    )
    assert first_sale["total_amount"] == "45.00"
    assert _db_product(db_session, product["id"]).stock_quantity == 9

    duplicate_sale = client.post(
        "/api/v1/sales",
        headers=attendant_headers,
        json=_sale_payload([_service_item(completed["id"])]),
    )
    duplicate_body = _assert_error(duplicate_sale, 422, "SERVICE_ALREADY_SOLD")
    assert "vendido" in duplicate_body["message"].lower()
    assert _db_counts(db_session) == {
        "sales": 1,
        "items": 2,
        "movements": 1,
        "entries": 1,
    }
    assert _db_product(db_session, product["id"]).stock_quantity == 9

    cancelled = client.post(f"/api/v1/sales/{first_sale['id']}/cancel", headers=admin_headers)
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelada"
    assert _db_product(db_session, product["id"]).stock_quantity == 10

    resold = _create_sale(
        client,
        attendant_headers,
        _sale_payload(
            [_service_item(completed["id"])],
            payment_method="cash",
            tutor_id=tutor["id"],
            pet_id=pet["id"],
        ),
    )
    assert resold["status"] == "finalizada"
    assert resold["total_amount"] == "25.00"
    assert resold["id"] != first_sale["id"]
    assert _db_counts(db_session) == {
        "sales": 2,
        "items": 3,
        "movements": 2,
        "entries": 3,
    }


def test_sale_inactive_references_insufficient_stock_and_total_rollback(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant_headers = auth_headers(seed.users["a_attendant"])
    professional = seed.users["a_professional"]

    product = _create_product(
        client, admin_headers, name="Produto Principal", price="10.00", stock_quantity=5
    )
    second_product = _create_product(
        client, admin_headers, name="Produto Secundário", price="20.00", stock_quantity=1
    )
    service = _create_service(
        client,
        admin_headers,
        name="Serviço",
        estimated_duration_minutes=30,
        price_small="11.00",
        price_medium="12.00",
        price_large="13.00",
    )
    tutor = _create_tutor(client, attendant_headers)
    pet = _create_pet(client, attendant_headers, tutor["id"])
    appointment = _create_completed_appointment(
        client,
        attendant_headers,
        tutor["id"],
        pet["id"],
        service["id"],
        professional.id,
        "2030-05-01T09:00:00-03:00",
    )

    def assert_no_side_effects() -> None:
        assert _db_counts(db_session) == {
            "sales": 0,
            "items": 0,
            "movements": 0,
            "entries": 0,
        }
        assert _db_product(db_session, product["id"]).stock_quantity == 5
        assert _db_product(db_session, second_product["id"]).stock_quantity == 1

    insufficient = client.post(
        "/api/v1/sales",
        headers=attendant_headers,
        json=_sale_payload(
            [
                _product_item(product["id"], 2),
                _product_item(second_product["id"], 2),
            ]
        ),
    )
    insufficient_body = _assert_error(insufficient, 422, "INSUFFICIENT_STOCK")
    assert "estoque" in insufficient_body["message"].lower()
    assert_no_side_effects()

    assert (
        client.post(
            f"/api/v1/products/{product['id']}/deactivate", headers=admin_headers
        ).status_code
        == 200
    )
    inactive_product = client.post(
        "/api/v1/sales",
        headers=attendant_headers,
        json=_sale_payload([_product_item(product["id"], 1)]),
    )
    inactive_product_body = _assert_error(inactive_product, 422, "INACTIVE_REFERENCE")
    assert "produto" in inactive_product_body["message"].lower()
    assert_no_side_effects()
    assert (
        client.post(
            f"/api/v1/products/{product['id']}/reactivate", headers=admin_headers
        ).status_code
        == 200
    )

    for activation_path, reactivation_path, headers, token in [
        (
            f"/api/v1/services/{service['id']}/deactivate",
            f"/api/v1/services/{service['id']}/reactivate",
            admin_headers,
            "servi",
        ),
        (
            f"/api/v1/tutors/{tutor['id']}/deactivate",
            f"/api/v1/tutors/{tutor['id']}/reactivate",
            attendant_headers,
            "tutor",
        ),
        (
            f"/api/v1/pets/{pet['id']}/deactivate",
            f"/api/v1/pets/{pet['id']}/reactivate",
            attendant_headers,
            "pet",
        ),
        (
            f"/api/v1/users/{professional.id}/deactivate",
            f"/api/v1/users/{professional.id}/reactivate",
            admin_headers,
            "profissional",
        ),
    ]:
        assert client.post(activation_path, headers=headers).status_code == 200
        response = client.post(
            "/api/v1/sales",
            headers=attendant_headers,
            json=_sale_payload([_product_item(product["id"], 1), _service_item(appointment["id"])]),
        )
        body = _assert_error(response, 422, "INACTIVE_REFERENCE")
        assert token in body["message"].lower()
        assert_no_side_effects()
        assert client.post(reactivation_path, headers=headers).status_code == 200

    assert (
        client.post(
            f"/api/v1/tutors/{tutor['id']}/deactivate", headers=attendant_headers
        ).status_code
        == 200
    )
    inactive_header = client.post(
        "/api/v1/sales",
        headers=attendant_headers,
        json=_sale_payload(
            [_product_item(product["id"], 1)], tutor_id=tutor["id"], pet_id=pet["id"]
        ),
    )
    _assert_error(inactive_header, 422, "INACTIVE_REFERENCE")
    assert_no_side_effects()
    assert (
        client.post(
            f"/api/v1/tutors/{tutor['id']}/reactivate", headers=attendant_headers
        ).status_code
        == 200
    )

    assert (
        client.post(f"/api/v1/pets/{pet['id']}/deactivate", headers=attendant_headers).status_code
        == 200
    )
    inactive_pet_header = client.post(
        "/api/v1/sales",
        headers=attendant_headers,
        json=_sale_payload(
            [_product_item(product["id"], 1)], tutor_id=tutor["id"], pet_id=pet["id"]
        ),
    )
    _assert_error(inactive_pet_header, 422, "INACTIVE_REFERENCE")
    assert_no_side_effects()
    assert (
        client.post(f"/api/v1/pets/{pet['id']}/reactivate", headers=attendant_headers).status_code
        == 200
    )

    still_clean = client.post(
        "/api/v1/sales",
        headers=attendant_headers,
        json=_sale_payload(
            [_product_item(product["id"], 1), _service_item(appointment["id"])],
            tutor_id=tutor["id"],
            pet_id=pet["id"],
        ),
    )
    assert still_clean.status_code == 201, still_clean.text
    assert _db_product(db_session, product["id"]).stock_quantity == 4


def test_sale_missing_and_foreign_references_return_404(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant_headers = auth_headers(seed.users["a_attendant"])
    b_admin_headers = auth_headers(seed.users["b_admin"])

    product = _create_product(
        client, admin_headers, name="Produto A", price="10.00", stock_quantity=5
    )
    tutor = _create_tutor(client, attendant_headers, name="Tutor A")
    _create_pet(client, attendant_headers, tutor["id"], name="Pet A")

    b_product = _create_product(
        client, b_admin_headers, name="Produto B", price="15.00", stock_quantity=5
    )
    b_service = _create_service(client, b_admin_headers, name="Serviço B")
    b_tutor = _create_tutor(client, b_admin_headers, name="Tutor B")
    b_pet = _create_pet(client, b_admin_headers, b_tutor["id"], name="Pet B")
    b_appointment = _create_completed_appointment(
        client,
        b_admin_headers,
        b_tutor["id"],
        b_pet["id"],
        b_service["id"],
        seed.users["b_professional"].id,
        "2030-06-01T09:00:00-03:00",
    )

    for headers in (admin_headers, attendant_headers):
        for path in (
            f"/api/v1/products/{b_product['id']}",
            f"/api/v1/products/{b_product['id']}/stock-movements",
            f"/api/v1/sales/{uuid.uuid4()}",
        ):
            response = client.get(path, headers=headers)
            if "/products/" in path and not path.endswith("stock-movements"):
                _assert_error(response, 404, "NOT_FOUND")

    missing_payloads: list[dict[str, object]] = [
        _sale_payload([_product_item(str(uuid.uuid4()), 1)]),
        _sale_payload([_service_item(str(uuid.uuid4()))]),
        _sale_payload([_product_item(product["id"], 1)], tutor_id=str(uuid.uuid4())),
        _sale_payload(
            [_product_item(product["id"], 1)],
            tutor_id=tutor["id"],
            pet_id=str(uuid.uuid4()),
        ),
        _sale_payload([_product_item(b_product["id"], 1)]),
        _sale_payload([_service_item(b_appointment["id"])]),
        _sale_payload([_product_item(product["id"], 1)], tutor_id=b_tutor["id"]),
        _sale_payload(
            [_product_item(product["id"], 1)],
            tutor_id=tutor["id"],
            pet_id=b_pet["id"],
        ),
    ]
    for payload in missing_payloads:
        response = client.post("/api/v1/sales", headers=attendant_headers, json=payload)
        body = _assert_error(response, 404, "NOT_FOUND")
        assert body["message"] == "Recurso não encontrado."
    assert _db_counts(db_session) == {
        "sales": 0,
        "items": 0,
        "movements": 0,
        "entries": 0,
    }

    b_sale = _create_sale(
        client,
        b_admin_headers,
        _sale_payload([_product_item(b_product["id"], 1)]),
    )
    a_on_b_sale = client.get(f"/api/v1/sales/{b_sale['id']}", headers=admin_headers)
    a_cancel_b = client.post(f"/api/v1/sales/{b_sale['id']}/cancel", headers=admin_headers)
    for response in (a_on_b_sale, a_cancel_b):
        body = _assert_error(response, 404, "NOT_FOUND")
        assert body["message"] == "Recurso não encontrado."
    b_sale_detail = client.get(f"/api/v1/sales/{b_sale['id']}", headers=b_admin_headers)
    assert b_sale_detail.status_code == 200, b_sale_detail.text
    assert b_sale_detail.json()["status"] == "finalizada"
    assert _db_product(db_session, b_product["id"]).stock_quantity == 4

    missing_sale_get = client.get(f"/api/v1/sales/{uuid.uuid4()}", headers=admin_headers)
    _assert_error(missing_sale_get, 404, "NOT_FOUND")


def test_concurrent_sales_for_same_appointment_only_one_succeeds(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant_headers = auth_headers(seed.users["a_attendant"])
    professional = seed.users["a_professional"]

    product = _create_product(
        client, admin_headers, name="Produto Concorrente", price="25.00", stock_quantity=10
    )
    service = _create_service(client, admin_headers, name="Banho Concorrente", price_medium="30.00")
    tutor = _create_tutor(client, attendant_headers)
    pet = _create_pet(client, attendant_headers, tutor["id"])
    appointment = _create_completed_appointment(
        client,
        attendant_headers,
        tutor["id"],
        pet["id"],
        service["id"],
        professional.id,
        "2030-07-01T09:00:00-03:00",
    )
    payload = _sale_payload([_product_item(product["id"], 1), _service_item(appointment["id"])])

    workers = 3
    barrier = Barrier(workers)

    def sell(_: int) -> tuple[int, dict[str, Any]]:
        barrier.wait(timeout=15)
        response = client.post("/api/v1/sales", headers=attendant_headers, json=payload)
        return response.status_code, response.json()

    with ThreadPoolExecutor(max_workers=workers) as executor:
        results = list(executor.map(sell, range(workers)))

    statuses = [status for status, _ in results]
    assert statuses.count(201) == 1, results
    assert statuses.count(422) == workers - 1, results
    for status, body in results:
        if status == 201:
            assert body["status"] == "finalizada"
            assert body["total_amount"] == "55.00"
        else:
            assert body["code"] == "SERVICE_ALREADY_SOLD"
            assert "vendido" in body["message"].lower()

    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(Sale)) == 1
    assert db_session.scalar(select(func.count()).select_from(SaleItem)) == 2
    movements = db_session.scalars(select(StockMovement)).all()
    assert len(movements) == 1
    assert movements[0].quantity_delta == -1
    assert movements[0].balance_after == 9
    entries = db_session.scalars(select(FinancialEntry)).all()
    assert len(entries) == 1
    assert entries[0].amount == Decimal("55.00")
    assert _db_product(db_session, product["id"]).stock_quantity == 9


def test_concurrent_sales_for_limited_stock_never_oversells(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant_headers = auth_headers(seed.users["a_attendant"])

    product = _create_product(
        client, admin_headers, name="Estoque Limitado", price="40.00", stock_quantity=1
    )
    payload = _sale_payload([_product_item(product["id"], 1)], payment_method="cash")

    workers = 3
    barrier = Barrier(workers)

    def sell(_: int) -> tuple[int, dict[str, Any]]:
        barrier.wait(timeout=15)
        response = client.post("/api/v1/sales", headers=attendant_headers, json=payload)
        return response.status_code, response.json()

    with ThreadPoolExecutor(max_workers=workers) as executor:
        results = list(executor.map(sell, range(workers)))

    statuses = [status for status, _ in results]
    assert statuses.count(201) == 1, results
    assert statuses.count(422) == workers - 1, results
    for status, body in results:
        if status == 201:
            assert body["total_amount"] == "40.00"
        else:
            assert body["code"] == "INSUFFICIENT_STOCK"
            assert "estoque" in body["message"].lower()

    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(Sale)) == 1
    assert db_session.scalar(select(func.count()).select_from(SaleItem)) == 1
    movements = db_session.scalars(select(StockMovement)).all()
    assert len(movements) == 1
    assert movements[0].movement_type == "sale_out"
    assert movements[0].quantity_delta == -1
    assert movements[0].balance_after == 0
    entries = db_session.scalars(select(FinancialEntry)).all()
    assert len(entries) == 1
    assert entries[0].amount == Decimal("40.00")
    assert _db_product(db_session, product["id"]).stock_quantity == 0
