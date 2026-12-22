"""Deterministic catalog and customer validation against SQLite master data."""

from difflib import SequenceMatcher
import re
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.models import Customer, Product


UNIT_SYNONYMS = {
    "no": "nos",
    "nos": "nos",
    "number": "nos",
    "numbers": "nos",
    "pc": "nos",
    "pcs": "nos",
    "piece": "nos",
    "pieces": "nos",
    "unit": "nos",
    "units": "nos",
    "nag": "nos",
    "box": "box",
    "boxes": "box",
    "bx": "box",
    "pkt": "pkt",
    "pkts": "pkt",
    "packet": "pkt",
    "packets": "pkt",
    "pack": "pkt",
    "packs": "pkt",
    "kg": "kg",
    "kgs": "kg",
    "kilo": "kg",
    "kilos": "kg",
    "kilogram": "kg",
    "kilograms": "kg",
    "mtr": "mtr",
    "mtrs": "mtr",
    "m": "mtr",
    "meter": "mtr",
    "meters": "mtr",
    "metre": "mtr",
    "metres": "mtr",
}

SIZE_PATTERN = re.compile(r"\b(m\s*\d+|8g|10g)\b", re.IGNORECASE)
LENGTH_PATTERN = re.compile(r"\b(?:x|×)?\s*(\d{2,4})\s*(?:mm)?\b", re.IGNORECASE)
KNOWN_LENGTHS = {16, 20, 25, 30, 38, 40, 50, 75, 100, 120, 1000}


def normalize_unit(unit: Optional[str]) -> Optional[str]:
    if not unit:
        return None
    cleaned = unit.strip().lower().rstrip(".")
    return UNIT_SYNONYMS.get(cleaned, cleaned)


def _norm(text: Optional[str]) -> str:
    if not text:
        return ""
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def match_customer(
    db: Session, customer_name: Optional[str], customer_id: Optional[str]
) -> Optional[Customer]:
    """Match extracted customer against the 12 master customers in SQLite."""
    customers = list(db.scalars(select(Customer)).all())

    if customer_id:
        cid_clean = customer_id.strip().upper()
        for c in customers:
            if c.customer_id.upper() == cid_clean:
                return c

    if not customer_name:
        return None

    target = _norm(customer_name)
    if not target:
        return None

    for c in customers:
        if _norm(c.company) == target or (
            c.contact_person and _norm(c.contact_person) == target
        ):
            return c

    best_cust: Optional[Customer] = None
    best_score = 0.0
    for c in customers:
        comp_norm = _norm(c.company)
        if target in comp_norm or comp_norm in target:
            score = 0.90
        else:
            score = SequenceMatcher(None, target, comp_norm).ratio()
        if score > best_score:
            best_score = score
            best_cust = c

    return best_cust if best_score >= 0.72 else None


def _extract_tokens(raw_name: str) -> Dict[str, Any]:
    text = raw_name.lower()
    size_match = SIZE_PATTERN.search(text)
    size = size_match.group(1).replace(" ", "").upper() if size_match else None

    lengths: List[int] = []
    if "1 mtr" in text or "1m" in text or "1 meter" in text or "1000" in text:
        lengths.append(1000)
    for m in LENGTH_PATTERN.finditer(text):
        val = int(m.group(1))
        if val in KNOWN_LENGTHS:
            lengths.append(val)

    material_hint = None
    if any(w in text for w in ["ss304", "ss 304", "stainless"]) or re.search(
        r"\bss\b", text
    ):
        material_hint = "Stainless Steel"
    elif any(w in text for w in ["8.8", "high tensile", "carbon"]) or re.search(
        r"\bht\b", text
    ):
        material_hint = "Carbon Steel"
    elif any(w in text for w in ["4.6", "mild"]) or re.search(r"\bms\b", text):
        material_hint = "Mild Steel"
    elif "12.9" in text or "alloy" in text:
        material_hint = "Alloy Steel"

    return {
        "norm": _norm(raw_name),
        "size": size,
        "lengths": sorted(set(lengths)),
        "material_hint": material_hint,
    }


