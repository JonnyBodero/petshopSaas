import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select

from app.models import FinancialEntry, Sale


def _assert_error(response, status_code: int, code: str) -> dict[str, Any]:
    assert response.status_code == status_code, response.text
    body = response.json()
    assert body["code"] == code
    assert isinstance(body["message"], str) and body["message"]
    return body


def _expense_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "description": "Energia elétrica",
        "category": "Utilidades",
        "amount": "240.00",
        "date": "2026-12-25",
    }
    payload.update(overrides)
    return payload


def _create_expense(client, headers, **overrides: object) -> dict[str, Any]:
    response = client.post(
        "/api/v1/financial/expenses",
        headers=headers,
        json=_expense_payload(**overrides),
    )
    assert response.status_code == 201, response.text
    return response.json()


def _insert_sale(
    db_session,
    *,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID,
    total_amount: Decimal,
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
        total_amount=total_amount,
        status="cancelada" if cancelled else "finalizada",
        created_by_user_id=user_id,
        created_at=occurred_at,
        updated_at=occurred_at,
        cancelled_at=occurred_at if cancelled else None,
        cancelled_by_user_id=user_id if cancelled else None,
    )
    db_session.add(sale)
    db_session.commit()
    return sale_id


def _insert_entry(
    db_session,
    *,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID,
    entry_type: str,
    amount: str,
    occurred_at: datetime,
    description: str,
    category: str | None = None,
    source_sale_id: uuid.UUID | None = None,
    created_at: datetime | None = None,
) -> uuid.UUID:
    entry_id = uuid.uuid4()
    entry = FinancialEntry(
        id=entry_id,
        tenant_id=tenant_id,
        entry_type=entry_type,
        description=description,
        category=category,
        amount=Decimal(amount),
        occurred_at=occurred_at,
        source_sale_id=source_sale_id,
        created_by_user_id=user_id,
        created_at=created_at or occurred_at,
    )
    db_session.add(entry)
    db_session.commit()
    return entry_id


