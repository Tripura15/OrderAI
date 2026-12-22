"""Idempotent importer for Track 1 master data (T1 Data) into SQLite."""

import argparse
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Tuple

import openpyxl
from sqlalchemy import func, select

# Ensure project root is on sys.path when executed directly
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.core.config import DATA_DIR
from backend.app.database.session import Base, SessionLocal, engine
from backend.app.models.models import Customer, Product


DEFAULT_WORKBOOK_PATH = DATA_DIR / "Hackathon_Master_Data.xlsx"
TARGET_SHEET = "T1 Data"


def _clean_str(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    return text if text else None


def _clean_int(value: Any) -> Optional[int]:
    if value is None or str(value).strip() == "":
        return None
    return int(float(value))


def _normalize_delimited(value: Any, sep: str) -> Optional[str]:
    raw = _clean_str(value)
    if raw is None:
        return None
    parts = [p.strip() for p in raw.split(sep) if p.strip()]
    return sep.join(parts) if parts else None


def _find_section_headers(
    rows: List[Tuple[Any, ...]],
) -> Tuple[int, List[str], int, List[str]]:
    """Locate the Product catalog and Customers header rows in T1 Data."""
    product_header_idx: Optional[int] = None
    product_headers: List[str] = []
    customer_header_idx: Optional[int] = None
    customer_headers: List[str] = []

    for idx, row in enumerate(rows):
        first_cell = _clean_str(row[0]) if row else None
        second_cell = _clean_str(row[1]) if len(row) > 1 else None

        if first_cell == "sku" and second_cell == "item_name":
            product_header_idx = idx
            product_headers = [_clean_str(c) or f"col_{i}" for i, c in enumerate(row)]
        elif first_cell == "customer_id" and second_cell == "company":
            customer_header_idx = idx
            customer_headers = [
                _clean_str(c) or f"col_{i}" for i, c in enumerate(row) if _clean_str(c)
            ]

    if product_header_idx is None:
        raise ValueError("Could not locate 'sku' / 'item_name' header row in T1 Data.")
    if customer_header_idx is None:
        raise ValueError(
            "Could not locate 'customer_id' / 'company' header row in T1 Data."
        )

    return product_header_idx, product_headers, customer_header_idx, customer_headers


def parse_t1_data(
    workbook_path: Path,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Read products and customers from T1 Data without modifying the workbook."""
    if not workbook_path.exists():
        raise FileNotFoundError(f"Workbook not found: {workbook_path}")

    wb = openpyxl.load_workbook(workbook_path, read_only=True, data_only=True)
    try:
        if TARGET_SHEET not in wb.sheetnames:
            raise ValueError(
                f"Sheet '{TARGET_SHEET}' not found. Available sheets: {wb.sheetnames}"
            )
        ws = wb[TARGET_SHEET]
        rows = list(ws.iter_rows(values_only=True))
    finally:
        wb.close()

    prod_idx, prod_headers, cust_idx, cust_headers = _find_section_headers(rows)

    products: List[Dict[str, Any]] = []
    for row in rows[prod_idx + 1 : cust_idx]:
        sku = _clean_str(row[0]) if row else None
        if not sku:
            if products:
                break
            continue
        if sku.lower() == "customers":
            break

        record = {
            prod_headers[i]: row[i] if i < len(row) else None
            for i in range(len(prod_headers))
        }
        products.append(
            {
                "sku": sku,
                "item_name": _clean_str(record.get("item_name")),
                "category": _clean_str(record.get("category")),
                "material": _clean_str(record.get("material")),
                "grade": _clean_str(record.get("grade")),
                "finish": _clean_str(record.get("finish")),
                "size": _clean_str(record.get("size")),
                "length_mm": _clean_int(record.get("length_mm")),
                "standard": _clean_str(record.get("standard")),
                "valid_units": _normalize_delimited(record.get("valid_units"), "|") or "",
                "pieces_per_box_or_pkt": _clean_int(
                    record.get("pieces_per_box_or_pkt")
                ),
                "common_nicknames": _normalize_delimited(
                    record.get("common_nicknames"), ";"
                ),
            }
        )

    customers: List[Dict[str, Any]] = []
    for row in rows[cust_idx + 1 :]:
        cust_id = _clean_str(row[0]) if row else None
        if not cust_id:
            if customers:
                break
            continue

        record = {
            cust_headers[i]: row[i] if i < len(row) else None
            for i in range(len(cust_headers))
        }
        customers.append(
            {
                "customer_id": cust_id,
                "company": _clean_str(record.get("company")),
                "contact_person": _clean_str(record.get("contact_person")),
                "city": _clean_str(record.get("city")),
                "preferred_language": _clean_str(record.get("preferred_language")),
            }
        )

    return products, customers


def import_master_data(workbook_path: Path = DEFAULT_WORKBOOK_PATH) -> Dict[str, Any]:
    """Create tables if needed and idempotently upsert Track 1 products and customers."""
    Base.metadata.create_all(bind=engine)
    products_data, customers_data = parse_t1_data(workbook_path)

    stats: Dict[str, Any] = {
        "products_parsed": len(products_data),
        "products_inserted": 0,
        "products_updated": 0,
        "products_failed": 0,
        "customers_parsed": len(customers_data),
        "customers_inserted": 0,
        "customers_updated": 0,
        "customers_failed": 0,
        "errors": [],
    }

    with SessionLocal() as db:
        for item in products_data:
            try:
                existing = db.execute(
                    select(Product).where(Product.sku == item["sku"])
                ).scalar_one_or_none()
                if existing:
                    for field, value in item.items():
                        setattr(existing, field, value)
                    stats["products_updated"] += 1
                else:
                    db.add(Product(**item))
                    stats["products_inserted"] += 1
            except Exception as exc:
                stats["products_failed"] += 1
                stats["errors"].append(f"Product {item.get('sku')}: {exc}")

        for cust in customers_data:
            try:
                existing = db.execute(
                    select(Customer).where(Customer.customer_id == cust["customer_id"])
                ).scalar_one_or_none()
                if existing:
                    for field, value in cust.items():
                        setattr(existing, field, value)
                    stats["customers_updated"] += 1
                else:
                    db.add(Customer(**cust))
                    stats["customers_inserted"] += 1
            except Exception as exc:
                stats["customers_failed"] += 1
                stats["errors"].append(f"Customer {cust.get('customer_id')}: {exc}")

        db.commit()

        # Verification checks
        stats["total_products_in_db"] = db.scalar(select(func.count(Product.id)))
        stats["total_customers_in_db"] = db.scalar(select(func.count(Customer.id)))

        dup_skus = db.execute(
            select(Product.sku, func.count(Product.id))
            .group_by(Product.sku)
            .having(func.count(Product.id) > 1)
        ).all()
        dup_custs = db.execute(
            select(Customer.customer_id, func.count(Customer.id))
            .group_by(Customer.customer_id)
            .having(func.count(Customer.id) > 1)
        ).all()
        stats["duplicate_skus"] = len(dup_skus)
        stats["duplicate_customer_ids"] = len(dup_custs)

    return stats


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Import Track 1 product catalog and customers from Excel."
    )
    parser.add_argument(
        "--workbook",
        type=Path,
        default=DEFAULT_WORKBOOK_PATH,
        help="Path to Hackathon_Master_Data.xlsx",
    )
    args = parser.parse_args()

    stats = import_master_data(args.workbook)
    print("=== OrderAI Track 1 Import Summary ===")
    for key, value in stats.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
