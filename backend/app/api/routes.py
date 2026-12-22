import csv
from datetime import date, datetime, timezone
import io
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
import openpyxl
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from backend.app.core.config import settings
from backend.app.database.session import get_db
from backend.app.models.models import AuditLog, Customer, Order, OrderItem, OrderMessage, Product
from backend.app.schemas.schemas import (
    AuditLogOut,
    CustomerOut,
    DashboardStatsOut,
    ExtractOrderRequest,
    ExtractionResponseOut,
    FollowUpMessageRequest,
    OrderChangeEntryOut,
    OrderDetailOut,
    OrderMessageOut,
    OrderSummaryOut,
    OrderUpdateResponseOut,
    ProductOut,
    StatusDistributionOut,
    UpdateOrderRequest,
    ValidateOrderRequest,
)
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
    normalize_unit,
    validate_item,
)
from backend.app.services.document_service import (
    DocumentValidationError,
    OcrServiceError,
    UPLOAD_DIR,
    extract_document_text,
    save_upload,
)
from backend.app.services.gemini_service import (
    AIServiceError,
    extract_order_with_gemini,
)
from backend.app.services.order_update_service import apply_order_message_update


router = APIRouter(prefix="/api", tags=["OrderAI"])


def _serialize_product(p: Product) -> ProductOut:
    return ProductOut(
        id=p.id,
        sku=p.sku,
        item_name=p.item_name,
        category=p.category,
        material=p.material,
        grade=p.grade,
        finish=p.finish,
        size=p.size,
        length_mm=p.length_mm,
        standard=p.standard,
        valid_units=p.valid_units,
        valid_units_list=p.get_valid_units(),
        pieces_per_box_or_pkt=p.pieces_per_box_or_pkt,
        common_nicknames=p.common_nicknames,
        nicknames_list=p.get_nicknames(),
    )


def _order_customer_name(o: Order) -> str:
    if o.customer:
        return o.customer.company
    return o.customer_name_raw or "Unidentified Customer"


def _serialize_order_summary(o: Order) -> OrderSummaryOut:
    return OrderSummaryOut(
        id=o.id,
        order_number=o.order_number,
        customer_name=_order_customer_name(o),
        customer_code=o.customer.customer_id if o.customer else None,
        delivery_date=o.delivery_date,
        status=o.status,
        workflow_step=o.workflow_step,
        items_count=len(o.items),
        created_at=o.created_at,
        updated_at=o.updated_at,
    )


def _serialize_order_detail(o: Order) -> OrderDetailOut:
    return OrderDetailOut(
        id=o.id,
        order_number=o.order_number,
        customer_id=o.customer_id,
        customer_code=o.customer.customer_id if o.customer else None,
        customer_name=_order_customer_name(o),
        delivery_date=o.delivery_date,
        delivery_notes=o.delivery_notes,
        status=o.status,
        workflow_step=o.workflow_step,
        original_message=o.original_message,
        source_type=o.source_type,
        source_file_path=o.source_file_path,
        clarification_question=o.clarification_question,
        created_at=o.created_at,
        updated_at=o.updated_at,
        items=o.items,
        messages=o.messages,
    )


def _generate_order_number(db: Session) -> str:
    max_id = db.scalar(select(func.max(Order.id))) or 0
    return f"ORD-{1001 + max_id}"


def _parse_iso_date(val: Optional[str]) -> Optional[date]:
    if not val:
        return None
    try:
        return date.fromisoformat(str(val).strip()[:10])
    except ValueError:
        return None


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    products_count = db.scalar(select(func.count(Product.id))) or 0
    customers_count = db.scalar(select(func.count(Customer.id))) or 0
    orders_count = db.scalar(select(func.count(Order.id))) or 0
    return {
        "status": "ok",
        "database": "connected",
        "products_count": products_count,
        "customers_count": customers_count,
        "orders_count": orders_count,
        "reference_date": settings.reference_date,
    }


@router.get("/settings")
def get_public_settings():
    return {
        "reference_date": settings.reference_date,
        "gemini_configured": bool(
            settings.gemini_api_key
            and settings.gemini_api_key != "your_gemini_api_key_here"
        ),
        "gemini_model": settings.gemini_model,
        "max_upload_size_mb": settings.max_upload_size_mb,
        "database_type": "SQLite",
    }


