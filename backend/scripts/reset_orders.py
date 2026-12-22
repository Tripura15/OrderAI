"""Safely remove test/demo orders from SQLite without touching master catalog or customers."""

from pathlib import Path
import sys

from sqlalchemy import delete, func, select

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.database.session import SessionLocal
from backend.app.models.models import Customer, Order, OrderItem, OrderMessage, Product


def reset_orders() -> None:
    with SessionLocal() as db:
        deleted_msgs = db.execute(delete(OrderMessage)).rowcount or 0
        deleted_items = db.execute(delete(OrderItem)).rowcount or 0
        deleted_orders = db.execute(delete(Order)).rowcount or 0
        db.commit()

        products_count = db.scalar(select(func.count(Product.id))) or 0
        customers_count = db.scalar(select(func.count(Customer.id))) or 0
        orders_count = db.scalar(select(func.count(Order.id))) or 0

    print("=== OrderAI Safe Order Reset ===")
    print(f"Deleted orders: {deleted_orders}, items: {deleted_items}, messages: {deleted_msgs}")
    print(f"Remaining master products: {products_count} (preserved)")
    print(f"Remaining master customers: {customers_count} (preserved)")
    print(f"Remaining orders: {orders_count}")


if __name__ == "__main__":
    reset_orders()
