"""Phase 8 edge-case verification tests (non-destructive to existing user/confirmed data)."""

from datetime import date
from pathlib import Path
import sys
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.database.session import SessionLocal
from backend.app.main import app
from backend.app.models.models import Customer, Order, OrderItem, OrderMessage, Product
from backend.app.services.gemini_service import AIServiceError


client = TestClient(app)


def _cleanup_order(order_id: int) -> None:
    with SessionLocal() as db:
        db.execute(delete(OrderMessage).where(OrderMessage.order_id == order_id))
        db.execute(delete(OrderItem).where(OrderItem.order_id == order_id))
        db.execute(delete(Order).where(Order.id == order_id))
        db.commit()


def test_edge_unknown_customer_unknown_product_and_missing_qty_unit():
    res = client.post(
        "/api/orders/validate",
        json={
            "customer_name": "Nonexistent Aerospace Corp",
            "delivery_date": None,
            "items": [
                {"product_name": "Quantum Flux Bolt M99", "quantity": None, "unit": None},
                {"product_name": "Hex Bolt M10 x 40 mm MS 4.6", "quantity": 10, "unit": "liters"},
            ],
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["customer_id"] is None
    assert data["is_ready"] is False
    assert data["items"][0]["validation_status"] == "Unknown Product"
    assert data["items"][1]["validation_status"] == "Invalid Unit"
    assert data["clarification_question"] is not None


def test_edge_duplicate_followup_ignored_without_mutation():
    with SessionLocal() as db:
        cust = db.scalar(select(Customer).where(Customer.customer_id == "C001"))
        prod = db.scalar(select(Product).where(Product.sku == "HB-MS-M10-40"))
        ord_obj = Order(
            order_number="ORD-E801",
            customer_id=cust.id,
            delivery_date=date(2026, 12, 24),
            status="Pending Review",
            workflow_step=4,
            original_message="50 nos Hex Bolt M10 x 40 mm MS 4.6",
            source_type="text",
        )
        db.add(ord_obj)
        db.flush()
        db.add(
            OrderItem(
                order_id=ord_obj.id,
                product_id=prod.id,
                raw_product_name=prod.item_name,
                product_name=prod.item_name,
                sku=prod.sku,
                quantity=50.0,
                unit="nos",
                validation_status="Valid",
                validation_message="Matched",
            )
        )
        db.add(
            OrderMessage(
                order_id=ord_obj.id,
                message="Add 20 nos Plain Washer M10 MS",
                message_type="follow_up",
                detected_intent="add_item",
            )
        )
        db.commit()
        oid = ord_obj.id

    try:
        # Repeat exact same follow-up message -> must be ignored without adding duplicate items
        res = client.post(
            f"/api/orders/{oid}/follow-up",
            json={"message": "Add 20 nos Plain Washer M10 MS"},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["detected_intent"] == "duplicate_ignored"
        assert data["changes"] == []
        assert len(data["order"]["items"]) == 1
        assert data["order"]["items"][0]["quantity"] == 50.0
    finally:
        _cleanup_order(oid)


def test_edge_gemini_503_429_does_not_save_partial_order():
    with SessionLocal() as db:
        before_orders = db.scalar(select(func.count(Order.id)))
        before_items = db.scalar(select(func.count(OrderItem.id)))

    with patch(
        "backend.app.api.routes.extract_order_with_gemini",
        side_effect=AIServiceError("503 UNAVAILABLE: transient spike"),
    ):
        res = client.post(
            "/api/orders/extract",
            json={"message": "50 nos Hex Bolt M10 x 40 mm MS 4.6", "source_type": "text"},
        )

    assert res.status_code == 503
    with SessionLocal() as db:
        after_orders = db.scalar(select(func.count(Order.id)))
        after_items = db.scalar(select(func.count(OrderItem.id)))
    assert after_orders == before_orders
    assert after_items == before_items


def test_edge_existing_confirmed_order_ord_1004_is_protected():
    with SessionLocal() as db:
        ord_1004 = db.scalar(select(Order).where(Order.order_number == "ORD-1004"))
        if ord_1004 is None:
            return
        assert ord_1004.status == "Confirmed"
        oid = ord_1004.id

    assert client.delete(f"/api/orders/{oid}").status_code == 400
    assert client.post(f"/api/orders/{oid}/follow-up", json={"message": "change qty"}).status_code == 400
    assert client.put(f"/api/orders/{oid}", json={"items": []}).status_code == 400