@router.get("/uploads/{filename}")
def get_uploaded_file(filename: str):
    safe_path = (UPLOAD_DIR / Path(filename).name).resolve()
    if not safe_path.exists() or safe_path.parent != UPLOAD_DIR.resolve():
        raise HTTPException(status_code=404, detail="Uploaded file not found.")
    return FileResponse(safe_path)


@router.get("/products", response_model=List[ProductOut])
def list_products(
    search: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    material: Optional[str] = Query(default=None),
    size: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    stmt = select(Product)
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Product.sku.ilike(term),
                Product.item_name.ilike(term),
                Product.category.ilike(term),
                Product.common_nicknames.ilike(term),
                Product.size.ilike(term),
            )
        )
    if category and category.lower() != "all":
        stmt = stmt.where(Product.category == category)
    if material and material.lower() != "all":
        stmt = stmt.where(Product.material == material)
    if size and size.lower() != "all":
        stmt = stmt.where(Product.size == size)

    stmt = stmt.order_by(Product.id.asc())
    products = db.scalars(stmt).all()
    return [_serialize_product(p) for p in products]


@router.get("/customers", response_model=List[CustomerOut])
def list_customers(
    search: Optional[str] = Query(default=None),
    city: Optional[str] = Query(default=None),
    preferred_language: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    stmt = select(Customer)
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Customer.customer_id.ilike(term),
                Customer.company.ilike(term),
                Customer.contact_person.ilike(term),
                Customer.city.ilike(term),
            )
        )
    if city and city.lower() != "all":
        stmt = stmt.where(Customer.city == city)
    if preferred_language and preferred_language.lower() != "all":
        stmt = stmt.where(Customer.preferred_language == preferred_language)

    stmt = stmt.order_by(Customer.customer_id.asc())
    return list(db.scalars(stmt).all())


@router.get("/orders", response_model=List[OrderSummaryOut])
def list_orders(
    status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Order)
        .options(selectinload(Order.customer), selectinload(Order.items))
        .order_by(Order.updated_at.desc(), Order.id.desc())
    )
    if status and status.lower() != "all":
        stmt = stmt.where(Order.status == status)

    orders = list(db.scalars(stmt).all())
    if search:
        term = search.strip().lower()
        orders = [
            o
            for o in orders
            if term in o.order_number.lower()
            or term in _order_customer_name(o).lower()
            or term in o.original_message.lower()
        ]
    return [_serialize_order_summary(o) for o in orders]