def _match_category_or_nickname(
    product: Product, query_norm: str
) -> Optional[str]:
    """Return 'category' or 'nickname' if query references this product's type."""
    cat_norm = _norm(product.category)
    if cat_norm and cat_norm in query_norm:
        return "category"
    for nick in product.get_nicknames():
        nick_norm = _norm(nick)
        if nick_norm and (
            re.search(rf"\b{re.escape(nick_norm)}\b", query_norm)
            or nick_norm == query_norm
        ):
            return "nickname"
    return None


def _validate_qty_and_unit(
    product: Product,
    raw_name: str,
    quantity: Optional[float],
    raw_unit: Optional[str],
    confidence: Optional[float],
    notes: Optional[str],
) -> Dict[str, Any]:
    """Validate quantity and unit strictly against product.valid_units."""
    norm_unit = normalize_unit(raw_unit)
    valid_units = product.get_valid_units()

    if quantity is None or float(quantity) <= 0:
        status = "Needs Review"
        msg = "Quantity is missing or must be greater than 0."
    elif not norm_unit:
        status = "Needs Review"
        msg = f"Unit is missing. Valid units: {', '.join(valid_units)}."
    elif norm_unit not in valid_units:
        status = "Invalid Unit"
        msg = (
            f"Unit '{raw_unit}' is not valid for {product.item_name}. "
            f"Allowed: {', '.join(valid_units)}."
        )
    else:
        status = "Valid"
        msg = f"Matched {product.sku}"

    return {
        "product_id": product.id,
        "product_name": product.item_name,
        "raw_product_name": raw_name,
        "sku": product.sku,
        "quantity": float(quantity) if quantity is not None else None,
        "unit": norm_unit,
        "notes": notes,
        "validation_status": status,
        "validation_message": msg,
        "confidence": confidence,
        "candidates": [],
        "missing_specs": [],
    }


def _to_candidate(product: Product, score: float) -> Dict[str, Any]:
    return {
        "id": product.id,
        "sku": product.sku,
        "item_name": product.item_name,
        "valid_units": product.get_valid_units(),
        "score": round(score, 4),
    }


