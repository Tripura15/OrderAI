from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sku: str
    item_name: str
    category: str
    material: str
    grade: Optional[str] = None
    finish: str
    size: str
    length_mm: Optional[int] = None
    standard: str
    valid_units: str
    valid_units_list: List[str] = []
    pieces_per_box_or_pkt: int
    common_nicknames: Optional[str] = None
    nicknames_list: List[str] = []


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_id: str
    company: str
    contact_person: Optional[str] = None
    city: Optional[str] = None
    preferred_language: Optional[str] = None


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    product_id: Optional[int] = None
    raw_product_name: str
    product_name: str
    sku: Optional[str] = None
    quantity: Optional[float] = None
    unit: Optional[str] = None
    notes: Optional[str] = None
    validation_status: str
    validation_message: Optional[str] = None
    confidence: Optional[float] = None


class OrderMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    message: str
    message_type: str
    detected_intent: Optional[str] = None
    changes_summary: Optional[str] = None
    change_details: Optional[str] = None
    created_at: datetime


class OrderSummaryOut(BaseModel):
    id: int
    order_number: str
    customer_name: str
    customer_code: Optional[str] = None
    delivery_date: Optional[date] = None
    status: str
    workflow_step: int
    items_count: int
    created_at: datetime
    updated_at: datetime


class OrderDetailOut(BaseModel):
    id: int
    order_number: str
    customer_id: Optional[int] = None
    customer_code: Optional[str] = None
    customer_name: str
    delivery_date: Optional[date] = None
    delivery_notes: Optional[str] = None
    status: str
    workflow_step: int
    original_message: str
    source_type: str
    source_file_path: Optional[str] = None
    clarification_question: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    items: List[OrderItemOut] = []
    messages: List[OrderMessageOut] = []


class StatusDistributionOut(BaseModel):
    confirmed: int
    pending: int
    clarification: int
    confirmed_pct: float
    pending_pct: float
    clarification_pct: float


class DashboardStatsOut(BaseModel):
    total_orders: int
    confirmed_orders: int
    need_attention_orders: int
    todays_orders: int
    reference_date: str
    status_distribution: StatusDistributionOut
    recent_orders: List[OrderSummaryOut] = []
    latest_order: Optional[OrderDetailOut] = None


# --- Phase 4 & 5 Request / Response Schemas ---


class ExtractOrderRequest(BaseModel):
    message: str = Field(..., min_length=1)
    source_type: str = Field(default="text")
    source_file_path: Optional[str] = None
    unreadable_sections: List[str] = Field(default_factory=list)


class EditableOrderItemIn(BaseModel):
    product_id: Optional[int] = None
    product_name: str
    raw_product_name: Optional[str] = None
    sku: Optional[str] = None
    quantity: Optional[float] = None
    unit: Optional[str] = None
    notes: Optional[str] = None


class ValidateOrderRequest(BaseModel):
    customer_id: Optional[int] = None
    customer_name: Optional[str] = None
    delivery_date: Optional[date] = None
    items: List[EditableOrderItemIn] = Field(default_factory=list)


class UpdateOrderRequest(BaseModel):
    customer_id: Optional[int] = None
    customer_name_raw: Optional[str] = None
    delivery_date: Optional[date] = None
    delivery_notes: Optional[str] = None
    items: List[EditableOrderItemIn] = Field(default_factory=list)


class ExtractionResponseOut(BaseModel):
    order: OrderDetailOut
    candidates_by_item_id: Dict[int, List[Dict[str, Any]]] = Field(default_factory=dict)
    missing_fields: List[str] = Field(default_factory=list)
    uncertain_fields: List[str] = Field(default_factory=list)
    detected_language: str = "English"


class FollowUpMessageRequest(BaseModel):
    message: str = Field(..., min_length=1)


class OrderChangeEntryOut(BaseModel):
    message_id: int
    message: str
    message_type: str
    detected_intent: Optional[str] = None
    changes: List[Dict[str, str]] = Field(default_factory=list)
    created_at: datetime


class OrderUpdateResponseOut(BaseModel):
    order: OrderDetailOut
    candidates_by_item_id: Dict[int, List[Dict[str, Any]]] = Field(default_factory=dict)
    detected_intent: str
    changes: List[Dict[str, str]] = Field(default_factory=list)


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: Optional[int] = None
    order_number: Optional[str] = None
    action_type: str
    entity_type: str
    field_name: Optional[str] = None
    old_value: Optional[str] = None
    new_value: Optional[str] = None
    changed_by: str
    source: str
    description: str
    created_at: datetime
