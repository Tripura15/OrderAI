"""Phase 6 integration tests covering clarification, follow-up, conflicts, and persistence."""

from pathlib import Path
import sys

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import delete

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.database.session import SessionLocal
from backend.app.main import app
from backend.app.models.models import Order, OrderItem, OrderMessage


client = TestClient(app)


@pytest.fixture(scope="module")
def draft_order_id():
    """Create a real draft order via /api/orders/extract and clean up after module."""
    res = client.post(
        "/api/orders/extract",
        json={
            "message": "bhai 50 nos hex bolt M10, 20 nos washer, kal tak bhej dena",
            "source_type": "text",
        },
    )
    assert res.status_code == 200, res.text
    order_id = res.json()["order"]["id"]
    yield order_id
    with SessionLocal() as db:
        db.execute(delete(OrderMessage).where(OrderMessage.order_id == order_id))
        db.execute(delete(OrderItem).where(OrderItem.order_id == order_id))
        db.execute(delete(Order).where(Order.id == order_id))
        db.commit()


def test_01_02_missing_length_and_washer_size_clarification(draft_order_id):
    # Initially both items need review (missing bolt length & washer size)
    initial = client.get(f"/api/orders/{draft_order_id}").json()
    assert initial["status"] == "Needs Clarification"
    assert len(initial["items"]) == 2
    assert all(it["validation_status"] == "Needs Review" for it in initial["items"])

    # Customer clarifies customer name, bolt length (40mm MS 4.6), and washer size (M10 MS)
    res = client.post(
        f"/api/orders/{draft_order_id}/clarify",
        json={
            "message": "Sri Balaji Engineering Works. Hex Bolt M10 x 40 mm MS 4.6 and Plain Washer M10 MS."
        },
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["order"]["id"] == draft_order_id  # Same order updated, no new order
    assert data["order"]["customer_code"] == "C001"
    skus = {it["sku"] for it in data["order"]["items"]}
    assert "HB-MS-M10-40" in skus
    assert "PW-MS-M10" in skus
    assert data["order"]["status"] == "Pending Review"


def test_03_quantity_update(draft_order_id):
    res = client.post(
        f"/api/orders/{draft_order_id}/follow-up",
        json={"message": "Make hex bolts 100 instead of 50."},
    )
    assert res.status_code == 200, res.text
    data = res.json()
    bolt = next(it for it in data["order"]["items"] if it["sku"] == "HB-MS-M10-40")
    assert bolt["quantity"] == 100.0
    assert any(c["before"] == "50.0" and c["after"] == "100.0" for c in data["changes"])


def test_04_add_product(draft_order_id):
    res = client.post(
        f"/api/orders/{draft_order_id}/follow-up",
        json={"message": "Add 30 nos Hex Nut M10 MS."},
    )
    assert res.status_code == 200, res.text
    skus = {it["sku"] for it in res.json()["order"]["items"]}
    assert "HN-MS-M10" in skus


def test_05_remove_product(draft_order_id):
    res = client.post(
        f"/api/orders/{draft_order_id}/follow-up",
        json={"message": "Remove the washers."},
    )
    assert res.status_code == 200, res.text
    skus = {it["sku"] for it in res.json()["order"]["items"]}
    assert "PW-MS-M10" not in skus


def test_06_delivery_date_update(draft_order_id):
    res = client.post(
        f"/api/orders/{draft_order_id}/follow-up",
        json={"message": "Change delivery date to Friday."},
    )
    assert res.status_code == 200, res.text
    assert res.json()["order"]["delivery_date"] == "2026-12-25"


def test_07_telugu_english_followup(draft_order_id):
    res = client.post(
        f"/api/orders/{draft_order_id}/follow-up",
        json={"message": "Hex nut quantity 30 nunchi 60 cheyyi."},
    )
    assert res.status_code == 200, res.text
    nut = next(it for it in res.json()["order"]["items"] if it["sku"] == "HN-MS-M10")
    assert nut["quantity"] == 60.0


def test_08_ambiguous_followup(draft_order_id):
    res = client.post(
        f"/api/orders/{draft_order_id}/follow-up",
        json={"message": "Change quantity to 200."},
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["detected_intent"] == "ambiguous"
    assert data["order"]["status"] == "Needs Clarification"


def test_09_conflicting_followup(draft_order_id):
    res = client.post(
        f"/api/orders/{draft_order_id}/follow-up",
        json={"message": "Make hex bolts 150 and also make hex bolts 25."},
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["detected_intent"] == "conflicting"
    assert data["order"]["status"] == "Needs Clarification"


def test_10_unknown_product_followup(draft_order_id):
    res = client.post(
        f"/api/orders/{draft_order_id}/follow-up",
        json={"message": "Add 10 nos Titanium Plasma Bolt M99."},
    )
    assert res.status_code == 200, res.text
    statuses = [it["validation_status"] for it in res.json()["order"]["items"]]
    assert "Unknown Product" in statuses


def test_11_wrong_order_identification():
    res = client.post(
        "/api/orders/999999/follow-up",
        json={"message": "Make bolts 100"},
    )
    assert res.status_code == 404


def test_12_cannot_modify_confirmed_order(draft_order_id):
    with SessionLocal() as db:
        ord_obj = db.get(Order, draft_order_id)
        ord_obj.status = "Confirmed"
        db.commit()

    res = client.post(
        f"/api/orders/{draft_order_id}/follow-up",
        json={"message": "Make bolts 999"},
    )
    assert res.status_code == 400


def test_13_database_persistence_messages_and_changes(draft_order_id):
    msgs = client.get(f"/api/orders/{draft_order_id}/messages")
    chgs = client.get(f"/api/orders/{draft_order_id}/changes")
    assert msgs.status_code == 200
    assert chgs.status_code == 200
    assert len(msgs.json()) >= 6
    assert len(chgs.json()) >= 4

