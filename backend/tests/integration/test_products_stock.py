import uuid
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select

from app.models import FinancialEntry, Product, StockMovement


def _assert_error(response, status_code: int, code: str) -> dict[str, Any]:
    assert response.status_code == status_code, response.text
    body = response.json()
    assert body["code"] == code
    assert isinstance(body["message"], str) and body["message"]
    return body


def _product_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": "Ração Premium 10kg",
        "sku": "RAC-10",
        "category": "Rações",
        "price": "189.90",
        "stock_quantity": 12,
        "minimum_stock": 3,
    }
    payload.update(overrides)
    return payload


def _create_product(client, headers, **overrides: object) -> dict[str, Any]:
    response = client.post("/api/v1/products", headers=headers, json=_product_payload(**overrides))
    assert response.status_code == 201, response.text
    return response.json()


def _movement_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "movement_type": "entry",
        "quantity_delta": 10,
        "reason": "Compra de fornecedor",
    }
    payload.update(overrides)
    return payload


def _db_product(db_session, product_id: str) -> Product:
    db_session.expire_all()
    product = db_session.get(Product, uuid.UUID(product_id))
    assert product is not None
    return product


def test_product_crud_validation_sku_uniqueness_and_low_stock(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    other_admin_headers = auth_headers(seed.users["b_admin"])

    created_response = client.post(
        "/api/v1/products",
        headers=admin_headers,
        json=_product_payload(
            name="  Ração Premium 10kg  ",
            sku="  RAC-10  ",
            category="  Rações  ",
        ),
    )
    assert created_response.status_code == 201, created_response.text
    created = created_response.json()
    assert set(created.keys()) == {
        "id",
        "name_id",
        "name",
        "sku",
        "category",
        "category_id",
        "price",
        "stock_quantity",
        "minimum_stock",
        "is_active",
        "low_stock",
        "unit_id",
        "unit",
        "pack_quantity",
    }
    assert created["name_id"]
    assert created["name"] == "Ração Premium 10kg"
    assert created["sku"] == "RAC-10"
    assert created["category"] == "Rações"
    assert created["category_id"]
    assert created["price"] == "189.90"
    assert created["stock_quantity"] == 12
    assert created["minimum_stock"] == 3
    assert created["is_active"] is True
    assert created["low_stock"] is False
    assert created["unit_id"]
    assert created["unit"] == "un"
    assert created["pack_quantity"] == 1

    db_created = _db_product(db_session, created["id"])
    assert db_created.tenant_id == seed.tenants["a"].id
    assert db_created.name == "Ração Premium 10kg"
    assert db_created.sku == "RAC-10"
    assert db_created.category == "Rações"
    assert db_created.price == Decimal("189.90")
    assert db_created.stock_quantity == 12
    assert db_created.minimum_stock == 3
    assert db_created.is_active is True

    minimal_response = client.post(
        "/api/v1/products",
        headers=admin_headers,
        json={
            "name": "Brinquedo",
            "sku": "   ",
            "category": "Brinquedos",
            "price": "0.00",
        },
    )
    assert minimal_response.status_code == 201, minimal_response.text
    minimal = minimal_response.json()
    assert minimal["sku"] is None
    assert minimal["price"] == "0.00"
    assert minimal["stock_quantity"] == 0
    assert minimal["minimum_stock"] == 0
    assert minimal["low_stock"] is True

    boundary = _create_product(
        client,
        admin_headers,
        name="Limite",
        sku="LIM-1",
        price="10.00",
        stock_quantity=3,
        minimum_stock=3,
    )
    assert boundary["low_stock"] is True

    same_sku_other_tenant = _create_product(
        client, other_admin_headers, name="Ração Tenant B", sku="RAC-10"
    )
    assert same_sku_other_tenant["sku"] == "RAC-10"
    db_session.expire_all()
    same_sku_rows = db_session.scalars(select(Product).where(Product.sku == "RAC-10")).all()
    assert {row.tenant_id for row in same_sku_rows} == {
        seed.tenants["a"].id,
        seed.tenants["b"].id,
    }

    duplicate_sku = client.post(
        "/api/v1/products",
        headers=admin_headers,
        json=_product_payload(name="Duplicado", sku="RAC-10"),
    )
    duplicate_body = _assert_error(duplicate_sku, 409, "SKU_ALREADY_EXISTS")
    assert "sku" in duplicate_body["message"].lower()

    second = _create_product(
        client, admin_headers, name="Coleira", sku="COL-1", stock_quantity=5, minimum_stock=2
    )
    duplicate_update = client.patch(
        f"/api/v1/products/{second['id']}",
        headers=admin_headers,
        json={"sku": "RAC-10"},
    )
    duplicate_update_body = _assert_error(duplicate_update, 409, "SKU_ALREADY_EXISTS")
    assert "sku" in duplicate_update_body["message"].lower()

    same_own_sku = client.patch(
        f"/api/v1/products/{second['id']}",
        headers=admin_headers,
        json={"sku": "  COL-1  "},
    )
    assert same_own_sku.status_code == 200, same_own_sku.text
    assert same_own_sku.json()["sku"] == "COL-1"

    partial = client.patch(
        f"/api/v1/products/{created['id']}",
        headers=admin_headers,
        json={
            "name": "  Ração Premium 15kg  ",
            "category": "  Alimentos  ",
            "price": "199.90",
            "minimum_stock": 12,
        },
    )
    assert partial.status_code == 200, partial.text
    partial_body = partial.json()
    assert partial_body["name"] == "Ração Premium 15kg"
    assert partial_body["sku"] == "RAC-10"
    assert partial_body["category"] == "Alimentos"
    assert partial_body["price"] == "199.90"
    assert partial_body["stock_quantity"] == 12
    assert partial_body["minimum_stock"] == 12
    assert partial_body["low_stock"] is True

    raised_minimum = client.patch(
        f"/api/v1/products/{created['id']}",
        headers=admin_headers,
        json={"minimum_stock": 11},
    )
    assert raised_minimum.status_code == 200, raised_minimum.text
    assert raised_minimum.json()["low_stock"] is False

    empty_patch = client.patch(f"/api/v1/products/{created['id']}", headers=admin_headers, json={})
    assert empty_patch.status_code == 200, empty_patch.text
    assert empty_patch.json() == raised_minimum.json()

    cleared_sku = client.patch(
        f"/api/v1/products/{second['id']}", headers=admin_headers, json={"sku": "  "}
    )
    assert cleared_sku.status_code == 200, cleared_sku.text
    assert cleared_sku.json()["sku"] is None
    replacement = _create_product(client, admin_headers, name="Substituto", sku="COL-1")
    assert replacement["sku"] == "COL-1"

    invalid_creates: list[dict[str, object]] = [
        {},
        _product_payload(name=""),
        _product_payload(name="   "),
        _product_payload(name="x" * 151),
        _product_payload(sku="x" * 65),
        _product_payload(category=""),
        _product_payload(category="   "),
        _product_payload(category="x" * 81),
        _product_payload(price="-0.01"),
        _product_payload(price="10"),
        _product_payload(price="10.0"),
        _product_payload(price=10.0),
        _product_payload(price=10),
        _product_payload(price=True),
        _product_payload(stock_quantity=-1),
        _product_payload(stock_quantity=1.5),
        _product_payload(stock_quantity=True),
        _product_payload(minimum_stock=-1),
        _product_payload(minimum_stock=1.5),
        _product_payload(minimum_stock=True),
        _product_payload(tenant_id=str(uuid.uuid4())),
        _product_payload(is_active=False),
        _product_payload(low_stock=True),
        _product_payload(id=str(uuid.uuid4())),
        _product_payload(unknown="x"),
    ]
    without_price = _product_payload()
    del without_price["price"]
    invalid_creates.append(without_price)
    without_category = _product_payload()
    del without_category["category"]
    invalid_creates.append(without_category)

    for payload in invalid_creates:
        response = client.post("/api/v1/products", headers=admin_headers, json=payload)
        body = _assert_error(response, 422, "VALIDATION_ERROR")
        assert body["errors"]
        assert "traceback" not in response.text.lower()

    invalid_updates: list[dict[str, object]] = [
        {"name": None},
        {"name": ""},
        {"name": "x" * 151},
        {"category": None},
        {"category": "   "},
        {"category": "x" * 81},
        {"price": None},
        {"price": "-0.01"},
        {"price": "199.9"},
        {"price": 199.9},
        {"minimum_stock": None},
        {"minimum_stock": -1},
        {"minimum_stock": 1.2},
        {"sku": "x" * 65},
        {"stock_quantity": 30},
        {"is_active": False},
        {"tenant_id": str(uuid.uuid4())},
        {"id": str(uuid.uuid4())},
        {"unknown": "x"},
    ]
    for payload in invalid_updates:
        response = client.patch(
            f"/api/v1/products/{created['id']}", headers=admin_headers, json=payload
        )
        body = _assert_error(response, 422, "VALIDATION_ERROR")
        assert body["errors"]

    unchanged = _db_product(db_session, created["id"])
    assert unchanged.stock_quantity == 12
    assert unchanged.name == "Ração Premium 15kg"
    assert unchanged.minimum_stock == 11


def test_product_listing_inactivation_rbac_and_delete_returns_405(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    attendant_headers = auth_headers(seed.users["a_attendant"])
    professional_headers = auth_headers(seed.users["a_professional"])

    first = _create_product(client, admin_headers, name="Produto Ativo 1", sku="P-1")
    second = _create_product(client, admin_headers, name="Produto Ativo 2", sku="P-2")
    to_deactivate = _create_product(client, admin_headers, name="Produto Inativo", sku="P-3")

    for method, path, payload in [
        ("POST", "/api/v1/products", _product_payload(name="Proibido", sku="PROIB-1")),
        ("PATCH", f"/api/v1/products/{first['id']}", {"name": "Proibido"}),
        ("POST", f"/api/v1/products/{first['id']}/deactivate", None),
        ("POST", f"/api/v1/products/{first['id']}/reactivate", None),
    ]:
        kwargs: dict[str, Any] = {"headers": attendant_headers}
        if payload is not None:
            kwargs["json"] = payload
        response = client.request(method, path, **kwargs)
        body = _assert_error(response, 403, "FORBIDDEN")
        assert body["message"] == "Você não tem permissão para esta operação."

    for method, path, payload in [
        ("GET", "/api/v1/products", None),
        ("GET", f"/api/v1/products/{first['id']}", None),
        ("POST", "/api/v1/products", _product_payload(name="Proibido P", sku="PROIB-P")),
        ("PATCH", f"/api/v1/products/{first['id']}", {"name": "Proibido P"}),
        ("POST", f"/api/v1/products/{first['id']}/deactivate", None),
        ("POST", f"/api/v1/products/{first['id']}/reactivate", None),
        ("GET", f"/api/v1/products/{first['id']}/stock-movements", None),
        (
            "POST",
            f"/api/v1/products/{first['id']}/stock-movements",
            _movement_payload(),
        ),
    ]:
        kwargs = {"headers": professional_headers}
        if payload is not None:
            kwargs["json"] = payload
        response = client.request(method, path, **kwargs)
        body = _assert_error(response, 403, "FORBIDDEN")
        assert body["message"] == "Você não tem permissão para esta operação."

    for method, path, payload in [
        ("GET", f"/api/v1/products/{first['id']}/stock-movements", None),
        (
            "POST",
            f"/api/v1/products/{first['id']}/stock-movements",
            _movement_payload(),
        ),
    ]:
        kwargs = {"headers": attendant_headers}
        if payload is not None:
            kwargs["json"] = payload
        response = client.request(method, path, **kwargs)
        body = _assert_error(response, 403, "FORBIDDEN")
        assert body["message"] == "Você não tem permissão para esta operação."

    detail = client.get(f"/api/v1/products/{first['id']}", headers=attendant_headers)
    assert detail.status_code == 200, detail.text
    assert detail.json() == first

    default_list = client.get("/api/v1/products", headers=attendant_headers)
    assert default_list.status_code == 200, default_list.text
    default_body = default_list.json()
    assert default_body["total"] == 3
    assert default_body["limit"] == 50
    assert default_body["offset"] == 0
    assert [item["id"] for item in default_body["items"]] == [
        first["id"],
        second["id"],
        to_deactivate["id"],
    ]

    attendant_inactive = client.get(
        "/api/v1/products?include_inactive=true", headers=attendant_headers
    )
    inactive_body = _assert_error(attendant_inactive, 403, "FORBIDDEN")
    assert inactive_body["message"] == "Você não tem permissão para esta operação."

    deactivated = client.post(
        f"/api/v1/products/{to_deactivate['id']}/deactivate", headers=admin_headers
    )
    assert deactivated.status_code == 200, deactivated.text
    assert deactivated.json()["is_active"] is False

    detail_inactive = client.get(
        f"/api/v1/products/{to_deactivate['id']}", headers=attendant_headers
    )
    assert detail_inactive.status_code == 200, detail_inactive.text
    assert detail_inactive.json()["is_active"] is False

    active_only = client.get("/api/v1/products", headers=admin_headers)
    assert active_only.status_code == 200, active_only.text
    active_body = active_only.json()
    assert active_body["total"] == 2
    assert [item["id"] for item in active_body["items"]] == [first["id"], second["id"]]

    full = client.get("/api/v1/products?include_inactive=true", headers=admin_headers)
    assert full.status_code == 200, full.text
    full_body = full.json()
    assert full_body["total"] == 3
    assert [item["id"] for item in full_body["items"]] == [
        first["id"],
        second["id"],
        to_deactivate["id"],
    ]

    paged = client.get(
        "/api/v1/products?include_inactive=true&limit=1&offset=1",
        headers=admin_headers,
    )
    assert paged.status_code == 200, paged.text
    paged_body = paged.json()
    assert paged_body["total"] == 3
    assert paged_body["limit"] == 1
    assert paged_body["offset"] == 1
    assert [item["id"] for item in paged_body["items"]] == [second["id"]]

    for params in ({"limit": "101"}, {"limit": "0"}, {"offset": "-1"}):
        response = client.get("/api/v1/products", headers=admin_headers, params=params)
        _assert_error(response, 422, "VALIDATION_ERROR")

    reactivated = client.post(
        f"/api/v1/products/{to_deactivate['id']}/reactivate", headers=admin_headers
    )
    assert reactivated.status_code == 200, reactivated.text
    assert reactivated.json()["is_active"] is True

    delete_response = client.delete(f"/api/v1/products/{first['id']}", headers=admin_headers)
    delete_body = _assert_error(delete_response, 405, "METHOD_NOT_ALLOWED")
    assert delete_body["message"] == "Método não permitido."

    missing_detail = client.get(f"/api/v1/products/{uuid.uuid4()}", headers=admin_headers)
    _assert_error(missing_detail, 404, "NOT_FOUND")
    missing_patch = client.patch(
        f"/api/v1/products/{uuid.uuid4()}",
        headers=admin_headers,
        json={"name": "Fantasma"},
    )
    _assert_error(missing_patch, 404, "NOT_FOUND")

    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(Product)) == 3


def test_stock_movements_manual_entry_adjustment_balance_history_and_pagination(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    product = _create_product(
        client,
        admin_headers,
        name="Shampoo",
        sku="SH-1",
        price="25.00",
        stock_quantity=5,
        minimum_stock=5,
    )
    assert product["low_stock"] is True

    entry_response = client.post(
        f"/api/v1/products/{product['id']}/stock-movements",
        headers=admin_headers,
        json=_movement_payload(
            movement_type="entry",
            quantity_delta=10,
            reason="  Compra de fornecedor  ",
        ),
    )
    assert entry_response.status_code == 201, entry_response.text
    entry = entry_response.json()
    assert set(entry.keys()) == {
        "id",
        "product_id",
        "movement_type",
        "quantity_delta",
        "balance_after",
        "reason",
        "sale_id",
        "created_by_user_id",
        "created_at",
    }
    assert entry["product_id"] == product["id"]
    assert entry["movement_type"] == "entry"
    assert entry["quantity_delta"] == 10
    assert entry["balance_after"] == 15
    assert entry["reason"] == "Compra de fornecedor"
    assert entry["sale_id"] is None
    assert entry["created_by_user_id"] == str(seed.users["a_admin"].id)
    assert entry["created_at"].endswith("-03:00")

    product_after_entry = client.get(
        f"/api/v1/products/{product['id']}", headers=admin_headers
    ).json()
    assert product_after_entry["stock_quantity"] == 15
    assert product_after_entry["low_stock"] is False

    adjustment_response = client.post(
        f"/api/v1/products/{product['id']}/stock-movements",
        headers=admin_headers,
        json=_movement_payload(
            movement_type="adjustment",
            quantity_delta=-3,
            reason="  Produto avariado  ",
        ),
    )
    assert adjustment_response.status_code == 201, adjustment_response.text
    adjustment = adjustment_response.json()
    assert adjustment["movement_type"] == "adjustment"
    assert adjustment["quantity_delta"] == -3
    assert adjustment["balance_after"] == 12
    assert adjustment["reason"] == "Produto avariado"
    assert adjustment["sale_id"] is None
    assert adjustment["created_at"].endswith("-03:00")

    positive_adjustment_response = client.post(
        f"/api/v1/products/{product['id']}/stock-movements",
        headers=admin_headers,
        json=_movement_payload(
            movement_type="adjustment",
            quantity_delta=2,
            reason="Correção de inventário",
        ),
    )
    assert positive_adjustment_response.status_code == 201, positive_adjustment_response.text
    positive_adjustment = positive_adjustment_response.json()
    assert positive_adjustment["balance_after"] == 14

    db_session.expire_all()
    db_product = _db_product(db_session, product["id"])
    assert db_product.stock_quantity == 14
    db_movements = db_session.scalars(
        select(StockMovement)
        .where(StockMovement.product_id == uuid.UUID(product["id"]))
        .order_by(StockMovement.created_at.asc(), StockMovement.id.asc())
    ).all()
    assert len(db_movements) == 3
    assert [movement.balance_after for movement in db_movements] == [15, 12, 14]
    assert all(movement.tenant_id == seed.tenants["a"].id for movement in db_movements)
    assert all(movement.sale_id is None for movement in db_movements)
    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(FinancialEntry)) == 0

    history = client.get(f"/api/v1/products/{product['id']}/stock-movements", headers=admin_headers)
    assert history.status_code == 200, history.text
    history_body = history.json()
    assert history_body["total"] == 3
    assert history_body["limit"] == 50
    assert history_body["offset"] == 0
    assert [item["id"] for item in history_body["items"]] == [
        positive_adjustment["id"],
        adjustment["id"],
        entry["id"],
    ]

    paged = client.get(
        f"/api/v1/products/{product['id']}/stock-movements?limit=2&offset=1",
        headers=admin_headers,
    )
    assert paged.status_code == 200, paged.text
    paged_body = paged.json()
    assert paged_body["total"] == 3
    assert paged_body["limit"] == 2
    assert paged_body["offset"] == 1
    assert [item["id"] for item in paged_body["items"]] == [
        adjustment["id"],
        entry["id"],
    ]

    threshold_response = client.post(
        f"/api/v1/products/{product['id']}/stock-movements",
        headers=admin_headers,
        json=_movement_payload(
            movement_type="adjustment",
            quantity_delta=-12,
            reason="Ajuste até o mínimo",
        ),
    )
    assert threshold_response.status_code == 201, threshold_response.text
    assert threshold_response.json()["balance_after"] == 2
    low_product = client.get(f"/api/v1/products/{product['id']}", headers=admin_headers)
    assert low_product.status_code == 200, low_product.text
    assert low_product.json()["low_stock"] is True
    assert low_product.json()["stock_quantity"] == 2


def test_stock_movement_validation_insufficient_stock_and_inactive_product(
    client, seed, auth_headers, db_session
) -> None:
    admin_headers = auth_headers(seed.users["a_admin"])
    product = _create_product(
        client,
        admin_headers,
        name="Coleira",
        sku="COL-9",
        price="30.00",
        stock_quantity=2,
        minimum_stock=2,
    )

    invalid_payloads: list[dict[str, object]] = [
        {"movement_type": "entry", "quantity_delta": 0, "reason": "x"},
        {"movement_type": "entry", "quantity_delta": -1, "reason": "x"},
        {"movement_type": "entry", "quantity_delta": 1, "reason": "   "},
        {"movement_type": "entry", "quantity_delta": 1},
        {"movement_type": "adjustment", "quantity_delta": 0, "reason": "x"},
        {"movement_type": "adjustment", "quantity_delta": 1.5, "reason": "x"},
        {"movement_type": "adjustment", "quantity_delta": "1", "reason": "x"},
        {"movement_type": "adjustment", "quantity_delta": True, "reason": "x"},
        {"movement_type": "adjustment", "quantity_delta": 1, "reason": "x" * 256},
        {"movement_type": "sale_out", "quantity_delta": -1, "reason": "x"},
        {"movement_type": "sale_return", "quantity_delta": 1, "reason": "x"},
        {"movement_type": "unknown", "quantity_delta": 1, "reason": "x"},
        _movement_payload(tenant_id=str(uuid.uuid4())),
        _movement_payload(sale_id=str(uuid.uuid4())),
        _movement_payload(balance_after=99),
        _movement_payload(product_id=product["id"]),
    ]
    for payload in invalid_payloads:
        response = client.post(
            f"/api/v1/products/{product['id']}/stock-movements",
            headers=admin_headers,
            json=payload,
        )
        body = _assert_error(response, 422, "VALIDATION_ERROR")
        assert body["errors"]

    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(StockMovement)) == 0
    assert _db_product(db_session, product["id"]).stock_quantity == 2

    insufficient = client.post(
        f"/api/v1/products/{product['id']}/stock-movements",
        headers=admin_headers,
        json=_movement_payload(
            movement_type="adjustment",
            quantity_delta=-3,
            reason="Ajuste inválido",
        ),
    )
    insufficient_body = _assert_error(insufficient, 422, "INSUFFICIENT_STOCK")
    assert "estoque" in insufficient_body["message"].lower()
    db_session.expire_all()
    assert _db_product(db_session, product["id"]).stock_quantity == 2
    assert db_session.scalar(select(func.count()).select_from(StockMovement)) == 0

    exact_zero = client.post(
        f"/api/v1/products/{product['id']}/stock-movements",
        headers=admin_headers,
        json=_movement_payload(
            movement_type="adjustment",
            quantity_delta=-2,
            reason="Zerando estoque",
        ),
    )
    assert exact_zero.status_code == 201, exact_zero.text
    assert exact_zero.json()["balance_after"] == 0
    assert _db_product(db_session, product["id"]).stock_quantity == 0

    deactivated = client.post(f"/api/v1/products/{product['id']}/deactivate", headers=admin_headers)
    assert deactivated.status_code == 200, deactivated.text

    inactive_movement = client.post(
        f"/api/v1/products/{product['id']}/stock-movements",
        headers=admin_headers,
        json=_movement_payload(quantity_delta=5, reason="Reposição"),
    )
    inactive_body = _assert_error(inactive_movement, 422, "INACTIVE_REFERENCE")
    assert "produto" in inactive_body["message"].lower()
    db_session.expire_all()
    assert _db_product(db_session, product["id"]).stock_quantity == 0
    assert db_session.scalar(select(func.count()).select_from(StockMovement)) == 1

    history_inactive = client.get(
        f"/api/v1/products/{product['id']}/stock-movements", headers=admin_headers
    )
    assert history_inactive.status_code == 200, history_inactive.text
    assert history_inactive.json()["total"] == 1

    reactivated = client.post(f"/api/v1/products/{product['id']}/reactivate", headers=admin_headers)
    assert reactivated.status_code == 200, reactivated.text
    entry = client.post(
        f"/api/v1/products/{product['id']}/stock-movements",
        headers=admin_headers,
        json=_movement_payload(quantity_delta=5, reason="Reposição"),
    )
    assert entry.status_code == 201, entry.text
    assert entry.json()["balance_after"] == 5

    missing_post = client.post(
        f"/api/v1/products/{uuid.uuid4()}/stock-movements",
        headers=admin_headers,
        json=_movement_payload(),
    )
    _assert_error(missing_post, 404, "NOT_FOUND")
    missing_get = client.get(
        f"/api/v1/products/{uuid.uuid4()}/stock-movements", headers=admin_headers
    )
    _assert_error(missing_get, 404, "NOT_FOUND")
