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
        "health_notes": "Sem observações",
    }
    payload.update(overrides)
    response = client.post(f"/api/v1/tutors/{tutor_id}/pets", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _create_completed_appointment(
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
        },
    )
    assert response.status_code == 201, response.text
    appointment = response.json()
    for target in ("em_atendimento", "concluido"):
        transition = client.patch(
            f"/api/v1/appointments/{appointment['id']}/status",
            headers=headers,
            json={"status": target},
        )
        assert transition.status_code == 200, transition.text
        appointment = transition.json()
    return appointment


def _create_sale(client, headers, payload: dict[str, object]) -> dict[str, Any]:
    response = client.post("/api/v1/sales", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _product_item(product_id: str, quantity: int = 1) -> dict[str, object]:
    return {"item_type": "product", "product_id": product_id, "quantity": quantity}


def _service_item(appointment_id: str) -> dict[str, object]:
    return {"item_type": "service", "appointment_id": appointment_id}


def _db_product(db_session, product_id: str) -> Product:
    db_session.expire_all()
    product = db_session.get(Product, uuid.UUID(product_id))
    assert product is not None
    return product


def test_admin_cancels_sale_full_stock_return_reversal_and_detail_preservation(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant_headers = auth_headers(seed.users["a_attendant"])
    professional = seed.users["a_professional"]

    first_product = _create_product(
        client,
        admin_headers,
        name="Ração Premium",
        sku="RAC-CANCEL-1",
        price="10.50",
        stock_quantity=5,
        minimum_stock=1,
    )
    second_product = _create_product(
        client,
        admin_headers,
        name="Coleira",
        sku="COL-CANCEL-1",
        price="20.00",
        stock_quantity=2,
        minimum_stock=0,
    )
    service = _create_service(
        client,
        admin_headers,
        name="Banho",
        price_small="20.00",
        price_medium="30.00",
        price_large="40.00",
    )
    tutor = _create_tutor(client, attendant_headers)
    pet = _create_pet(client, attendant_headers, tutor["id"], size="medium")
    appointment = _create_completed_appointment(
        client,
        attendant_headers,
        tutor["id"],
        pet["id"],
        service["id"],
        professional.id,
        "2030-08-01T09:00:00-03:00",
    )

    sale = _create_sale(
        client,
        attendant_headers,
        {
            "tutor_id": tutor["id"],
            "pet_id": pet["id"],
            "payment_method": "pix",
            "items": [
                _product_item(first_product["id"], 2),
                _product_item(second_product["id"], 1),
                _service_item(appointment["id"]),
            ],
        },
    )
    assert sale["total_amount"] == "71.00"
    assert sale["status"] == "finalizada"
    assert _db_product(db_session, first_product["id"]).stock_quantity == 3
    assert _db_product(db_session, second_product["id"]).stock_quantity == 1

    sale_id = uuid.UUID(sale["id"])
    db_session.expire_all()
    original_sale = db_session.get(Sale, sale_id)
    assert original_sale is not None
    original_created_at = original_sale.created_at
    original_items = db_session.scalars(
        select(SaleItem).where(SaleItem.sale_id == sale_id).order_by(SaleItem.id.asc())
    ).all()
    original_item_snapshot = [
        (
            item.id,
            item.item_type,
            item.product_id,
            item.appointment_id,
            item.description,
            item.quantity,
            item.unit_price,
            item.subtotal,
        )
        for item in original_items
    ]
    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(Sale)) == 1
    assert db_session.scalar(select(func.count()).select_from(SaleItem)) == 3
    assert db_session.scalar(select(func.count()).select_from(StockMovement)) == 2
    assert db_session.scalar(select(func.count()).select_from(FinancialEntry)) == 1

    cancel_url = f"/api/v1/sales/{sale['id']}/cancel"

    malformed = client.post(
        cancel_url,
        headers={**admin_headers, "Content-Type": "application/json"},
        content=b'{"partial":',
    )
    _assert_error(malformed, 400, "BAD_REQUEST")
    for body in ({}, {"partial": True}, {"refund_only_products": True}):
        response = client.post(cancel_url, headers=admin_headers, json=body)
        _assert_error(response, 422, "VALIDATION_ERROR")
    partial_query = client.post(f"{cancel_url}?partial=true", headers=admin_headers)
    _assert_error(partial_query, 422, "VALIDATION_ERROR")

    db_session.expire_all()
    unchanged_sale = db_session.get(Sale, sale_id)
    assert unchanged_sale is not None and unchanged_sale.status == "finalizada"
    assert db_session.scalar(select(func.count()).select_from(StockMovement)) == 2
    assert db_session.scalar(select(func.count()).select_from(FinancialEntry)) == 1
    assert _db_product(db_session, first_product["id"]).stock_quantity == 3
    assert _db_product(db_session, second_product["id"]).stock_quantity == 1

    cancelled_response = client.post(cancel_url, headers=admin_headers)
    assert cancelled_response.status_code == 200, cancelled_response.text
    cancelled = cancelled_response.json()
    assert set(cancelled.keys()) == set(sale.keys())
    assert cancelled["id"] == sale["id"]
    assert cancelled["tutor_id"] == sale["tutor_id"]
    assert cancelled["pet_id"] == sale["pet_id"]
    assert cancelled["payment_method"] == "pix"
    assert cancelled["total_amount"] == "71.00"
    assert cancelled["status"] == "cancelada"
    assert cancelled["created_by_user_id"] == sale["created_by_user_id"]
    assert cancelled["created_at"] == sale["created_at"]
    assert cancelled["cancelled_at"] is not None
    assert cancelled["cancelled_at"].endswith("-03:00")
    assert cancelled["cancelled_by_user_id"] == str(seed.users["a_admin"].id)
    assert cancelled["items"] == sale["items"]

    db_session.expire_all()
    db_sale = db_session.get(Sale, sale_id)
    assert db_sale is not None
    assert db_sale.status == "cancelada"
    assert db_sale.cancelled_at is not None
    assert db_sale.cancelled_at.astimezone(UTC).tzinfo == UTC
    assert db_sale.cancelled_by_user_id == seed.users["a_admin"].id
    assert db_sale.created_at == original_created_at
    assert db_sale.tutor_id == uuid.UUID(tutor["id"])
    assert db_sale.pet_id == uuid.UUID(pet["id"])
    assert db_sale.total_amount == Decimal("71.00")
    assert db_sale.created_by_user_id == seed.users["a_attendant"].id

    persisted_items = db_session.scalars(
        select(SaleItem).where(SaleItem.sale_id == sale_id).order_by(SaleItem.id.asc())
    ).all()
    assert [
        (
            item.id,
            item.item_type,
            item.product_id,
            item.appointment_id,
            item.description,
            item.quantity,
            item.unit_price,
            item.subtotal,
        )
        for item in persisted_items
    ] == original_item_snapshot
    db_session.expire_all()
    persisted_appointment = db_session.get(Appointment, uuid.UUID(appointment["id"]))
    assert persisted_appointment is not None
    assert persisted_appointment.status == "concluido"

    first_after = _db_product(db_session, first_product["id"])
    second_after = _db_product(db_session, second_product["id"])
    assert first_after.stock_quantity == 5
    assert second_after.stock_quantity == 2

    db_session.expire_all()
    movements = db_session.scalars(
        select(StockMovement).order_by(StockMovement.created_at.asc(), StockMovement.id.asc())
    ).all()
    assert len(movements) == 4
    assert {(m.product_id, m.movement_type) for m in movements} == {
        (first_after.id, "sale_out"),
        (first_after.id, "sale_return"),
        (second_after.id, "sale_out"),
        (second_after.id, "sale_return"),
    }
    movement_data = {(m.product_id, m.movement_type): m for m in movements}
    assert movement_data[(first_after.id, "sale_out")].quantity_delta == -2
    assert movement_data[(first_after.id, "sale_out")].balance_after == 3
    assert movement_data[(second_after.id, "sale_out")].quantity_delta == -1
    assert movement_data[(second_after.id, "sale_out")].balance_after == 1
    for product_id, expected_delta, expected_balance in (
        (first_after.id, 2, 5),
        (second_after.id, 1, 2),
    ):
        returned = movement_data[(product_id, "sale_return")]
        assert returned.tenant_id == seed.tenants["a"].id
        assert returned.quantity_delta == expected_delta
        assert returned.balance_after == expected_balance
        assert returned.sale_id == sale_id
        assert returned.created_by_user_id == seed.users["a_admin"].id
        assert returned.reason and returned.reason.strip()
        assert returned.created_at.astimezone(UTC).tzinfo == UTC
    assert all(m.sale_id == sale_id for m in movements)
    assert all(m.tenant_id == seed.tenants["a"].id for m in movements)

    db_session.expire_all()
    entries = db_session.scalars(select(FinancialEntry)).all()
    assert len(entries) == 2
    entries_by_type = {entry.entry_type: entry for entry in entries}
    assert set(entries_by_type) == {"revenue", "reversal"}
    revenue = entries_by_type["revenue"]
    assert revenue.tenant_id == seed.tenants["a"].id
    assert revenue.amount == Decimal("71.00")
    assert revenue.source_sale_id == sale_id
    assert revenue.created_by_user_id == seed.users["a_attendant"].id
    assert revenue.occurred_at == original_created_at
    assert revenue.description and revenue.description.strip()
    reversal = entries_by_type["reversal"]
    assert reversal.tenant_id == seed.tenants["a"].id
    assert reversal.amount == Decimal("71.00")
    assert reversal.source_sale_id == sale_id
    assert reversal.created_by_user_id == seed.users["a_admin"].id
    assert reversal.occurred_at == db_sale.cancelled_at
    assert reversal.category is None
    assert reversal.created_at.astimezone(UTC).tzinfo == UTC
    assert reversal.description and reversal.description.strip()
    assert reversal.description != revenue.description

    for headers in (admin_headers, attendant_headers):
        detail = client.get(f"/api/v1/sales/{sale['id']}", headers=headers)
        assert detail.status_code == 200, detail.text
        assert detail.json() == cancelled

    repeated = client.post(cancel_url, headers=admin_headers)
    repeated_body = _assert_error(repeated, 409, "SALE_ALREADY_CANCELLED")
    assert "cancelada" in repeated_body["message"].lower()
    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(StockMovement)) == 4
    assert db_session.scalar(select(func.count()).select_from(FinancialEntry)) == 2
    assert db_session.scalar(select(func.count()).select_from(Sale)) == 1
    assert db_session.scalar(select(func.count()).select_from(SaleItem)) == 3
    assert _db_product(db_session, first_product["id"]).stock_quantity == 5
    assert _db_product(db_session, second_product["id"]).stock_quantity == 2


