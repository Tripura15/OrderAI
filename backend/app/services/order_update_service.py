"""Deterministic application of clarification replies and follow-up messages."""

from datetime import date, datetime, timezone
import json
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.models import Customer, Order, OrderItem, OrderMessage, Product
from backend.app.services.audit_service import (
    SYSTEM_ACTOR,
    USER_ACTOR,
    log_order_diff,
    record_audit_event,
    snapshot_order,
)
from backend.app.services.catalog_validator import (
    build_clarification_question,
    match_customer,
    validate_item,
)
from backend.app.services.gemini_service import parse_follow_up_with_gemini


def _parse_iso_date(val: Optional[str]) -> Optional[date]:
    if not val:
        return None
    try:
        return date.fromisoformat(str(val).strip()[:10])
    except ValueError:
        return None


def _build_order_context(order: Order) -> Dict[str, Any]:
    return {
        "order_number": order.order_number,
        "customer_name": order.customer.company
        if order.customer
        else order.customer_name_raw,
        "customer_code": order.customer.customer_id if order.customer else None,
        "delivery_date": order.delivery_date.isoformat() if order.delivery_date else None,
        "delivery_notes": order.delivery_notes,
        "clarification_question": order.clarification_question,
        "items": [
            {
                "index": idx,
                "product_name": it.product_name,
                "raw_product_name": it.raw_product_name,
                "sku": it.sku,
                "quantity": it.quantity,
                "unit": it.unit,
                "validation_status": it.validation_status,
            }
            for idx, it in enumerate(order.items)
        ],
    }


