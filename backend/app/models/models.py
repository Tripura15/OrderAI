from datetime import date, datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.session import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Product(Base):
    """Master fastener product catalog imported from T1 Data."""

    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sku: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    item_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    material: Mapped[str] = mapped_column(String(100), nullable=False)
    grade: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    finish: Mapped[str] = mapped_column(String(100), nullable=False)
    size: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    length_mm: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    standard: Mapped[str] = mapped_column(String(50), nullable=False)
    valid_units: Mapped[str] = mapped_column(String(100), nullable=False)
    pieces_per_box_or_pkt: Mapped[int] = mapped_column(Integer, nullable=False)
    common_nicknames: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    order_items: Mapped[List["OrderItem"]] = relationship(
        "OrderItem", back_populates="product"
    )

    def get_valid_units(self) -> List[str]:
        """Safely parse pipe-separated valid_units into a normalized list."""
        if not self.valid_units:
            return []
        return [u.strip().lower() for u in self.valid_units.split("|") if u.strip()]

    def get_nicknames(self) -> List[str]:
        """Safely parse semicolon-separated common_nicknames into a list."""
        if not self.common_nicknames:
            return []
        return [n.strip().lower() for n in self.common_nicknames.split(";") if n.strip()]


class Customer(Base):
    """Master customer directory imported from T1 Data."""

    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[str] = mapped_column(
        String(32), unique=True, nullable=False, index=True
    )
    company: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    contact_person: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    preferred_language: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    orders: Mapped[List["Order"]] = relationship("Order", back_populates="customer")


class Order(Base):
    """B2B customer order header and workflow state."""

    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint(
            "status IN ('Draft', 'Pending Review', 'Needs Clarification', 'Confirmed')",
            name="ck_orders_status",
        ),
        CheckConstraint("workflow_step BETWEEN 1 AND 5", name="ck_orders_workflow_step"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_number: Mapped[str] = mapped_column(
        String(32), unique=True, nullable=False, index=True
    )
    customer_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("customers.id", ondelete="SET NULL"), nullable=True
    )
    customer_name_raw: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    delivery_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    delivery_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="Draft", index=True
    )
    workflow_step: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    original_message: Mapped[str] = mapped_column(Text, nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False, default="text")
    source_file_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    clarification_question: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    customer: Mapped[Optional["Customer"]] = relationship(
        "Customer", back_populates="orders"
    )
    items: Mapped[List["OrderItem"]] = relationship(
        "OrderItem",
        back_populates="order",
        cascade="all, delete-orphan",
        order_by="OrderItem.id",
    )
    messages: Mapped[List["OrderMessage"]] = relationship(
        "OrderMessage",
        back_populates="order",
        cascade="all, delete-orphan",
        order_by="OrderMessage.created_at",
    )


class OrderItem(Base):
    """Line item belonging to an order, linked to a catalog product when resolved."""

    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint(
            "validation_status IN ('Valid', 'Unknown Product', 'Invalid Unit', 'Ambiguous Match', 'Needs Review')",
            name="ck_order_items_validation_status",
        ),
        CheckConstraint(
            "quantity IS NULL OR quantity > 0",
            name="ck_order_items_quantity_positive",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    raw_product_name: Mapped[str] = mapped_column(String(255), nullable=False)
    product_name: Mapped[str] = mapped_column(String(255), nullable=False)
    sku: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    quantity: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    unit: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    validation_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="Needs Review"
    )
    validation_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    order: Mapped["Order"] = relationship("Order", back_populates="items")
    product: Mapped[Optional["Product"]] = relationship(
        "Product", back_populates="order_items"
    )


class OrderMessage(Base):
    """Audit trail of original messages, follow-ups, and clarifications per order."""

    __tablename__ = "order_messages"
    __table_args__ = (
        CheckConstraint(
            "message_type IN ('customer', 'follow_up', 'clarification', 'system')",
            name="ck_order_messages_type",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    message: Mapped[str] = mapped_column(Text, nullable=False)
    message_type: Mapped[str] = mapped_column(String(32), nullable=False)
    detected_intent: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    changes_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    change_details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    order: Mapped["Order"] = relationship("Order", back_populates="messages")


class AuditLog(Base):
    """Immutable audit trail recording who changed what, when, old value, and new value."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    order_number: Mapped[Optional[str]] = mapped_column(
        String(32), nullable=True, index=True
    )
    action_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    field_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    old_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    new_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    changed_by: Mapped[str] = mapped_column(
        String(100), nullable=False, default="User identity not available"
    )
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, index=True
    )