def test_cancel_service_only_and_zero_total_sales_create_reversal_without_stock_side_effects(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant_headers = auth_headers(seed.users["a_attendant"])
    professional = seed.users["a_professional"]

    service = _create_service(
        client,
        admin_headers,
        name="Tosa",
        price_small="10.00",
        price_medium="25.00",
        price_large="40.00",
    )
    tutor = _create_tutor(client, attendant_headers)
    pet = _create_pet(client, attendant_headers, tutor["id"], size="medium")
    appointment = _create_completed_appointment(
        client,
        attendant_headers,
        tutor["id"],
        pet["id"],
        service["id"],
        professional.id,
        "2030-08-02T09:00:00-03:00",
    )
    service_sale = _create_sale(
        client,
        attendant_headers,
        {
            "tutor_id": tutor["id"],
            "pet_id": pet["id"],
            "payment_method": "credit_card",
            "items": [_service_item(appointment["id"])],
        },
    )
    assert service_sale["total_amount"] == "25.00"

    cancelled_service = client.post(
        f"/api/v1/sales/{service_sale['id']}/cancel", headers=admin_headers
    )
    assert cancelled_service.status_code == 200, cancelled_service.text
    assert cancelled_service.json()["status"] == "cancelada"
    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(StockMovement)) == 0
    entries = db_session.scalars(select(FinancialEntry)).all()
    assert {(entry.entry_type, entry.amount) for entry in entries} == {
        ("revenue", Decimal("25.00")),
        ("reversal", Decimal("25.00")),
    }

    free_product = _create_product(
        client,
        admin_headers,
        name="Amostra Grátis",
        sku="FREE-CANCEL-1",
        price="0.00",
        stock_quantity=1,
        minimum_stock=0,
    )
    zero_sale = _create_sale(
        client,
        attendant_headers,
        {
            "payment_method": "cash",
            "items": [_product_item(free_product["id"], 1)],
        },
    )
    assert zero_sale["total_amount"] == "0.00"
    assert _db_product(db_session, free_product["id"]).stock_quantity == 0

    cancelled_zero = client.post(f"/api/v1/sales/{zero_sale['id']}/cancel", headers=admin_headers)
    assert cancelled_zero.status_code == 200, cancelled_zero.text
    assert cancelled_zero.json()["status"] == "cancelada"
    assert cancelled_zero.json()["total_amount"] == "0.00"
    assert _db_product(db_session, free_product["id"]).stock_quantity == 1

    db_session.expire_all()
    zero_sale_id = uuid.UUID(zero_sale["id"])
    zero_entries = db_session.scalars(
        select(FinancialEntry).where(FinancialEntry.source_sale_id == zero_sale_id)
    ).all()
    assert {(entry.entry_type, entry.amount) for entry in zero_entries} == {
        ("revenue", Decimal("0.00")),
        ("reversal", Decimal("0.00")),
    }
    zero_movements = db_session.scalars(
        select(StockMovement).where(StockMovement.sale_id == zero_sale_id)
    ).all()
    assert {(m.movement_type, m.quantity_delta, m.balance_after) for m in zero_movements} == {
        ("sale_out", -1, 0),
        ("sale_return", 1, 1),
    }