def validate_item(
    item: Dict[str, Any], products: List[Product]
) -> Dict[str, Any]:
    """Validate a line item deterministically using strict matching priority.

    Priority:
      1. Exact SKU match
      2. Exact catalog item_name match
      3. Exact nickname / category match with sufficient distinguishing attributes
      4. Normalized product name match
      5. Fuzzy matching as suggestion only (never auto-assigns a SKU)
    """
    raw_name = (item.get("product_name") or "").strip()
    raw_sku = (item.get("sku") or "").strip()
    quantity = item.get("quantity")
    raw_unit = item.get("unit")
    norm_unit = normalize_unit(raw_unit)
    notes = item.get("notes")
    confidence = item.get("confidence")

    if not raw_name and not raw_sku:
        return {
            "product_id": None,
            "product_name": "Unspecified Product",
            "raw_product_name": "",
            "sku": None,
            "quantity": quantity,
            "unit": norm_unit,
            "notes": notes,
            "validation_status": "Unknown Product",
            "validation_message": "Product name is missing.",
            "confidence": confidence,
            "candidates": [],
            "missing_specs": ["product"],
        }

    query_norm = _norm(raw_name)

    # 1. Exact SKU match (via sku field or product_name containing exact SKU)
    for p in products:
        if (raw_sku and p.sku.lower() == raw_sku.lower()) or (
            raw_name and p.sku.lower() == raw_name.lower()
        ):
            return _validate_qty_and_unit(
                p, raw_name, quantity, raw_unit, confidence, notes
            )

    # 2. Exact catalog item_name match (normalized)
    for p in products:
        if _norm(p.item_name) == query_norm:
            return _validate_qty_and_unit(
                p, raw_name, quantity, raw_unit, confidence, notes
            )

    # 3. Attribute-based category / nickname matching
    tokens = _extract_tokens(raw_name)
    type_matches = [
        p for p in products if _match_category_or_nickname(p, query_norm) is not None
    ]

    if type_matches:
        # Filter by size if specified
        filtered = type_matches
        if tokens["size"]:
            size_filtered = [
                p for p in filtered if p.size.upper() == tokens["size"]
            ]
            if not size_filtered:
                return {
                    "product_id": None,
                    "product_name": raw_name,
                    "raw_product_name": raw_name,
                    "sku": None,
                    "quantity": float(quantity) if quantity is not None else None,
                    "unit": norm_unit,
                    "notes": notes,
                    "validation_status": "Unknown Product",
                    "validation_message": f"Size '{tokens['size']}' not found in catalog for '{raw_name}'.",
                    "confidence": confidence,
                    "candidates": [_to_candidate(p, 0.5) for p in type_matches[:6]],
                    "missing_specs": [],
                }
            filtered = size_filtered

        # Check whether matched category requires size or length
        needs_length = any(p.length_mm is not None for p in filtered)
        missing_specs: List[str] = []

        if not tokens["size"]:
            missing_specs.append("size")
        if needs_length and not tokens["lengths"]:
            missing_specs.append("length")

        if tokens["lengths"]:
            len_filtered = [
                p
                for p in filtered
                if p.length_mm is not None and p.length_mm in tokens["lengths"]
            ]
            if len_filtered:
                filtered = len_filtered
            elif needs_length:
                available_lens = sorted(
                    {p.length_mm for p in filtered if p.length_mm is not None}
                )
                return {
                    "product_id": None,
                    "product_name": raw_name,
                    "raw_product_name": raw_name,
                    "sku": None,
                    "quantity": float(quantity) if quantity is not None else None,
                    "unit": norm_unit,
                    "notes": notes,
                    "validation_status": "Unknown Product",
                    "validation_message": (
                        f"Requested length not found for '{raw_name}'. "
                        f"Available lengths (mm): {available_lens}."
                    ),
                    "confidence": confidence,
                    "candidates": [_to_candidate(p, 0.6) for p in filtered[:6]],
                    "missing_specs": [],
                }

        if tokens["material_hint"]:
            mat_filtered = [
                p for p in filtered if p.material == tokens["material_hint"]
            ]
            if mat_filtered:
                filtered = mat_filtered

        # Never guess missing size or length!
        if missing_specs:
            if "size" in missing_specs:
                msg = f"Size is missing for '{raw_name}'. Please specify size (e.g., M6, M8, M10, M12, M16)."
            else:
                avail = sorted(
                    {p.length_mm for p in filtered if p.length_mm is not None}
                )
                msg = f"Length is missing for '{raw_name}'. Available lengths: {', '.join(str(x) + ' mm' for x in avail)}."
            return {
                "product_id": None,
                "product_name": raw_name,
                "raw_product_name": raw_name,
                "sku": None,
                "quantity": float(quantity) if quantity is not None else None,
                "unit": norm_unit,
                "notes": notes,
                "validation_status": "Needs Review",
                "validation_message": msg,
                "confidence": confidence,
                "candidates": [_to_candidate(p, 0.75) for p in filtered[:8]],
                "missing_specs": missing_specs,
            }

        # Unique match when all distinguishing attributes narrow to 1 SKU
        if len(filtered) == 1:
            return _validate_qty_and_unit(
                filtered[0], raw_name, quantity, raw_unit, confidence, notes
            )

        # Multiple materials/finishes/categories remain -> Ambiguous Match
        return {
            "product_id": None,
            "product_name": raw_name,
            "raw_product_name": raw_name,
            "sku": None,
            "quantity": float(quantity) if quantity is not None else None,
            "unit": norm_unit,
            "notes": notes,
            "validation_status": "Ambiguous Match",
            "validation_message": (
                f"Multiple catalog variants match '{raw_name}'. "
                "Please select the exact material/grade SKU."
            ),
            "confidence": confidence,
            "candidates": [_to_candidate(p, 0.85) for p in filtered[:8]],
            "missing_specs": ["variant"],
        }

    # 4 & 5. Normalized / Fuzzy matching as suggestion ONLY (never auto-assigns SKU)
    fuzzy_scored: List[Tuple[float, Product]] = []
    for p in products:
        score = SequenceMatcher(None, query_norm, _norm(p.item_name)).ratio()
        if tokens["size"] and p.size.upper() == tokens["size"]:
            score += 0.12
        if score >= 0.52:
            fuzzy_scored.append((min(score, 0.95), p))

    fuzzy_scored.sort(key=lambda x: x[0], reverse=True)
    if fuzzy_scored:
        return {
            "product_id": None,
            "product_name": raw_name,
            "raw_product_name": raw_name,
            "sku": None,
            "quantity": float(quantity) if quantity is not None else None,
            "unit": norm_unit,
            "notes": notes,
            "validation_status": "Needs Review",
            "validation_message": f"Uncertain match for '{raw_name}'. Please select from suggested catalog items.",
            "confidence": confidence,
            "candidates": [_to_candidate(p, s) for s, p in fuzzy_scored[:6]],
            "missing_specs": ["confirmation"],
        }

    return {
        "product_id": None,
        "product_name": raw_name,
        "raw_product_name": raw_name,
        "sku": None,
        "quantity": float(quantity) if quantity is not None else None,
        "unit": norm_unit,
        "notes": notes,
        "validation_status": "Unknown Product",
        "validation_message": f"No catalog match found for '{raw_name}'.",
        "confidence": confidence,
        "candidates": [],
        "missing_specs": ["unknown"],
    }


