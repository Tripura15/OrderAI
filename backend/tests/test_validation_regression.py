"""Regression tests for deterministic catalog matching, unit validation, and clarification."""

from pathlib import Path
import sys

import pytest
from sqlalchemy import select

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.database.session import SessionLocal
from backend.app.models.models import Customer, Product
from backend.app.services.catalog_validator import (
    build_clarification_question,
    validate_item,
)


@pytest.fixture(scope="module")
def catalog():
    with SessionLocal() as db:
        return list(db.scalars(select(Product)).all())


@pytest.fixture(scope="module")
def customers():
    with SessionLocal() as db:
        return list(db.scalars(select(Customer)).all())


def test_exact_catalog_product_name(catalog):
    res = validate_item(
        {"product_name": "Hex Bolt M10 x 40 mm MS 4.6", "quantity": 50, "unit": "nos"},
        catalog,
    )
    assert res["validation_status"] == "Valid"
    assert res["sku"] == "HB-MS-M10-40"
    assert res["product_id"] is not None


def test_exact_sku(catalog):
    res = validate_item(
        {"product_name": "PW-MS-M10", "sku": "PW-MS-M10", "quantity": 20, "unit": "nos"},
        catalog,
    )
    assert res["validation_status"] == "Valid"
    assert res["sku"] == "PW-MS-M10"
    assert res["product_name"] == "Plain Washer M10 MS"


def test_nickname_with_full_attributes(catalog):
    res = validate_item(
        {"product_name": "shatkon bolt M10 x 40 mm MS", "quantity": 50, "unit": "nos"},
        catalog,
    )
    assert res["validation_status"] == "Valid"
    assert res["sku"] == "HB-MS-M10-40"


def test_missing_bolt_length_never_guesses_sku(catalog):
    res = validate_item(
        {"product_name": "hex bolt M10", "quantity": 50, "unit": "nos"},
        catalog,
    )
    assert res["validation_status"] == "Needs Review"
    assert res["sku"] is None
    assert res["product_id"] is None
    assert "length" in res["missing_specs"]
    assert len(res["candidates"]) >= 3


def test_missing_washer_size_never_guesses_sku(catalog):
    res = validate_item(
        {"product_name": "washer", "quantity": 20, "unit": "nos"},
        catalog,
    )
    assert res["validation_status"] == "Needs Review"
    assert res["sku"] is None
    assert res["product_id"] is None
    assert "size" in res["missing_specs"]
    assert len(res["candidates"]) >= 3


def test_ambiguous_material_variants(catalog):
    res = validate_item(
        {"product_name": "Hex Bolt M10 x 40 mm", "quantity": 50, "unit": "nos"},
        catalog,
    )
    assert res["validation_status"] == "Ambiguous Match"
    assert res["sku"] is None
    skus = {c["sku"] for c in res["candidates"]}
    assert {"HB-MS-M10-40", "HB-HT-M10-40", "HB-SS-M10-40"}.issubset(skus)


def test_invalid_unit_rejected_not_replaced(catalog):
    res = validate_item(
        {"product_name": "Hex Bolt M10 x 40 mm MS 4.6", "quantity": 50, "unit": "pkt"},
        catalog,
    )
    assert res["validation_status"] == "Invalid Unit"
    assert res["unit"] == "pkt"
    assert "nos, box, kg" in res["validation_message"]


def test_missing_unit_not_defaulted(catalog):
    res = validate_item(
        {"product_name": "Hex Bolt M10 x 40 mm MS 4.6", "quantity": 50, "unit": None},
        catalog,
    )
    assert res["validation_status"] == "Needs Review"
    assert res["unit"] is None


def test_unknown_product(catalog):
    res = validate_item(
        {"product_name": "Titanium Plasma Flange M99", "quantity": 10, "unit": "nos"},
        catalog,
    )
    assert res["validation_status"] == "Unknown Product"
    assert res["sku"] is None
    assert res["product_id"] is None


def test_combined_clarification_question(catalog, customers):
    bolt_res = validate_item(
        {"product_name": "hex bolt M10", "quantity": 50, "unit": "nos"}, catalog
    )
    washer_res = validate_item(
        {"product_name": "washer", "quantity": 20, "unit": "nos"}, catalog
    )
    q = build_clarification_question(
        customer=customers[0],
        customer_name_raw=None,
        delivery_date="2026-12-23",
        validated_items=[bolt_res, washer_res],
    )
    assert q is not None
    assert "length" in q.lower()
    assert "size" in q.lower()
