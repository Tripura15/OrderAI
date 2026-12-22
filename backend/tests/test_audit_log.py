"""Comprehensive tests for the immutable Audit Log (Audit Trail) feature."""

from datetime import date
from pathlib import Path
import sys
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import delete, select

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.database.session import SessionLocal
from backend.app.main import app
from backend.app.models.models import (
    AuditLog,
    Customer,
    Order,
    OrderItem,
    OrderMessage,
    Product,
)


client = TestClient(app)


def _cleanup_test_order_and_audits(order_id: int) -> None:
    with SessionLocal() as db:
        db.execute(delete(AuditLog).where(AuditLog.order_id == order_id))
        db.execute(delete(OrderMessage).where(OrderMessage.order_id == order_id))
        db.execute(delete(OrderItem).where(OrderItem.order_id == order_id))
        db.execute(delete(Order).where(Order.id == order_id))
        db.commit()


def test_audit_log_creation_and_multiple_field_transitions():
    """Verify Order Created, Quantity 50 -> 20 -> 30, Unit, Date, Add/Remove, and Filtering."""
    with SessionLocal() as db:
        cust = db.scalar(select(Customer).where(Customer.customer_id == "C001"))
        p_bolt = db.scalar(select(Product).where(Product.sku == "HB-MS-M10-40"))
        p_washer = db.scalar(select(Product).where(Product.sku == "PW-MS-M10"))
        assert cust and p_bolt and p_washer

    mock_ai = {
        "customer_name": "Sri Balaji Engineering Works",
        "customer_id": "C001",
        "detected_language": "English",
        "delivery_date": "2026-12-25",
        "delivery_notes": "Initial note",
        "items": [
            {
                "product_name": "Hex Bolt M10 x 40 mm MS 4.6",
                "sku": "HB-MS-M10-40",
                "quantity": 50,
                "unit": "nos",
                "notes": None,
                "confidence": 0.99,
            }
        ],
        "missing_fields": [],
        "uncertain_fields": [],
    }

    with patch("backend.app.api.routes.extract_order_with_gemini", return_value=mock_ai):
        create_res = client.post(
            "/api/orders/extract",
            json={"message": "C001 50 nos HB-MS-M10-40 by 2026-12-25", "source_type": "text"},
        )
    assert create_res.status_code == 200, create_res.text
    order = create_res.json()["order"]
    oid = order["id"]
    onum = order["order_number"]

    try:
        # 1. Verify creation logs
        logs_res = client.get(f"/api/audit-logs?order_id={oid}")
        assert logs_res.status_code == 200
        logs = logs_res.json()
        action_types = [l["action_type"] for l in logs]
        assert "Order Created" in action_types
        assert "AI Extraction Completed" in action_types
        assert "Validation Completed" in action_types

        # 2. First manual edit: Quantity 50 -> 20, Unit nos -> box, Delivery Date 2026-12-25 -> 2026-12-26
        edit1 = client.put(
            f"/api/orders/{oid}",
            json={
                "customer_id": cust.id,
                "delivery_date": "2026-12-26",
                "delivery_notes": "Initial note",
                "items": [
                    {
                        "product_id": p_bolt.id,
                        "product_name": p_bolt.item_name,
                        "sku": p_bolt.sku,
                        "quantity": 20,
                        "unit": "box",
                    }
                ],
            },
        )
        assert edit1.status_code == 200, edit1.text

        # 3. Second manual edit: Quantity 20 -> 30, plus add Plain Washer M10 MS
        edit2 = client.put(
            f"/api/orders/{oid}",
            json={
                "customer_id": cust.id,
                "delivery_date": "2026-12-26",
                "delivery_notes": "Initial note",
                "items": [
                    {
                        "product_id": p_bolt.id,
                        "product_name": p_bolt.item_name,
                        "sku": p_bolt.sku,
                        "quantity": 30,
                        "unit": "box",
                    },
                    {
                        "product_id": p_washer.id,
                        "product_name": p_washer.item_name,
                        "sku": p_washer.sku,
                        "quantity": 10,
                        "unit": "nos",
                    },
                ],
            },
        )
        assert edit2.status_code == 200, edit2.text

        # 4. Third manual edit: Remove Plain Washer M10 MS
        edit3 = client.put(
            f"/api/orders/{oid}",
            json={
                "customer_id": cust.id,
                "delivery_date": "2026-12-26",
                "delivery_notes": "Initial note",
                "items": [
                    {
                        "product_id": p_bolt.id,
                        "product_name": p_bolt.item_name,
                        "sku": p_bolt.sku,
                        "quantity": 30,
                        "unit": "box",
                    }
                ],
            },
        )
        assert edit3.status_code == 200, edit3.text

        # Verify all audit records newest-first and filtered by order_number & order_id
        filtered_num_res = client.get(f"/api/audit-logs?order_id={onum}")
        assert filtered_num_res.status_code == 200
        assert any(l["order_number"] == onum for l in filtered_num_res.json())

        filtered_res = client.get(f"/api/audit-logs?order_id={oid}")
        assert filtered_res.status_code == 200
        all_logs = [l for l in filtered_res.json() if l["order_id"] == oid]

        qty_logs = [l for l in all_logs if l["action_type"] == "Quantity Updated"]
        assert len(qty_logs) == 2  # Both transitions preserved, no duplicates
        # Newest first: 20 -> 30, then 50 -> 20
        assert qty_logs[0]["old_value"] == "20" and qty_logs[0]["new_value"] == "30"
        assert qty_logs[1]["old_value"] == "50" and qty_logs[1]["new_value"] == "20"
        assert qty_logs[0]["changed_by"] == "User identity not available"
        assert qty_logs[0]["source"] == "Manual Edit"
        assert qty_logs[0]["created_at"]

        unit_logs = [l for l in all_logs if l["action_type"] == "Unit Updated"]
        assert len(unit_logs) == 1
        assert unit_logs[0]["old_value"] == "nos" and unit_logs[0]["new_value"] == "box"

        date_logs = [l for l in all_logs if l["action_type"] == "Delivery Date Updated"]
        assert len(date_logs) == 1
        assert date_logs[0]["old_value"] == "2026-12-25" and date_logs[0]["new_value"] == "2026-12-26"

        added_logs = [l for l in all_logs if l["action_type"] == "Product Added"]
        removed_logs = [l for l in all_logs if l["action_type"] == "Product Removed"]
        assert len(added_logs) == 1
        assert len(removed_logs) == 1
        assert removed_logs[0]["new_value"] == "Removed"

        # 5. Delete draft and verify audit history is preserved permanently
        del_res = client.delete(f"/api/orders/{oid}")
        assert del_res.status_code == 200

        after_del = client.get(f"/api/audit-logs?order_id={oid}").json()
        assert any(l["action_type"] == "Draft Deleted" for l in after_del)
        assert len(after_del) >= len(all_logs) + 1
    finally:
        _cleanup_test_order_and_audits(oid)


def test_audit_log_preserves_confirmed_order_ord_1004():
    with SessionLocal() as db:
        ord_1004 = db.scalar(select(Order).where(Order.order_number == "ORD-1004"))
        assert ord_1004 is not None
        assert ord_1004.status == "Confirmed"
        assert client.delete(f"/api/orders/{ord_1004.id}").status_code == 400