@router.get("/orders/export")
def export_orders(
    format: str = Query(default="csv"),
    status: Optional[str] = Query(default=None),
    order_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
):
    """Export saved orders and line items from SQLite as CSV or Excel (.xlsx)."""
    fmt = format.strip().lower()
    if fmt not in ("csv", "xlsx"):
        raise HTTPException(
            status_code=400, detail="Unsupported export format. Use 'csv' or 'xlsx'."
        )

    stmt = (
        select(Order)
        .options(selectinload(Order.customer), selectinload(Order.items))
        .order_by(Order.id.desc())
    )
    if order_id is not None:
        stmt = stmt.where(Order.id == order_id)
    if status and status.lower() != "all":
        stmt = stmt.where(Order.status == status)

    orders = list(db.scalars(stmt).all())

    headers = [
        "Order ID",
        "Customer ID",
        "Customer Name",
        "Delivery Date",
        "Order Status",
        "SKU",
        "Product Name",
        "Quantity",
        "Unit",
        "Validation Status",
        "Delivery Notes",
        "Created At",
    ]

    rows: List[List[Any]] = []
    for o in orders:
        cust_code = o.customer.customer_id if o.customer else ""
        cust_name = _order_customer_name(o)
        deliv_date = o.delivery_date.isoformat() if o.delivery_date else ""
        created = o.created_at.isoformat() if o.created_at else ""
        notes = o.delivery_notes or ""

        if not o.items:
            rows.append(
                [
                    o.order_number,
                    cust_code,
                    cust_name,
                    deliv_date,
                    o.status,
                    "",
                    "",
                    "",
                    "",
                    "",
                    notes,
                    created,
                ]
            )
        else:
            for it in o.items:
                rows.append(
                    [
                        o.order_number,
                        cust_code,
                        cust_name,
                        deliv_date,
                        o.status,
                        it.sku or "",
                        it.product_name,
                        it.quantity if it.quantity is not None else "",
                        it.unit or "",
                        it.validation_status,
                        notes,
                        created,
                    ]
                )

    if fmt == "csv":
        record_audit_event(
            db,
            order_id=order_id,
            action_type="Orders Exported",
            entity_type="Export",
            field_name="format",
            new_value="CSV",
            changed_by=USER_ACTOR,
            source="Manual Edit",
            description=f"Exported {len(rows)} line item(s) to CSV (status filter: {status or 'All'}).",
            commit=True,
        )
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(headers)
        writer.writerows(rows)
        buf.seek(0)
        return StreamingResponse(
            iter([buf.getvalue()]),
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="orderai_orders.csv"'
            },
        )

    record_audit_event(
        db,
        order_id=order_id,
        action_type="Orders Exported",
        entity_type="Export",
        field_name="format",
        new_value="XLSX",
        changed_by=USER_ACTOR,
        source="Manual Edit",
        description=f"Exported {len(rows)} line item(s) to Excel (status filter: {status or 'All'}).",
        commit=True,
    )
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Orders"
    ws.append(headers)
    for r in rows:
        ws.append(r)
    out = io.BytesIO()
    wb.save(out)
    out.seek(0)
    return StreamingResponse(
        out,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": 'attachment; filename="orderai_orders.xlsx"'
        },
    )


@router.get("/orders/{order_id}", response_model=OrderDetailOut)
def get_order(order_id: int, db: Session = Depends(get_db)):
    stmt = (
        select(Order)
        .options(
            selectinload(Order.customer),
            selectinload(Order.items),
            selectinload(Order.messages),
        )
        .where(Order.id == order_id)
    )
    order = db.scalar(stmt)
    if not order:
        raise HTTPException(status_code=404, detail=f"Order {order_id} not found.")
    return _serialize_order_detail(order)


@router.post("/orders/upload")
async def upload_order_document(
    file: UploadFile = File(...), db: Session = Depends(get_db)
):
    """Upload JPG/JPEG/PNG/PDF, run OCR or PDF extraction, and return text + uncertainty."""
    content = await file.read()
    try:
        dest_path, ext = save_upload(file.filename or "", content)
        doc_result = extract_document_text(dest_path, ext, content)
    except DocumentValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except OcrServiceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    record_audit_event(
        db,
        action_type="Document Uploaded",
        entity_type="Document",
        field_name="source_file",
        new_value=file.filename or dest_path.name,
        changed_by=USER_ACTOR,
        source="Manual Edit",
        description=f"Uploaded {'PDF' if ext == '.pdf' else 'image'} '{file.filename}' ({doc_result.get('extraction_method')}).",
        commit=True,
    )

    return {
        "filename": dest_path.name,
        "original_filename": file.filename,
        "source_type": "pdf" if ext == ".pdf" else "image",
        "file_url": f"/api/uploads/{dest_path.name}",
        **doc_result,
    }


