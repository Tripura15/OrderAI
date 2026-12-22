"""Immutable Audit Trail service for OrderAI.

Records who changed what, when, previous value, new value, and change source.
Audit failures are isolated so they never corrupt or roll back order operations.
"""

from datetime import datetime, timezone
import logging
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.app.models.models import AuditLog, Order

logger = logging.getLogger(__name__)

USER_ACTOR = "User identity not available"
SYSTEM_ACTOR = "System"


def _fmt_val(val: Any) -> Optional[str]:
    if val is None:
        return None
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    return str(val)


def record_audit_event(
    db: Session,
    *,
    action_type: str,
    entity_type: str,
    description: str,
    source: str,
    changed_by: str = SYSTEM_ACTOR,
    order_id: Optional[int] = None,
    order_number: Optional[str] = None,
    field_name: Optional[str] = None,
    old_value: Any = None,
    new_value: Any = None,
    commit: bool = False,
) -> Optional[AuditLog]:
    """Append an immutable AuditLog entry safely without altering business state."""
    try:
        entry = AuditLog(
            order_id=order_id,
            order_number=order_number,
            action_type=action_type,
            entity_type=entity_type,
            field_name=field_name,
            old_value=_fmt_val(old_value),
            new_value=_fmt_val(new_value),
            changed_by=changed_by,
            source=source,
            description=description,
            created_at=datetime.now(timezone.utc),
        )
        db.add(entry)
        if commit:
            db.commit()
        return entry
    except Exception as exc:
        logger.warning("Audit log write skipped due to error: %s", exc)
        return None


def snapshot_order(order: Order) -> Dict[str, Any]:
    """Capture a lightweight before-state snapshot of an order and its line items."""
    customer_label = (
        f"{order.customer.customer_id} — {order.customer.company}"
        if order.customer
        else (order.customer_name_raw or "Unidentified")
    )
    return {
        "order_id": order.id,
        "order_number": order.order_number,
        "customer_label": customer_label,
        "delivery_date": order.delivery_date.isoformat() if order.delivery_date else None,
        "delivery_notes": order.delivery_notes,
        "items": [
            {
                "product_name": it.product_name,
                "sku": it.sku,
                "quantity": it.quantity,
                "unit": it.unit,
            }
            for it in order.items
        ],
    }


def log_order_diff(
    db: Session,
    before: Dict[str, Any],
    after_order: Order,
    *,
    source: str,
    changed_by: str,
) -> None:
    """Compare before-snapshot with updated Order and record only actual field changes."""
    oid = after_order.id
    onum = after_order.order_number

    after_customer = (
        f"{after_order.customer.customer_id} — {after_order.customer.company}"
        if after_order.customer
        else (after_order.customer_name_raw or "Unidentified")
    )
    if before["customer_label"] != after_customer:
        record_audit_event(
            db,
            order_id=oid,
            order_number=onum,
            action_type="Customer Updated",
            entity_type="Order",
            field_name="Customer",
            old_value=before["customer_label"],
            new_value=after_customer,
            changed_by=changed_by,
            source=source,
            description=f"Customer changed from '{before['customer_label']}' to '{after_customer}'.",
        )

    after_date = (
        after_order.delivery_date.isoformat() if after_order.delivery_date else None
    )
    if before["delivery_date"] != after_date:
        record_audit_event(
            db,
            order_id=oid,
            order_number=onum,
            action_type="Delivery Date Updated",
            entity_type="Order",
            field_name="Delivery Date",
            old_value=before["delivery_date"] or "Not set",
            new_value=after_date or "Not set",
            changed_by=changed_by,
            source=source,
            description=f"Delivery date changed from '{before['delivery_date'] or 'Not set'}' to '{after_date or 'Not set'}'.",
        )

    if (before["delivery_notes"] or "") != (after_order.delivery_notes or ""):
        record_audit_event(
            db,
            order_id=oid,
            order_number=onum,
            action_type="Delivery Notes Updated",
            entity_type="Order",
            field_name="Delivery Notes",
            old_value=before["delivery_notes"] or "None",
            new_value=after_order.delivery_notes or "None",
            changed_by=changed_by,
            source=source,
            description="Delivery notes updated.",
        )

    old_items: List[Dict[str, Any]] = before["items"]
    new_items = [
        {
            "product_name": it.product_name,
            "sku": it.sku,
            "quantity": it.quantity,
            "unit": it.unit,
        }
        for it in after_order.items
    ]

    # Pair items by index up to min length, then handle additions/removals
    paired = min(len(old_items), len(new_items))
    for i in range(paired):
        o_it = old_items[i]
        n_it = new_items[i]
        item_label = n_it["product_name"] or o_it["product_name"]

        if (o_it["sku"] != n_it["sku"]) or (o_it["product_name"] != n_it["product_name"]):
            record_audit_event(
                db,
                order_id=oid,
                order_number=onum,
                action_type="Product/SKU Updated",
                entity_type="OrderItem",
                field_name="Product / SKU",
                old_value=f"{o_it['product_name']} ({o_it['sku'] or 'Unresolved'})",
                new_value=f"{n_it['product_name']} ({n_it['sku'] or 'Unresolved'})",
                changed_by=changed_by,
                source=source,
                description=f"Product/SKU updated for line item #{i + 1}.",
            )

        if _fmt_val(o_it["quantity"]) != _fmt_val(n_it["quantity"]):
            record_audit_event(
                db,
                order_id=oid,
                order_number=onum,
                action_type="Quantity Updated",
                entity_type="OrderItem",
                field_name=f"Quantity ({item_label})",
                old_value=o_it["quantity"],
                new_value=n_it["quantity"],
                changed_by=changed_by,
                source=source,
                description=f"Quantity changed for '{item_label}' from {_fmt_val(o_it['quantity'])} to {_fmt_val(n_it['quantity'])}.",
            )

        if (o_it["unit"] or "") != (n_it["unit"] or ""):
            record_audit_event(
                db,
                order_id=oid,
                order_number=onum,
                action_type="Unit Updated",
                entity_type="OrderItem",
                field_name=f"Unit ({item_label})",
                old_value=o_it["unit"] or "None",
                new_value=n_it["unit"] or "None",
                changed_by=changed_by,
                source=source,
                description=f"Unit changed for '{item_label}' from '{o_it['unit'] or 'None'}' to '{n_it['unit'] or 'None'}'.",
            )

    for j in range(paired, len(new_items)):
        n_it = new_items[j]
        record_audit_event(
            db,
            order_id=oid,
            order_number=onum,
            action_type="Product Added",
            entity_type="OrderItem",
            field_name="Line Item",
            old_value=None,
            new_value=f"{n_it['product_name']} ({n_it['sku'] or 'Unresolved'}) — {_fmt_val(n_it['quantity'])} {n_it['unit'] or ''}".strip(),
            changed_by=changed_by,
            source=source,
            description=f"Added product '{n_it['product_name']}'.",
        )

    for k in range(paired, len(old_items)):
        o_it = old_items[k]
        record_audit_event(
            db,
            order_id=oid,
            order_number=onum,
            action_type="Product Removed",
            entity_type="OrderItem",
            field_name="Line Item",
            old_value=f"{o_it['product_name']} ({o_it['sku'] or 'Unresolved'}) — {_fmt_val(o_it['quantity'])} {o_it['unit'] or ''}".strip(),
            new_value="Removed",
            changed_by=changed_by,
            source=source,
            description=f"Removed product '{o_it['product_name']}'.",
        )