def build_clarification_question(
    customer: Optional[Customer],
    customer_name_raw: Optional[str],
    delivery_date: Optional[str],
    validated_items: List[Dict[str, Any]],
    detected_language: str = "English",
    unreadable_sections: Optional[List[str]] = None,
) -> Optional[str]:
    """Generate one concise combined clarification question for missing/unclear details."""
    parts: List[str] = []

    if customer is None:
        if customer_name_raw:
            parts.append(f"confirm the registered customer for '{customer_name_raw}'")
        else:
            parts.append("confirm the customer name or customer ID")

    if not delivery_date:
        parts.append("confirm the delivery date")

    for item in validated_items:
        st = item["validation_status"]
        name = item["raw_product_name"] or item["product_name"]
        missing_specs = item.get("missing_specs") or []

        if "size" in missing_specs:
            parts.append(f"specify the size for '{name}'")
        elif "length" in missing_specs:
            parts.append(f"specify which length you need for '{name}'")
        elif st == "Unknown Product":
            parts.append(f"specify the exact catalog product/size for '{name}'")
        elif st == "Ambiguous Match":
            cands = ", ".join(c["item_name"] for c in item.get("candidates", [])[:3])
            parts.append(
                f"confirm the exact variant for '{name}'"
                + (f" (e.g., {cands})" if cands else "")
            )
        elif st == "Invalid Unit":
            parts.append(
                f"provide a valid unit for '{item['product_name']}' ({item['validation_message']})"
            )
        elif st == "Needs Review":
            parts.append(
                f"confirm the catalog product, quantity, or unit for '{name}'"
            )

    if unreadable_sections:
        parts.append(
            f"clarify unclear document text ({'; '.join(unreadable_sections[:2])})"
        )

    if not parts:
        return None

    lang = (customer.preferred_language if customer else None) or detected_language
    joined = "; ".join(parts)
    if lang == "Hindi":
        return f"Kripya order confirm karne ke liye yeh details batayein: {joined}."
    if lang == "Telugu":
        return f"Dayachesi order confirm cheyadaniki ee vivaralu cheppandi: {joined}."
    return f"Please {joined}."