def test_create_expense_local_midnight_validation_and_immutability(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])

    response = client.post(
        "/api/v1/financial/expenses",
        headers=admin_headers,
        json=_expense_payload(
            description="  Energia elétrica  ",
            category="  Utilidades  ",
        ),
    )
    assert response.status_code == 201, response.text
    created = response.json()
    assert set(created.keys()) == {
        "id",
        "entry_type",
        "description_id",
        "description",
        "category_id",
        "category",
        "amount",
        "occurred_at",
        "source_sale_id",
        "created_by_user_id",
        "created_at",
    }
    assert created["entry_type"] == "expense"
    assert created["description_id"] is not None
    assert created["category_id"] is not None
    assert created["description"] == "Energia elétrica"
    assert created["category"] == "Utilidades"
    assert created["amount"] == "240.00"
    assert created["occurred_at"] == "2026-12-25T00:00:00-03:00"
    assert created["source_sale_id"] is None
    assert created["created_by_user_id"] == str(seed.users["a_admin"].id)
    assert created["created_at"].endswith("-03:00")

    db_session.expire_all()
    db_entry = db_session.get(FinancialEntry, uuid.UUID(created["id"]))
    assert db_entry is not None
    assert db_entry.tenant_id == seed.tenants["a"].id
    assert db_entry.entry_type == "expense"
    assert db_entry.description == "Energia elétrica"
    assert db_entry.category == "Utilidades"
    assert db_entry.amount == Decimal("240.00")
    assert db_entry.occurred_at.astimezone(UTC) == datetime(2026, 12, 25, 3, 0, 0, tzinfo=UTC)
    assert db_entry.occurred_at.astimezone(UTC).tzinfo == UTC
    assert db_entry.source_sale_id is None
    assert db_entry.created_by_user_id == seed.users["a_admin"].id
    assert db_entry.created_at.astimezone(UTC).tzinfo == UTC

    missing_payloads: list[dict[str, object]] = []
    for field in ("description", "category", "amount", "date"):
        payload = _expense_payload()
        del payload[field]
        missing_payloads.append(payload)

    invalid_payloads: list[dict[str, object]] = [
        *missing_payloads,
        {},
        _expense_payload(description=""),
        _expense_payload(description="   "),
        _expense_payload(description="x" * 256),
        _expense_payload(category=""),
        _expense_payload(category="   "),
        _expense_payload(category="x" * 81),
        _expense_payload(category=None),
        _expense_payload(amount="0.00"),
        _expense_payload(amount="-0.01"),
        _expense_payload(amount="-240.00"),
        _expense_payload(amount="240.0"),
        _expense_payload(amount="240"),
        _expense_payload(amount="240.000"),
        _expense_payload(amount="abc"),
        _expense_payload(amount=""),
        _expense_payload(amount=240.0),
        _expense_payload(amount=240),
        _expense_payload(amount=True),
        _expense_payload(date="25/12/2026"),
        _expense_payload(date="2026-02-30"),
        _expense_payload(date="2026-13-01"),
        _expense_payload(date=""),
        _expense_payload(date=None),
        _expense_payload(tenant_id=str(uuid.uuid4())),
        _expense_payload(id=str(uuid.uuid4())),
        _expense_payload(entry_type="revenue"),
        _expense_payload(source_sale_id=str(uuid.uuid4())),
        _expense_payload(created_by_user_id=str(uuid.uuid4())),
        _expense_payload(occurred_at="2026-12-25T00:00:00-03:00"),
        _expense_payload(created_at="2026-12-25T00:00:00-03:00"),
        _expense_payload(unknown="x"),
    ]
    for payload in invalid_payloads:
        attempt = client.post("/api/v1/financial/expenses", headers=admin_headers, json=payload)
        body = _assert_error(attempt, 422, "VALIDATION_ERROR")
        assert body["errors"]
        assert "traceback" not in attempt.text.lower()

    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(FinancialEntry)) == 1
    assert (
        db_session.get(FinancialEntry, uuid.UUID(created["id"])).description == "Energia elétrica"
    )

    patch_response = client.patch(
        "/api/v1/financial/expenses",
        headers=admin_headers,
        json={"description": "Alterada"},
    )
    patch_body = _assert_error(patch_response, 405, "METHOD_NOT_ALLOWED")
    assert patch_body["message"] == "Método não permitido."
    delete_response = client.delete("/api/v1/financial/expenses", headers=admin_headers)
    delete_body = _assert_error(delete_response, 405, "METHOD_NOT_ALLOWED")
    assert delete_body["message"] == "Método não permitido."

    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(FinancialEntry)) == 1
    stored = db_session.get(FinancialEntry, uuid.UUID(created["id"]))
    assert stored is not None
    assert stored.description == "Energia elétrica"
    assert stored.amount == Decimal("240.00")