def test_cancel_requires_admin_and_missing_sale_returns_404(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant_headers = auth_headers(seed.users["a_attendant"])
    professional_headers = auth_headers(seed.users["a_professional"])

    product = _create_product(
        client,
        admin_headers,
        name="Produto RBAC",
        sku="RBAC-CANCEL-1",
        price="15.00",
        stock_quantity=5,
        minimum_stock=0,
    )
    sale = _create_sale(
        client,
        attendant_headers,
        {
            "payment_method": "pix",
            "items": [_product_item(product["id"], 1)],
        },
    )
    cancel_url = f"/api/v1/sales/{sale['id']}/cancel"

    for headers in (attendant_headers, professional_headers):
        response = client.post(cancel_url, headers=headers)
        body = _assert_error(response, 403, "FORBIDDEN")
        assert body["message"] == "Você não tem permissão para esta operação."

    db_session.expire_all()
    db_sale = db_session.get(Sale, uuid.UUID(sale["id"]))
    assert db_sale is not None
    assert db_sale.status == "finalizada"
    assert db_sale.cancelled_at is None
    assert db_sale.cancelled_by_user_id is None
    assert _db_product(db_session, product["id"]).stock_quantity == 4
    assert db_session.scalar(select(func.count()).select_from(StockMovement)) == 1
    assert db_session.scalar(select(func.count()).select_from(FinancialEntry)) == 1

    missing = client.post(f"/api/v1/sales/{uuid.uuid4()}/cancel", headers=admin_headers)
    missing_body = _assert_error(missing, 404, "NOT_FOUND")
    assert missing_body["message"] == "Recurso não encontrado."

    cancelled = client.post(cancel_url, headers=admin_headers)
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelada"


def test_concurrent_cancellations_only_one_succeeds_without_duplicate_effects(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant_headers = auth_headers(seed.users["a_attendant"])
    professional = seed.users["a_professional"]

    product = _create_product(
        client,
        admin_headers,
        name="Produto Concorrente",
        sku="CONC-CANCEL-1",
        price="30.00",
        stock_quantity=5,
        minimum_stock=0,
    )
    service = _create_service(
        client,
        admin_headers,
        name="Banho Concorrente",
        price_medium="20.00",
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
        "2030-08-03T09:00:00-03:00",
    )
    sale = _create_sale(
        client,
        attendant_headers,
        {
            "tutor_id": tutor["id"],
            "pet_id": pet["id"],
            "payment_method": "pix",
            "items": [_product_item(product["id"], 2), _service_item(appointment["id"])],
        },
    )
    assert sale["total_amount"] == "80.00"
    assert _db_product(db_session, product["id"]).stock_quantity == 3
    cancel_url = f"/api/v1/sales/{sale['id']}/cancel"

    workers = 4
    barrier = Barrier(workers)

    def cancel(_: int) -> tuple[int, dict[str, Any]]:
        barrier.wait(timeout=15)
        response = client.post(cancel_url, headers=admin_headers)
        return response.status_code, response.json()

    with ThreadPoolExecutor(max_workers=workers) as executor:
        results = list(executor.map(cancel, range(workers)))

    statuses = [status for status, _ in results]
    assert statuses.count(200) == 1, results
    assert statuses.count(409) == workers - 1, results
    for status, body in results:
        if status == 200:
            assert body["status"] == "cancelada"
            assert body["cancelled_by_user_id"] == str(seed.users["a_admin"].id)
        else:
            assert body["code"] == "SALE_ALREADY_CANCELLED"
            assert "cancelada" in body["message"].lower()

    db_session.expire_all()
    sale_id = uuid.UUID(sale["id"])
    db_sale = db_session.get(Sale, sale_id)
    assert db_sale is not None and db_sale.status == "cancelada"
    assert _db_product(db_session, product["id"]).stock_quantity == 5
    movements = db_session.scalars(
        select(StockMovement).where(StockMovement.sale_id == sale_id)
    ).all()
    assert len(movements) == 2
    assert {(m.movement_type, m.quantity_delta, m.balance_after) for m in movements} == {
        ("sale_out", -2, 3),
        ("sale_return", 2, 5),
    }
    entries = db_session.scalars(
        select(FinancialEntry).where(FinancialEntry.source_sale_id == sale_id)
    ).all()
    assert len(entries) == 2
    assert {(entry.entry_type, entry.amount) for entry in entries} == {
        ("revenue", Decimal("80.00")),
        ("reversal", Decimal("80.00")),
    }
    assert db_session.scalar(select(func.count()).select_from(Sale)) == 1
    assert db_session.scalar(select(func.count()).select_from(SaleItem)) == 2
