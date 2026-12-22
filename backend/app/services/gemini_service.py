"""Gemini AI structured order extraction and follow-up/clarification parsing."""

import json
import time
from typing import Any, Dict, List

from google import genai
from google.genai import types

from backend.app.core.config import settings


class AIServiceError(RuntimeError):
    """Raised when Gemini API is unavailable or returns invalid output."""


def _generate_json_with_retry(contents: Any, max_retries: int = 3) -> Dict[str, Any]:
    """Call Gemini with brief backoff on transient 503/429 spikes."""
    client = genai.Client(api_key=settings.gemini_api_key)
    last_exc: Exception | None = None
    for attempt in range(max_retries):
        try:
            response = client.models.generate_content(
                model=settings.gemini_model,
                contents=contents,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.1,
                ),
            )
            data = json.loads((response.text or "").strip())
            if not isinstance(data, dict):
                raise ValueError("Gemini did not return a JSON object.")
            return data
        except Exception as exc:
            last_exc = exc
            msg = str(exc)
            if ("503" in msg or "429" in msg or "UNAVAILABLE" in msg) and attempt < max_retries - 1:
                time.sleep(2.0 * (attempt + 1))
                continue
            raise
    raise last_exc or RuntimeError("Gemini call failed.")


def extract_order_with_gemini(
    message_text: str,
    customer_companies: List[str],
    catalog_categories: List[str],
    nicknames_hint: List[str],
) -> Dict[str, Any]:
    """Extract structured B2B order fields from raw multilingual customer text."""
    if not message_text or not message_text.strip():
        raise ValueError("Customer message cannot be empty.")

    if not settings.gemini_api_key or settings.gemini_api_key == "your_gemini_api_key_here":
        raise AIServiceError(
            "GEMINI_API_KEY is not configured in backend environment."
        )

    system_prompt = (
        "You are an AI order intake parser for an industrial fasteners B2B distributor.\n"
        f"Reference Date: {settings.reference_date} (Tuesday, 22 December 2026).\n"
        "Resolve all relative dates (e.g. 'tomorrow', 'kal', 'repu', 'Friday') into YYYY-MM-DD "
        "using the Reference Date. If no date is mentioned, return null.\n\n"
        "Supported languages: English, Hindi, Telugu, and informal mixed-language WhatsApp text.\n"
        "Rules:\n"
        "1. Extract customer_name or customer_id ONLY if explicitly mentioned; otherwise null.\n"
        "2. Extract all line items with raw product_name (preserving customer wording and size/material/grade if given), "
        "quantity (number or null), unit (string or null, e.g. nos, box, pkt, kg, mtr), notes, and confidence (0..1).\n"
        "3. NEVER invent missing quantities, units, sizes, or customer names.\n"
        "4. List missing or ambiguous details in missing_fields and uncertain_fields.\n"
        "5. Detect the primary language of the message ('English', 'Hindi', or 'Telugu').\n\n"
        f"Known customer companies: {', '.join(customer_companies)}\n"
        f"Catalog categories: {', '.join(catalog_categories)}\n"
        f"Common nicknames: {', '.join(nicknames_hint)}\n\n"
        "Return strict JSON matching this schema:\n"
        "{\n"
        '  "customer_name": string | null,\n'
        '  "customer_id": string | null,\n'
        '  "detected_language": "English" | "Hindi" | "Telugu",\n'
        '  "delivery_date": "YYYY-MM-DD" | null,\n'
        '  "delivery_notes": string | null,\n'
        '  "items": [\n'
        "    {\n"
        '      "product_name": string,\n'
        '      "sku": string | null,\n'
        '      "quantity": number | null,\n'
        '      "unit": string | null,\n'
        '      "notes": string | null,\n'
        '      "confidence": number\n'
        "    }\n"
        "  ],\n"
        '  "missing_fields": [string],\n'
        '  "uncertain_fields": [string]\n'
        "}"
    )

    try:
        data = _generate_json_with_retry(
            [system_prompt, f"Customer Message:\n{message_text.strip()}"]
        )
        data.setdefault("items", [])
        data.setdefault("missing_fields", [])
        data.setdefault("uncertain_fields", [])
        data.setdefault("detected_language", "English")
        return data
    except Exception as exc:
        raise AIServiceError(f"Gemini extraction failed: {exc}") from exc


