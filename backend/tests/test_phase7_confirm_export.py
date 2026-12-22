"""Phase 7 tests: manual confirmation rules, draft deletion, confirmed protection, and exports."""

import csv
import io
from pathlib import Path
import sys

from fastapi.testclient import TestClient
import openpyxl
import pytest
from sqlalchemy import delete, select

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.database.session import SessionLocal
from backend.app.main import app
from backend.app.models.models import Customer, Order, OrderItem, OrderMessage, Product


client = TestClient(app)


def _cleanup_order(order_id: int) -> None:
    with SessionLocal() as db:
        db.execute(delete(OrderMessage).where(OrderMessage.order_id == order_id))
        db.execute(delete(OrderItem).where(OrderItem.order_id == order_id))
        db.execute(delete(Order).where(Order.id == order_id))
        db.commit()


def _create_test_order(
    order_number: str,
    with_customer: bool = True,
    with_date: bool = True,
    valid_item: bool = True,
) -> int:
    with SessionLocal() as db:
        cust = db.scalar(select(Customer).where(Customer.customer_id == "C001"))
        prod = db.scalar(select(Product).where(Product.sku == "HB-MS-M10-40"))
        from datetime import date

        ord_obj = Order(
            order_number=order_number,
            customer_id=cust.id if with_customer else None,
            customer_name_raw=None if with_customer else "Unknown Co",
            delivery_date=date(2026, 12, 24) if with_date else None,
            delivery_notes="Test order",
            status="Pending Review" if (with_customer and with_date and valid_item) else "Needs Clarification",
            workflow_step=4 if (with_customer and with_date and valid_item) else 3,
            original_message="Test message",
            source_type="text",
        )
        db.add(ord_obj)
        db.flush()
        db.add(
            OrderItem(
                order_id=ord_obj.id,
                product_id=prod.id if valid_item else None,
                raw_product_name=prod.item_name if valid_item else "hex bolt M10",
                product_name=prod.item_name if valid_item else "hex bolt M10",
                sku=prod.sku if valid_item else None,
                quantity=50.0,
                unit="nos" if valid_item else "pkt",
                validation_status="Valid" if valid_item else "Needs Review",
                validation_message="Matched" if valid_item else "Missing length",
            )
        )
        db.commit()
        return ord_obj.id


def test_confirm_blocked_when_missing_customer_date_or_invalid_item():
    oid1 = _create_test_order("ORD-T701", with_customer=False, with_date=True, valid_item=True)
    oid2 = _create_test_order("ORD-T702", with_customer=True, with_date=False, valid_item=True)
    oid3 = _create_test_order("ORD-T703", with_customer=True, with_date=True, valid_item=False)
    try:
        r1 = client.post(f"/api/orders/{oid1}/confirm")
        assert r1.status_code == 400
        assert "customer" in r1.json()["detail"].lower()

        r2 = client.post(f"/api/orders/{oid2}/confirm")
        assert r2.status_code == 400
        assert "delivery date" in r2.json()["detail"].lower()

        r3 = client.post(f"/api/orders/{oid3}/confirm")
        assert r3.status_code == 400
        assert "catalog sku" in r3.json()["detail"].lower() or "invalid" in r3.json()["detail"].lower()
    finally:
        for oid in (oid1, oid2, oid3):
            _cleanup_order(oid)


def test_manual_confirm_and_confirmed_order_protection():
    oid = _create_test_order("ORD-T704", with_customer=True, with_date=True, valid_item=True)
    try:
        res = client.post(f"/api/orders/{oid}/confirm")
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["status"] == "Confirmed"
        assert data["workflow_step"] == 5

        # Confirmed orders must be protected from re-confirm, edit, clarify, follow-up, and delete
        assert client.post(f"/api/orders/{oid}/confirm").status_code == 400
        assert client.put(f"/api/orders/{oid}", json={"items": []}).status_code == 400
        assert client.post(f"/api/orders/{oid}/clarify", json={"message": "change"}).status_code == 400
        assert client.post(f"/api/orders/{oid}/follow-up", json={"message": "make 100"}).status_code == 400
        assert client.delete(f"/api/orders/{oid}").status_code == 400
    finally:
        _cleanup_order(oid)


def test_safe_draft_deletion():
    oid = _create_test_order("ORD-T705", with_customer=True, with_date=True, valid_item=True)
    res = client.delete(f"/api/orders/{oid}")
    assert res.status_code == 200
    assert res.json()["deleted"] is True
    assert client.get(f"/api/orders/{oid}").status_code == 404
    assert client.delete(f"/api/orders/{oid}").status_code == 404


def test_csv_and_excel_export_and_empty_handling():
    oid = _create_test_order("ORD-T706", with_customer=True, with_date=True, valid_item=True)
    try:
        assert client.post(f"/api/orders/{oid}/confirm").status_code == 200

        # CSV export for this confirmed order
        csv_res = client.get(f"/api/orders/export?format=csv&order_id={oid}")
        assert csv_res.status_code == 200
        assert "text/csv" in csv_res.headers["content-type"]
        rows = list(csv.reader(io.StringIO(csv_res.text)))
        assert len(rows) == 2  # header + 1 item
        assert rows[0][0] == "Order ID"
        assert rows[1][0] == "ORD-T706"
        assert rows[1][5] == "HB-MS-M10-40"

        # Excel export for this confirmed order
        xlsx_res = client.get(f"/api/orders/export?format=xlsx&order_id={oid}")
        assert xlsx_res.status_code == 200
        wb = openpyxl.load_workbook(io.BytesIO(xlsx_res.content))
        ws = wb.active
        assert ws.cell(row=1, column=1).value == "Order ID"
        assert ws.cell(row=2, column=1).value == "ORD-T706"
        assert ws.cell(row=2, column=6).value == "HB-MS-M10-40"

        # Empty filter graceful export (headers only)
        empty_res = client.get("/api/orders/export?format=csv&order_id=999999")
        assert empty_res.status_code == 200
        empty_rows = list(csv.reader(io.StringIO(empty_res.text)))
        assert len(empty_rows) == 1

        # Invalid format
        assert client.get("/api/orders/export?format=xml").status_code == 400
    finally:
        _cleanup_order(oid)