def apply_order_message_update(
    db: Session,
    order: Order,
    message_text: str,
    is_clarification_reply: bool,
) -> Tuple[Dict[int, List[Dict[str, Any]]], List[Dict[str, str]], str]:
    """Process a clarification reply or follow-up message on an existing draft order.

    Returns (candidates_by_item_id, change_details, detected_intent).
    """
    products = list(db.scalars(select(Product)).all())
    customers = list(db.scalars(select(Customer)).all())
    customer_companies = [c.company for c in customers]

    # Guard against accidental duplicate follow-up submission (exact same message repeated)
    last_customer_msg = next(
        (
            m
            for m in reversed(order.messages)
            if m.message_type in ("customer", "follow_up")
        ),
        None,
    )
    if (
        not is_clarification_reply
        and last_customer_msg is not None
        and last_customer_msg.message.strip().lower() == message_text.strip().lower()
    ):
        db.add(
            OrderMessage(
                order_id=order.id,
                message=message_text,
                message_type="follow_up",
                detected_intent="duplicate_ignored",
                changes_summary="Duplicate follow-up ignored; no changes applied.",
                change_details=json.dumps([]),
            )
        )
        db.commit()
        return {}, [], "duplicate_ignored"

    before_snap = snapshot_order(order)
    order_ctx = _build_order_context(order)
    parsed = parse_follow_up_with_gemini(
        follow_up_text=message_text,
        order_context=order_ctx,
        customer_companies=customer_companies,
        is_clarification_reply=is_clarification_reply,
    )

    detected_intent = parsed.get("detected_intent") or (
        "clarification_reply" if is_clarification_reply else "multiple_updates"
    )
    detected_lang = parsed.get("detected_language") or "English"

    # Handle conflicting or ambiguous follow-up without mutating order items
    if parsed.get("is_conflicting") or parsed.get("is_ambiguous"):
        reason = (
            parsed.get("conflict_or_ambiguity_reason")
            or "Your instruction was ambiguous or conflicting. Please clarify which item or value to keep."
        )
        detected_intent = (
            "conflicting" if parsed.get("is_conflicting") else "ambiguous"
        )
        order.clarification_question = reason
        order.status = "Needs Clarification"
        order.workflow_step = 3
        order.updated_at = datetime.now(timezone.utc)

        db.add(
            OrderMessage(
                order_id=order.id,
                message=message_text,
                message_type="follow_up" if not is_clarification_reply else "customer",
                detected_intent=detected_intent,
                changes_summary="No changes applied (clarification requested).",
                change_details=json.dumps([]),
            )
        )
        db.add(
            OrderMessage(
                order_id=order.id,
                message=reason,
                message_type="clarification",
                detected_intent="clarification_requested",
            )
        )
        db.commit()
        return {}, [], detected_intent

    changes: List[Dict[str, str]] = []

    # 1. Customer update
    if parsed.get("customer_id") or parsed.get("customer_name"):
        new_cust = match_customer(
            db, parsed.get("customer_name"), parsed.get("customer_id")
        )
        old_cust_label = (
            order.customer.company
            if order.customer
            else (order.customer_name_raw or "Unidentified")
        )
        if new_cust and new_cust.id != order.customer_id:
            order.customer_id = new_cust.id
            order.customer_name_raw = None
            changes.append(
                {
                    "field": "Customer",
                    "before": old_cust_label,
                    "after": f"{new_cust.customer_id} — {new_cust.company}",
                }
            )
        elif not new_cust and parsed.get("customer_name"):
            new_raw = parsed["customer_name"].strip()
            if new_raw != old_cust_label:
                order.customer_id = None
                order.customer_name_raw = new_raw
                changes.append(
                    {
                        "field": "Customer (Unregistered)",
                        "before": old_cust_label,
                        "after": new_raw,
                    }
                )

    # 2. Delivery date update
    if parsed.get("delivery_date"):
        new_date = _parse_iso_date(parsed.get("delivery_date"))
        if new_date and new_date != order.delivery_date:
            changes.append(
                {
                    "field": "Delivery Date",
                    "before": order.delivery_date.isoformat()
                    if order.delivery_date
                    else "Not set",
                    "after": new_date.isoformat(),
                }
            )
            order.delivery_date = new_date

    # 3. Delivery notes update
    if parsed.get("delivery_notes"):
        new_notes = parsed["delivery_notes"].strip()
        if new_notes and new_notes != (order.delivery_notes or ""):
            changes.append(
                {
                    "field": "Delivery Notes",
                    "before": order.delivery_notes or "None",
                    "after": new_notes,
                }
            )
            order.delivery_notes = new_notes

    # 4. Line item operations (update / add / remove)
    working_items: List[Dict[str, Any]] = [
        {
            "product_name": it.raw_product_name or it.product_name,
            "resolved_name": it.product_name,
            "sku": it.sku,
            "quantity": it.quantity,
            "unit": it.unit,
            "notes": it.notes,
            "confidence": it.confidence,
        }
        for it in order.items
    ]

    indices_to_remove: List[int] = []
    for op in parsed.get("item_operations", []):
        action = (op.get("action") or "").lower()
        idx = op.get("target_item_index")

        if action == "remove":
            if idx is not None and 0 <= idx < len(working_items):
                removed = working_items[idx]
                indices_to_remove.append(idx)
                changes.append(
                    {
                        "field": f"Removed Item",
                        "before": f"{removed['resolved_name']} ({removed['quantity']} {removed['unit'] or ''})".strip(),
                        "after": "Removed",
                    }
                )
        elif action == "update":
            if idx is not None and 0 <= idx < len(working_items):
                target = working_items[idx]
                if op.get("product_name") and op["product_name"] != target["product_name"]:
                    changes.append(
                        {
                            "field": f"Product ({target['resolved_name']})",
                            "before": target["product_name"],
                            "after": op["product_name"],
                        }
                    )
                    target["product_name"] = op["product_name"]
                    target["sku"] = op.get("sku")
                if op.get("quantity") is not None and op["quantity"] != target["quantity"]:
                    changes.append(
                        {
                            "field": f"Quantity ({target['product_name']})",
                            "before": str(target["quantity"] if target["quantity"] is not None else "None"),
                            "after": str(op["quantity"]),
                        }
                    )
                    target["quantity"] = op["quantity"]
                if op.get("unit") and op["unit"] != target["unit"]:
                    changes.append(
                        {
                            "field": f"Unit ({target['product_name']})",
                            "before": target["unit"] or "None",
                            "after": op["unit"],
                        }
                    )
                    target["unit"] = op["unit"]
                if op.get("notes") is not None:
                    target["notes"] = op["notes"]
        elif action == "add":
            new_name = (op.get("product_name") or "").strip()
            if new_name:
                working_items.append(
                    {
                        "product_name": new_name,
                        "resolved_name": new_name,
                        "sku": op.get("sku"),
                        "quantity": op.get("quantity"),
                        "unit": op.get("unit"),
                        "notes": op.get("notes"),
                        "confidence": 0.9,
                    }
                )
                changes.append(
                    {
                        "field": "Added Item",
                        "before": "None",
                        "after": f"{new_name} ({op.get('quantity') or '?'} {op.get('unit') or ''})".strip(),
                    }
                )

    for idx in sorted(set(indices_to_remove), reverse=True):
        working_items.pop(idx)

    # Re-validate all items deterministically against the 84-SKU catalog
    validated_items = [validate_item(it, products) for it in working_items]

    order.items.clear()
    db.flush()

    candidates_by_item_id: Dict[int, List[Dict[str, Any]]] = {}
    for v_item in validated_items:
        qty = v_item["quantity"]
        if qty is not None and qty <= 0:
            qty = None
        orm_item = OrderItem(
            order_id=order.id,
            product_id=v_item["product_id"],
            raw_product_name=v_item["raw_product_name"] or v_item["product_name"],
            product_name=v_item["product_name"],
            sku=v_item["sku"],
            quantity=qty,
            unit=v_item["unit"],
            notes=v_item["notes"],
            validation_status=v_item["validation_status"],
            validation_message=v_item["validation_message"],
            confidence=v_item["confidence"],
        )
        db.add(orm_item)
        db.flush()
        candidates_by_item_id[orm_item.id] = v_item["candidates"]

    matched_customer = (
        db.scalar(select(Customer).where(Customer.id == order.customer_id))
        if order.customer_id
        else None
    )
    clarification_q = build_clarification_question(
        customer=matched_customer,
        customer_name_raw=order.customer_name_raw,
        delivery_date=order.delivery_date.isoformat() if order.delivery_date else None,
        validated_items=validated_items,
        detected_language=(
            matched_customer.preferred_language if matched_customer else detected_lang
        ),
    )
    order.clarification_question = clarification_q

    has_item_issues = any(
        it["validation_status"] != "Valid" for it in validated_items
    )
    if not validated_items or clarification_q or has_item_issues:
        order.status = "Needs Clarification"
        order.workflow_step = 3
    else:
        order.status = "Pending Review"
        order.workflow_step = 4

    order.updated_at = datetime.now(timezone.utc)

    summary = (
        "; ".join(f"{c['field']}: {c['before']} -> {c['after']}" for c in changes)
        if changes
        else "Re-validated order."
    )
    db.add(
        OrderMessage(
            order_id=order.id,
            message=message_text,
            message_type="customer" if is_clarification_reply else "follow_up",
            detected_intent=detected_intent,
            changes_summary=summary,
            change_details=json.dumps(changes),
        )
    )
    if clarification_q:
        db.add(
            OrderMessage(
                order_id=order.id,
                message=clarification_q,
                message_type="clarification",
                detected_intent="clarification_requested",
            )
        )

    src_label = "Clarification" if is_clarification_reply else "Follow-up"
    record_audit_event(
        db,
        order_id=order.id,
        order_number=order.order_number,
        action_type=(
            "Clarification Received"
            if is_clarification_reply
            else "Follow-up Processed"
        ),
        entity_type="Order",
        field_name="message",
        new_value=message_text,
        changed_by=USER_ACTOR,
        source=src_label,
        description=f"{src_label} processed (intent: {detected_intent}).",
    )
    db.flush()
    db.refresh(order, attribute_names=["items", "customer"])
    log_order_diff(
        db,
        before_snap,
        order,
        source=src_label,
        changed_by=USER_ACTOR,
    )
    if clarification_q:
        record_audit_event(
            db,
            order_id=order.id,
            order_number=order.order_number,
            action_type="Clarification Requested",
            entity_type="Order",
            field_name="clarification_question",
            new_value=clarification_q,
            changed_by=SYSTEM_ACTOR,
            source="Clarification",
            description="Generated follow-up clarification question.",
        )

    db.commit()
    return candidates_by_item_id, changes, detected_intent