def parse_follow_up_with_gemini(
    follow_up_text: str,
    order_context: Dict[str, Any],
    customer_companies: List[str],
    is_clarification_reply: bool = False,
) -> Dict[str, Any]:
    """Parse a customer clarification reply or follow-up message against an existing draft order."""
    if not follow_up_text or not follow_up_text.strip():
        raise ValueError("Message cannot be empty.")

    if not settings.gemini_api_key or settings.gemini_api_key == "your_gemini_api_key_here":
        raise AIServiceError(
            "GEMINI_API_KEY is not configured in backend environment."
        )

    mode_label = "clarification reply" if is_clarification_reply else "follow-up instruction"
    system_prompt = (
        f"You are an AI order update parser handling a customer {mode_label} for an existing B2B fastener order.\n"
        f"Reference Date: {settings.reference_date} (Tuesday, 22 December 2026).\n"
        "Resolve relative dates (e.g. 'Friday', 'tomorrow', 'kal', 'repu') into YYYY-MM-DD.\n"
        "Supported languages: English, Hindi, Telugu, and mixed-language WhatsApp messages.\n"
        "Examples:\n"
        "- 'M10 kakunda M12 kavali' -> replace/update M10 item specification to M12.\n"
        "- 'Quantity 50 nunchi 100 cheyyi' -> update quantity from 50 to 100.\n"
        "- 'Change quantity to 100' when multiple items exist and none is named -> set is_ambiguous=true.\n"
        "- Contradictory instructions in the same message (e.g. 'make bolts 100 and also 50' or 'remove bolts and add 50 bolts') -> set is_conflicting=true.\n\n"
        f"Known customer companies: {', '.join(customer_companies)}\n"
        f"Current Order State:\n{json.dumps(order_context, ensure_ascii=False)}\n\n"
        "Rules:\n"
        "1. Only propose changes explicitly requested by the customer. Preserve unrelated fields.\n"
        "2. NEVER guess missing length, size, material, or unit.\n"
        "3. For item operations, reference target_item_index (0-based index from Current Order State.items) when modifying/removing an existing item.\n"
        "4. Return strict JSON:\n"
        "{\n"
        '  "detected_intent": "clarification_reply" | "quantity_update" | "add_item" | "remove_item" | "replace_item" | "delivery_update" | "customer_update" | "multiple_updates" | "ambiguous" | "conflicting",\n'
        '  "detected_language": "English" | "Hindi" | "Telugu",\n'
        '  "is_ambiguous": boolean,\n'
        '  "is_conflicting": boolean,\n'
        '  "conflict_or_ambiguity_reason": string | null,\n'
        '  "customer_name": string | null,\n'
        '  "customer_id": string | null,\n'
        '  "delivery_date": "YYYY-MM-DD" | null,\n'
        '  "delivery_notes": string | null,\n'
        '  "item_operations": [\n'
        "    {\n"
        '      "action": "update" | "add" | "remove",\n'
        '      "target_item_index": integer | null,\n'
        '      "product_name": string | null,\n'
        '      "sku": string | null,\n'
        '      "quantity": number | null,\n'
        '      "unit": string | null,\n'
        '      "notes": string | null\n'
        "    }\n"
        "  ]\n"
        "}"
    )

    try:
        data = _generate_json_with_retry(
            [system_prompt, f"Customer Message:\n{follow_up_text.strip()}"]
        )
        data.setdefault("item_operations", [])
        data.setdefault("is_ambiguous", False)
        data.setdefault("is_conflicting", False)
        data.setdefault("detected_intent", "clarification_reply" if is_clarification_reply else "multiple_updates")
        data.setdefault("detected_language", "English")
        return data
    except Exception as exc:
        raise AIServiceError(f"Gemini follow-up parsing failed: {exc}") from exc