def test_entries_local_inclusive_period_type_filter_pagination_and_order(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    tenant_id = seed.tenants["a"].id
    user_id = seed.users["a_admin"].id

    before_start = datetime(2026, 12, 1, 2, 59, 59, tzinfo=UTC)
    start_boundary = datetime(2026, 12, 1, 3, 0, 0, tzinfo=UTC)
    middle = datetime(2026, 12, 1, 13, 0, 0, tzinfo=UTC)
    end_boundary = datetime(2026, 12, 2, 2, 59, 59, tzinfo=UTC)
    after_end = datetime(2026, 12, 2, 3, 0, 0, tzinfo=UTC)

    sale_revenue = _insert_sale(
        db_session,
        tenant_id=tenant_id,
        user_id=user_id,
        total_amount=Decimal("100.00"),
        occurred_at=middle,
    )
    sale_reversal = _insert_sale(
        db_session,
        tenant_id=tenant_id,
        user_id=user_id,
        total_amount=Decimal("30.00"),
        occurred_at=end_boundary,
        cancelled=True,
    )

    outside_before = _insert_entry(
        db_session,
        tenant_id=tenant_id,
        user_id=user_id,
        entry_type="expense",
        amount="10.00",
        occurred_at=before_start,
        description="Despesa antes do período",
        category="Utilidades",
    )
    expense_start = _insert_entry(
        db_session,
        tenant_id=tenant_id,
        user_id=user_id,
        entry_type="expense",
        amount="20.00",
        occurred_at=start_boundary,
        description="Despesa na fronteira inicial",
        category="Utilidades",
    )
    revenue_id = _insert_entry(
        db_session,
        tenant_id=tenant_id,
        user_id=user_id,
        entry_type="revenue",
        amount="100.00",
        occurred_at=middle,
        description="Receita da venda",
        source_sale_id=sale_revenue,
    )
    reversal_id = _insert_entry(
        db_session,
        tenant_id=tenant_id,
        user_id=user_id,
        entry_type="reversal",
        amount="30.00",
        occurred_at=end_boundary,
        description="Estorno da venda",
        source_sale_id=sale_reversal,
    )
    outside_after = _insert_entry(
        db_session,
        tenant_id=tenant_id,
        user_id=user_id,
        entry_type="expense",
        amount="40.00",
        occurred_at=after_end,
        description="Despesa depois do período",
        category="Utilidades",
    )

    period = {"start_date": "2026-12-01", "end_date": "2026-12-01"}
    response = client.get("/api/v1/financial/entries", headers=admin_headers, params=period)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 3
    assert body["limit"] == 50
    assert body["offset"] == 0
    assert [item["id"] for item in body["items"]] == [
        str(reversal_id),
        str(revenue_id),
        str(expense_start),
    ]
    assert {str(outside_before), str(outside_after)}.isdisjoint(
        {item["id"] for item in body["items"]}
    )
    for item in body["items"]:
        assert set(item.keys()) == {
            "id",
            "entry_type",
            "description_id",
            "description",
            "category_id",
            "category",
            "amount",
            "occurred_at",
            "source_sale_id",
            "created_by_user_id",
            "created_at",
        }
        assert item["created_at"].endswith("-03:00")
    by_id = {item["id"]: item for item in body["items"]}
    assert by_id[str(expense_start)]["occurred_at"] == "2026-12-01T00:00:00-03:00"
    assert by_id[str(expense_start)]["source_sale_id"] is None
    assert by_id[str(expense_start)]["category"] == "Utilidades"
    assert by_id[str(revenue_id)]["occurred_at"] == "2026-12-01T10:00:00-03:00"
    assert by_id[str(revenue_id)]["source_sale_id"] == str(sale_revenue)
    assert by_id[str(reversal_id)]["occurred_at"] == "2026-12-01T23:59:59-03:00"
    assert by_id[str(reversal_id)]["source_sale_id"] == str(sale_reversal)
    assert by_id[str(reversal_id)]["category"] is None

    expected_by_type = {
        "expense": [str(expense_start)],
        "revenue": [str(revenue_id)],
        "reversal": [str(reversal_id)],
    }
    for entry_type, expected_ids in expected_by_type.items():
        filtered = client.get(
            "/api/v1/financial/entries",
            headers=admin_headers,
            params={**period, "entry_type": entry_type},
        )
        assert filtered.status_code == 200, filtered.text
        filtered_body = filtered.json()
        assert filtered_body["total"] == 1
        assert [item["id"] for item in filtered_body["items"]] == expected_ids

    paged = client.get(
        "/api/v1/financial/entries",
        headers=admin_headers,
        params={**period, "limit": 2, "offset": 1},
    )
    assert paged.status_code == 200, paged.text
    paged_body = paged.json()
    assert paged_body["total"] == 3
    assert paged_body["limit"] == 2
    assert paged_body["offset"] == 1
    assert [item["id"] for item in paged_body["items"]] == [
        str(revenue_id),
        str(expense_start),
    ]

    for params in (
        {"start_date": "2026-12-01"},
        {"end_date": "2026-12-01"},
        {"start_date": "2026-02-30", "end_date": "2026-12-01"},
        {**period, "entry_type": "invalid"},
        {**period, "limit": 101},
        {**period, "limit": 0},
        {**period, "offset": -1},
    ):
        invalid = client.get("/api/v1/financial/entries", headers=admin_headers, params=params)
        body = _assert_error(invalid, 422, "VALIDATION_ERROR")
        assert body["errors"]

    invalid_period = client.get(
        "/api/v1/financial/entries",
        headers=admin_headers,
        params={"start_date": "2026-12-02", "end_date": "2026-12-01"},
    )
    invalid_period_body = _assert_error(invalid_period, 422, "INVALID_PERIOD")
    assert "data inicial" in invalid_period_body["message"].lower()


def test_summary_net_revenue_expense_balance_boundaries_empty_and_cancelled_sale(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    tenant_id = seed.tenants["a"].id
    user_id = seed.users["a_admin"].id

    dec1_0900_local = datetime(2026, 12, 1, 12, 0, 0, tzinfo=UTC)
    dec1_1000_local = datetime(2026, 12, 1, 13, 0, 0, tzinfo=UTC)
    dec1_1100_local = datetime(2026, 12, 1, 14, 0, 0, tzinfo=UTC)
    dec1_0000_local = datetime(2026, 12, 1, 3, 0, 0, tzinfo=UTC)
    nov30_235959_local = datetime(2026, 12, 1, 2, 59, 59, tzinfo=UTC)
    dec2_0000_local = datetime(2026, 12, 2, 3, 0, 0, tzinfo=UTC)
    dec3_0000_local = datetime(2026, 12, 3, 3, 0, 0, tzinfo=UTC)
    dec4_1200_local = datetime(2026, 12, 4, 15, 0, 0, tzinfo=UTC)

    sale_one = _insert_sale(
        db_session,
        tenant_id=tenant_id,
        user_id=user_id,
        total_amount=Decimal("100.00"),
        occurred_at=dec1_1000_local,
    )
    sale_two = _insert_sale(
        db_session,
        tenant_id=tenant_id,
        user_id=user_id,
        total_amount=Decimal("30.00"),
        occurred_at=dec1_1100_local,
        cancelled=True,
    )
    sale_outside = _insert_sale(
        db_session,
        tenant_id=tenant_id,
        user_id=user_id,
        total_amount=Decimal("999.00"),
        occurred_at=nov30_235959_local,
    )
    cancelled_only_sale = _insert_sale(
        db_session,
        tenant_id=tenant_id,
        user_id=user_id,
        total_amount=Decimal("15.00"),
        occurred_at=dec4_1200_local,
        cancelled=True,
    )

    _insert_entry(
        db_session,
        tenant_id=tenant_id,
        user_id=user_id,
        entry_type="revenue",
        amount="100.00",
        occurred_at=dec1_1000_local,
        description="Receita venda um",
        source_sale_id=sale_one,
    )
    _insert_entry(
        db_session,
        tenant_id=tenant_id,
        user_id=user_id,
        entry_type="revenue",
        amount="30.00",
        occurred_at=dec1_0900_local,
        description="Receita venda dois",
        source_sale_id=sale_two,
    )
    _insert_entry(
        db_session,
        tenant_id=tenant_id,
        user_id=user_id,
        entry_type="reversal",
        amount="30.00",
        occurred_at=dec1_1100_local,
        description="Estorno venda dois",
        source_sale_id=sale_two,
    )
    _insert_entry(
        db_session,
        tenant_id=tenant_id,
        user_id=user_id,
        entry_type="expense",
        amount="20.00",
        occurred_at=dec1_0000_local,
        description="Despesa do dia 1",
        category="Utilidades",
    )
    _insert_entry(
        db_session,
        tenant_id=tenant_id,
        user_id=user_id,
        entry_type="revenue",
        amount="999.00",
        occurred_at=nov30_235959_local,
        description="Receita fora do período",
        source_sale_id=sale_outside,
    )
    _insert_entry(
        db_session,
        tenant_id=tenant_id,
        user_id=user_id,
        entry_type="expense",
        amount="5.00",
        occurred_at=dec2_0000_local,
        description="Despesa do dia 2",
        category="Utilidades",
    )
    _insert_entry(
        db_session,
        tenant_id=tenant_id,
        user_id=user_id,
        entry_type="expense",
        amount="100.00",
        occurred_at=dec3_0000_local,
        description="Despesa do dia 3",
        category="Utilidades",
    )
    _insert_entry(
        db_session,
        tenant_id=tenant_id,
        user_id=user_id,
        entry_type="revenue",
        amount="15.00",
        occurred_at=dec4_1200_local,
        description="Receita venda cancelada",
        source_sale_id=cancelled_only_sale,
    )
    _insert_entry(
        db_session,
        tenant_id=tenant_id,
        user_id=user_id,
        entry_type="reversal",
        amount="15.00",
        occurred_at=dec4_1200_local,
        description="Estorno venda cancelada",
        source_sale_id=cancelled_only_sale,
    )

    summary = client.get(
        "/api/v1/financial/summary",
        headers=admin_headers,
        params={"start_date": "2026-12-01", "end_date": "2026-12-01"},
    )
    assert summary.status_code == 200, summary.text
    assert summary.json() == {
        "start_date": "2026-12-01",
        "end_date": "2026-12-01",
        "total_revenue": "100.00",
        "total_expense": "20.00",
        "balance": "80.00",
    }

    two_days = client.get(
        "/api/v1/financial/summary",
        headers=admin_headers,
        params={"start_date": "2026-12-01", "end_date": "2026-12-02"},
    )
    assert two_days.status_code == 200, two_days.text
    assert two_days.json() == {
        "start_date": "2026-12-01",
        "end_date": "2026-12-02",
        "total_revenue": "100.00",
        "total_expense": "25.00",
        "balance": "75.00",
    }

    cancelled_only = client.get(
        "/api/v1/financial/summary",
        headers=admin_headers,
        params={"start_date": "2026-12-04", "end_date": "2026-12-04"},
    )
    assert cancelled_only.status_code == 200, cancelled_only.text
    assert cancelled_only.json() == {
        "start_date": "2026-12-04",
        "end_date": "2026-12-04",
        "total_revenue": "0.00",
        "total_expense": "0.00",
        "balance": "0.00",
    }

    negative_balance = client.get(
        "/api/v1/financial/summary",
        headers=admin_headers,
        params={"start_date": "2026-12-03", "end_date": "2026-12-03"},
    )
    assert negative_balance.status_code == 200, negative_balance.text
    assert negative_balance.json() == {
        "start_date": "2026-12-03",
        "end_date": "2026-12-03",
        "total_revenue": "0.00",
        "total_expense": "100.00",
        "balance": "-100.00",
    }

    empty = client.get(
        "/api/v1/financial/summary",
        headers=admin_headers,
        params={"start_date": "2025-01-01", "end_date": "2025-01-02"},
    )
    assert empty.status_code == 200, empty.text
    assert empty.json() == {
        "start_date": "2025-01-01",
        "end_date": "2025-01-02",
        "total_revenue": "0.00",
        "total_expense": "0.00",
        "balance": "0.00",
    }

    invalid_period = client.get(
        "/api/v1/financial/summary",
        headers=admin_headers,
        params={"start_date": "2026-12-02", "end_date": "2026-12-01"},
    )
    invalid_body = _assert_error(invalid_period, 422, "INVALID_PERIOD")
    assert "data inicial" in invalid_body["message"].lower()

    for params in (
        {"start_date": "2026-12-01"},
        {"end_date": "2026-12-01"},
        {"start_date": "2026-02-30", "end_date": "2026-12-01"},
    ):
        invalid = client.get("/api/v1/financial/summary", headers=admin_headers, params=params)
        body = _assert_error(invalid, 422, "VALIDATION_ERROR")
        assert body["errors"]


def test_financial_endpoints_deny_non_admin_roles(client, seed, auth_headers, db_session) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant_headers = auth_headers(seed.users["a_attendant"])
    professional_headers = auth_headers(seed.users["a_professional"])

    created = _create_expense(client, admin_headers, amount="50.00")
    assert created["amount"] == "50.00"
    period = {"start_date": "2026-12-01", "end_date": "2026-12-31"}

    for headers in (
        attendant_headers,
        professional_headers,
        auth_headers(seed.users["b_attendant"]),
    ):
        attempts = [
            client.post(
                "/api/v1/financial/expenses",
                headers=headers,
                json=_expense_payload(description="Proibida"),
            ),
            client.get("/api/v1/financial/entries", headers=headers, params=period),
            client.get("/api/v1/financial/summary", headers=headers, params=period),
        ]
        for response in attempts:
            body = _assert_error(response, 403, "FORBIDDEN")
            assert body["message"] == "Você não tem permissão para esta operação."

    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(FinancialEntry)) == 1