@router.post("/orders/extract", response_model=ExtractionResponseOut)
def extract_and_create_draft(
    payload: ExtractOrderRequest, db: Session = Depends(get_db)
):
    """Extract structured order from text via Gemini, validate against catalog, save draft."""
    message_text = payload.message.strip()
    if not message_text:
        raise HTTPException(status_code=400, detail="Customer message cannot be empty.")

    products = list(db.scalars(select(Product)).all())
    customers = list(db.scalars(select(Customer)).all())

    customer_companies = [c.company for c in customers]
    catalog_categories = sorted({p.category for p in products})
    nicknames_hint = sorted(
        {n for p in products for n in p.get_nicknames()}
    )

    try:
        ai_data = extract_order_with_gemini(
            message_text=message_text,
            customer_companies=customer_companies,
            catalog_categories=catalog_categories,
            nicknames_hint=nicknames_hint,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except AIServiceError as exc:
        record_audit_event(
            db,
            action_type="AI Extraction Failed",
            entity_type="Order",
            changed_by=SYSTEM_ACTOR,
            source="AI Extraction",
            description=f"Gemini extraction failed: {exc}",
            commit=True,
        )
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    matched_customer = match_customer(
        db, ai_data.get("customer_name"), ai_data.get("customer_id")
    )
    delivery_date = _parse_iso_date(ai_data.get("delivery_date"))

    validated_items: List[Dict[str, Any]] = [
        validate_item(it, products) for it in ai_data.get("items", [])
    ]

    clarification_q = build_clarification_question(
        customer=matched_customer,
        customer_name_raw=ai_data.get("customer_name"),
        delivery_date=delivery_date.isoformat() if delivery_date else None,
        validated_items=validated_items,
        detected_language=ai_data.get("detected_language", "English"),
        unreadable_sections=payload.unreadable_sections,
    )

    has_item_issues = any(
        it["validation_status"] != "Valid" for it in validated_items
    )
    if not validated_items or clarification_q or has_item_issues:
        status = "Needs Clarification"
        workflow_step = 3
    else:
        status = "Pending Review"
        workflow_step = 4

    order = Order(
        order_number=_generate_order_number(db),
        customer_id=matched_customer.id if matched_customer else None,
        customer_name_raw=None if matched_customer else ai_data.get("customer_name"),
        delivery_date=delivery_date,
        delivery_notes=ai_data.get("delivery_notes"),
        status=status,
        workflow_step=workflow_step,
        original_message=message_text,
        source_type=payload.source_type,
        source_file_path=payload.source_file_path,
        clarification_question=clarification_q,
    )
    db.add(order)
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

    db.add(
        OrderMessage(
            order_id=order.id,
            message=message_text,
            message_type="customer",
            detected_intent="initial_order",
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

    record_audit_event(
        db,
        order_id=order.id,
        order_number=order.order_number,
        action_type="AI Extraction Completed",
        entity_type="Order",
        field_name="source_type",
        new_value=payload.source_type,
        changed_by=SYSTEM_ACTOR,
        source="AI Extraction",
        description=f"AI extracted {len(validated_items)} item(s) for {order.order_number}.",
    )
    record_audit_event(
        db,
        order_id=order.id,
        order_number=order.order_number,
        action_type="Order Created",
        entity_type="Order",
        field_name="status",
        old_value=None,
        new_value=order.status,
        changed_by=USER_ACTOR,
        source="AI Extraction",
        description=f"Draft order {order.order_number} created with {len(validated_items)} item(s).",
    )
    record_audit_event(
        db,
        order_id=order.id,
        order_number=order.order_number,
        action_type="Validation Completed",
        entity_type="Order",
        field_name="validation_summary",
        new_value=f"{sum(1 for i in validated_items if i['validation_status'] == 'Valid')}/{len(validated_items)} Valid",
        changed_by=SYSTEM_ACTOR,
        source="System Action",
        description=f"Catalog validation completed with status '{order.status}'.",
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
            description="Generated combined clarification question for missing/ambiguous details.",
        )

    db.commit()

    saved_order = db.scalar(
        select(Order)
        .options(
            selectinload(Order.customer),
            selectinload(Order.items),
            selectinload(Order.messages),
        )
        .where(Order.id == order.id)
    )

    return ExtractionResponseOut(
        order=_serialize_order_detail(saved_order),
        candidates_by_item_id=candidates_by_item_id,
        missing_fields=ai_data.get("missing_fields", []),
        uncertain_fields=ai_data.get("uncertain_fields", [])
        + payload.unreadable_sections,
        detected_language=ai_data.get("detected_language", "English"),
    )


@router.post("/orders/validate")
def validate_order_draft(
    payload: ValidateOrderRequest, db: Session = Depends(get_db)
):
    """Deterministically validate edited customer + line items against catalog."""
    products = list(db.scalars(select(Product)).all())
    products_by_id = {p.id: p for p in products}

    customer = None
    if payload.customer_id:
        customer = db.scalar(
            select(Customer).where(Customer.id == payload.customer_id)
        )
    elif payload.customer_name:
        customer = match_customer(db, payload.customer_name, None)

    validated = []
    for it in payload.items:
        if it.product_id and it.product_id in products_by_id:
            p = products_by_id[it.product_id]
            norm_u = normalize_unit(it.unit)
            valid_units = p.get_valid_units()
            if it.quantity is None or it.quantity <= 0:
                st = "Needs Review"
                msg = "Quantity must be greater than 0."
            elif not norm_u:
                st = "Needs Review"
                msg = f"Unit is required. Valid: {', '.join(valid_units)}."
            elif norm_u not in valid_units:
                st = "Invalid Unit"
                msg = f"Invalid unit '{it.unit}'. Allowed: {', '.join(valid_units)}."
            else:
                st = "Valid"
                msg = f"Matched {p.sku}"
            validated.append(
                {
                    "product_id": p.id,
                    "product_name": p.item_name,
                    "raw_product_name": it.raw_product_name or it.product_name,
                    "sku": p.sku,
                    "quantity": it.quantity,
                    "unit": norm_u,
                    "notes": it.notes,
                    "validation_status": st,
                    "validation_message": msg,
                    "candidates": [],
                }
            )
        else:
            validated.append(
                validate_item(
                    {
                        "product_name": it.product_name,
                        "sku": it.sku,
                        "quantity": it.quantity,
                        "unit": it.unit,
                        "notes": it.notes,
                    },
                    products,
                )
            )

    clarification_q = build_clarification_question(
        customer=customer,
        customer_name_raw=payload.customer_name,
        delivery_date=payload.delivery_date.isoformat()
        if payload.delivery_date
        else None,
        validated_items=validated,
        detected_language=customer.preferred_language if customer else "English",
    )

    return {
        "customer_id": customer.id if customer else None,
        "customer_name": customer.company if customer else payload.customer_name,
        "items": validated,
        "clarification_question": clarification_q,
        "is_ready": clarification_q is None and len(validated) > 0,
    }


@router.put("/orders/{order_id}", response_model=ExtractionResponseOut)
def update_draft_order(
    order_id: int, payload: UpdateOrderRequest, db: Session = Depends(get_db)
):
    """Save edited draft order details and re-validate deterministically."""
    order = db.scalar(
        select(Order)
        .options(
            selectinload(Order.customer),
            selectinload(Order.items),
            selectinload(Order.messages),
        )
        .where(Order.id == order_id)
    )
    if not order:
        raise HTTPException(status_code=404, detail=f"Order {order_id} not found.")
    if order.status == "Confirmed":
        raise HTTPException(
            status_code=400, detail="Confirmed orders cannot be overwritten directly."
        )

    before_snap = snapshot_order(order)
    products = list(db.scalars(select(Product)).all())
    products_by_id = {p.id: p for p in products}

    customer = None
    if payload.customer_id:
        customer = db.scalar(
            select(Customer).where(Customer.id == payload.customer_id)
        )
    elif payload.customer_name_raw:
        customer = match_customer(db, payload.customer_name_raw, None)

    order.customer_id = customer.id if customer else None
    order.customer_name_raw = None if customer else payload.customer_name_raw
    order.delivery_date = payload.delivery_date
    order.delivery_notes = payload.delivery_notes

    # Replace items cleanly
    order.items.clear()
    db.flush()

    validated_items: List[Dict[str, Any]] = []
    for it in payload.items:
        if it.product_id and it.product_id in products_by_id:
            p = products_by_id[it.product_id]
            norm_u = normalize_unit(it.unit)
            valid_units = p.get_valid_units()
            if it.quantity is None or it.quantity <= 0:
                st = "Needs Review"
                msg = "Quantity must be greater than 0."
            elif not norm_u:
                st = "Needs Review"
                msg = f"Unit is required. Valid: {', '.join(valid_units)}."
            elif norm_u not in valid_units:
                st = "Invalid Unit"
                msg = f"Invalid unit '{it.unit}'. Allowed: {', '.join(valid_units)}."
            else:
                st = "Valid"
                msg = f"Matched {p.sku}"
            v_item = {
                "product_id": p.id,
                "product_name": p.item_name,
                "raw_product_name": it.raw_product_name or it.product_name,
                "sku": p.sku,
                "quantity": it.quantity,
                "unit": norm_u,
                "notes": it.notes,
                "validation_status": st,
                "validation_message": msg,
                "candidates": [],
            }
        else:
            v_item = validate_item(
                {
                    "product_name": it.product_name,
                    "sku": it.sku,
                    "quantity": it.quantity,
                    "unit": it.unit,
                    "notes": it.notes,
                },
                products,
            )
        validated_items.append(v_item)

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
        )
        db.add(orm_item)
        db.flush()
        candidates_by_item_id[orm_item.id] = v_item["candidates"]

    clarification_q = build_clarification_question(
        customer=customer,
        customer_name_raw=order.customer_name_raw,
        delivery_date=order.delivery_date.isoformat()
        if order.delivery_date
        else None,
        validated_items=validated_items,
        detected_language=customer.preferred_language if customer else "English",
    )
    order.clarification_question = clarification_q

    if not validated_items or clarification_q:
        order.status = "Needs Clarification"
        order.workflow_step = 3
    else:
        order.status = "Pending Review"
        order.workflow_step = 4

    order.updated_at = datetime.now(timezone.utc)
    db.flush()
    db.refresh(order, attribute_names=["items", "customer"])
    log_order_diff(
        db,
        before_snap,
        order,
        source="Manual Edit",
        changed_by=USER_ACTOR,
    )
    db.commit()

    refreshed = db.scalar(
        select(Order)
        .options(
            selectinload(Order.customer),
            selectinload(Order.items),
            selectinload(Order.messages),
        )
        .where(Order.id == order.id)
    )

    return ExtractionResponseOut(
        order=_serialize_order_detail(refreshed),
        candidates_by_item_id=candidates_by_item_id,
        missing_fields=[],
        uncertain_fields=[],
        detected_language=customer.preferred_language if customer else "English",
    )


@router.post("/orders/{order_id}/clarify", response_model=OrderUpdateResponseOut)
def submit_clarification_reply(
    order_id: int, payload: FollowUpMessageRequest, db: Session = Depends(get_db)
):
    """Process a customer's clarification reply for an existing draft order."""
    return _handle_order_message(order_id, payload, db, is_clarification_reply=True)


@router.post("/orders/{order_id}/follow-up", response_model=OrderUpdateResponseOut)
def submit_follow_up_message(
    order_id: int, payload: FollowUpMessageRequest, db: Session = Depends(get_db)
):
    """Process a follow-up instruction for an existing draft order."""
    return _handle_order_message(order_id, payload, db, is_clarification_reply=False)


def _handle_order_message(
    order_id: int,
    payload: FollowUpMessageRequest,
    db: Session,
    is_clarification_reply: bool,
) -> OrderUpdateResponseOut:
    order = db.scalar(
        select(Order)
        .options(
            selectinload(Order.customer),
            selectinload(Order.items),
            selectinload(Order.messages),
        )
        .where(Order.id == order_id)
    )
    if not order:
        raise HTTPException(status_code=404, detail=f"Order {order_id} not found.")
    if order.status == "Confirmed":
        raise HTTPException(
            status_code=400,
            detail="Confirmed orders cannot be modified via follow-up or clarification.",
        )

    msg = payload.message.strip()
    if not msg:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    try:
        candidates_map, changes, detected_intent = apply_order_message_update(
            db=db,
            order=order,
            message_text=msg,
            is_clarification_reply=is_clarification_reply,
        )
    except AIServiceError as exc:
        record_audit_event(
            db,
            action_type="AI Extraction Failed",
            entity_type="Order",
            changed_by=SYSTEM_ACTOR,
            source="AI Extraction",
            description=f"Gemini extraction failed: {exc}",
            commit=True,
        )
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    refreshed = db.scalar(
        select(Order)
        .options(
            selectinload(Order.customer),
            selectinload(Order.items),
            selectinload(Order.messages),
        )
        .where(Order.id == order.id)
    )
    return OrderUpdateResponseOut(
        order=_serialize_order_detail(refreshed),
        candidates_by_item_id=candidates_map,
        detected_intent=detected_intent,
        changes=changes,
    )


@router.get("/orders/{order_id}/messages", response_model=List[OrderMessageOut])
def get_order_messages(order_id: int, db: Session = Depends(get_db)):
    order = db.scalar(select(Order).where(Order.id == order_id))
    if not order:
        raise HTTPException(status_code=404, detail=f"Order {order_id} not found.")
    msgs = db.scalars(
        select(OrderMessage)
        .where(OrderMessage.order_id == order_id)
        .order_by(OrderMessage.created_at.asc(), OrderMessage.id.asc())
    ).all()
    return list(msgs)


@router.get("/orders/{order_id}/changes", response_model=List[OrderChangeEntryOut])
def get_order_changes(order_id: int, db: Session = Depends(get_db)):
    order = db.scalar(select(Order).where(Order.id == order_id))
    if not order:
        raise HTTPException(status_code=404, detail=f"Order {order_id} not found.")
    msgs = db.scalars(
        select(OrderMessage)
        .where(OrderMessage.order_id == order_id)
        .order_by(OrderMessage.created_at.asc(), OrderMessage.id.asc())
    ).all()
    entries: List[OrderChangeEntryOut] = []
    for m in msgs:
        parsed_changes: List[Dict[str, str]] = []
        if m.change_details:
            try:
                parsed_changes = json.loads(m.change_details)
            except Exception:
                parsed_changes = []
        if parsed_changes or m.changes_summary:
            entries.append(
                OrderChangeEntryOut(
                    message_id=m.id,
                    message=m.message,
                    message_type=m.message_type,
                    detected_intent=m.detected_intent,
                    changes=parsed_changes,
                    created_at=m.created_at,
                )
            )
    return entries


@router.post("/orders/{order_id}/confirm", response_model=OrderDetailOut)
def confirm_order(order_id: int, db: Session = Depends(get_db)):
    """Manually confirm an order only after all deterministic validations pass."""
    order = db.scalar(
        select(Order)
        .options(
            selectinload(Order.customer),
            selectinload(Order.items),
            selectinload(Order.messages),
        )
        .where(Order.id == order_id)
    )
    if not order:
        raise HTTPException(status_code=404, detail=f"Order {order_id} not found.")
    if order.status == "Confirmed":
        raise HTTPException(status_code=400, detail="Order is already confirmed.")

    blockers: List[str] = []
    if not order.customer_id or not order.customer:
        blockers.append("Registered customer is required.")
    if not order.delivery_date:
        blockers.append("Delivery date is required.")
    if not order.items:
        blockers.append("At least one order item is required.")

    products_by_id = {
        p.id: p for p in db.scalars(select(Product)).all()
    }
    for it in order.items:
        if not it.product_id or it.product_id not in products_by_id:
            blockers.append(f"Item '{it.product_name}' is not linked to a catalog SKU.")
            continue
        prod = products_by_id[it.product_id]
        if it.quantity is None or float(it.quantity) <= 0:
            blockers.append(f"Item '{prod.item_name}' has invalid or missing quantity.")
        norm_u = normalize_unit(it.unit)
        if not norm_u or norm_u not in prod.get_valid_units():
            blockers.append(
                f"Item '{prod.item_name}' has invalid or missing unit '{it.unit}'."
            )
        if it.validation_status != "Valid":
            blockers.append(
                f"Item '{prod.item_name}' has status '{it.validation_status}'."
            )

    if blockers:
        raise HTTPException(
            status_code=400,
            detail="Cannot confirm order: " + " ".join(blockers),
        )

    order.status = "Confirmed"
    order.workflow_step = 5
    order.clarification_question = None
    order.updated_at = datetime.now(timezone.utc)
    db.add(
        OrderMessage(
            order_id=order.id,
            message=f"Order {order.order_number} manually confirmed.",
            message_type="system",
            detected_intent="order_confirmed",
            changes_summary="Status -> Confirmed (Step 5 of 5)",
        )
    )
    record_audit_event(
        db,
        order_id=order.id,
        order_number=order.order_number,
        action_type="Order Confirmed",
        entity_type="Order",
        field_name="status",
        old_value="Pending Review",
        new_value="Confirmed",
        changed_by=USER_ACTOR,
        source="Manual Edit",
        description=f"Order {order.order_number} manually confirmed after all validations passed.",
    )
    db.commit()

    refreshed = db.scalar(
        select(Order)
        .options(
            selectinload(Order.customer),
            selectinload(Order.items),
            selectinload(Order.messages),
        )
        .where(Order.id == order.id)
    )
    return _serialize_order_detail(refreshed)


@router.delete("/orders/{order_id}")
def delete_draft_order(order_id: int, db: Session = Depends(get_db)):
    """Safely delete a non-confirmed draft order."""
    order = db.scalar(
        select(Order)
        .options(selectinload(Order.customer), selectinload(Order.items))
        .where(Order.id == order_id)
    )
    if not order:
        raise HTTPException(status_code=404, detail=f"Order {order_id} not found.")
    if order.status == "Confirmed":
        raise HTTPException(
            status_code=400,
            detail="Confirmed orders cannot be deleted.",
        )

    order_number = order.order_number
    prev_status = order.status
    prev_summary = f"{_order_customer_name(order)} ({len(order.items)} items)"
    db.delete(order)
    record_audit_event(
        db,
        order_id=order_id,
        order_number=order_number,
        action_type="Draft Deleted",
        entity_type="Order",
        field_name="status",
        old_value=f"{prev_status} — {prev_summary}",
        new_value="Deleted",
        changed_by=USER_ACTOR,
        source="Manual Edit",
        description=f"Draft order {order_number} deleted. Previous details preserved in audit trail.",
    )
    db.commit()
    return {"deleted": True, "order_id": order_id, "order_number": order_number}


@router.get("/audit-logs", response_model=List[AuditLogOut])
def list_audit_logs(
    order_id: Optional[str] = Query(default=None),
    action_type: Optional[str] = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    """Retrieve immutable audit trail records newest-first, optionally filtered by Order ID."""
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
    if order_id and order_id.strip():
        q = order_id.strip()
        if q.isdigit():
            stmt = stmt.where(
                or_(AuditLog.order_id == int(q), AuditLog.order_number.ilike(f"%{q}%"))
            )
        else:
            stmt = stmt.where(AuditLog.order_number.ilike(f"%{q}%"))
    if action_type and action_type.lower() != "all":
        stmt = stmt.where(AuditLog.action_type == action_type)
    stmt = stmt.limit(limit)
    return list(db.scalars(stmt).all())


@router.get("/dashboard/stats", response_model=DashboardStatsOut)
def get_dashboard_stats(db: Session = Depends(get_db)):
    orders = list(
        db.scalars(
            select(Order)
            .options(
                selectinload(Order.customer),
                selectinload(Order.items),
                selectinload(Order.messages),
            )
            .order_by(Order.updated_at.desc(), Order.id.desc())
        ).all()
    )

    total = len(orders)
    confirmed = sum(1 for o in orders if o.status == "Confirmed")
    clarification = sum(1 for o in orders if o.status == "Needs Clarification")
    pending = sum(1 for o in orders if o.status in ("Draft", "Pending Review"))
    need_attention = clarification + pending

    today_utc = datetime.now(timezone.utc).date()
    todays_orders = sum(
        1
        for o in orders
        if o.created_at
        and (
            o.created_at.date() == today_utc
            or o.created_at.date().isoformat() == settings.reference_date
        )
    )

    if total > 0:
        confirmed_pct = round((confirmed / total) * 100, 1)
        pending_pct = round((pending / total) * 100, 1)
        clarification_pct = round(100.0 - confirmed_pct - pending_pct, 1)
    else:
        confirmed_pct = pending_pct = clarification_pct = 0.0

    recent_orders = [_serialize_order_summary(o) for o in orders[:5]]
    latest_order = _serialize_order_detail(orders[0]) if orders else None

    return DashboardStatsOut(
        total_orders=total,
        confirmed_orders=confirmed,
        need_attention_orders=need_attention,
        todays_orders=todays_orders,
        reference_date=settings.reference_date,
        status_distribution=StatusDistributionOut(
            confirmed=confirmed,
            pending=pending,
            clarification=clarification,
            confirmed_pct=confirmed_pct,
            pending_pct=pending_pct,
            clarification_pct=clarification_pct,
        ),
        recent_orders=recent_orders,
        latest_order=latest_order,
    )
