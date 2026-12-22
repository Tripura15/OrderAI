"""Document upload validation, PDF text extraction, and image OCR via Gemini."""

import io
import json
from pathlib import Path
from typing import Any, Dict, Tuple
import uuid

from google import genai
from google.genai import types
from PIL import Image
from pypdf import PdfReader

from backend.app.core.config import BACKEND_DIR, settings


UPLOAD_DIR = BACKEND_DIR / "uploads"
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".pdf"}
MIME_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".pdf": "application/pdf",
}


class DocumentValidationError(ValueError):
    """Raised when an uploaded file fails type, size, or readability checks."""


class OcrServiceError(RuntimeError):
    """Raised when OCR/AI document reading fails."""


def save_upload(filename: str, content: bytes) -> Tuple[Path, str]:
    """Validate and persist an uploaded image or PDF into backend/uploads/."""
    if not filename:
        raise DocumentValidationError("Uploaded file must have a filename.")

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise DocumentValidationError(
            f"Unsupported file type '{ext}'. Allowed types: JPG, JPEG, PNG, PDF."
        )

    if not content:
        raise DocumentValidationError("Uploaded file is empty.")

    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise DocumentValidationError(
            f"File exceeds maximum size of {settings.max_upload_size_mb} MB."
        )

    if ext in {".jpg", ".jpeg", ".png"}:
        try:
            with Image.open(io.BytesIO(content)) as img:
                img.verify()
        except Exception as exc:
            raise DocumentValidationError(
                "Uploaded image is corrupted or unreadable."
            ) from exc

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid.uuid4().hex[:12]}_{Path(filename).name}"
    dest = UPLOAD_DIR / safe_name
    dest.write_bytes(content)
    return dest, ext


def _gemini_ocr(content: bytes, mime_type: str) -> Dict[str, Any]:
    """Use Gemini multimodal to transcribe handwritten/scanned order documents."""
    if not settings.gemini_api_key or settings.gemini_api_key == "your_gemini_api_key_here":
        raise OcrServiceError(
            "GEMINI_API_KEY is not configured. Cannot run OCR on image/scanned PDF."
        )

    prompt = (
        "You are an OCR assistant for an industrial fasteners distributor. "
        "Transcribe ALL text visible in this order document or handwritten note accurately, "
        "preserving original language (English, Hindi, Telugu, or mixed), numbers, units, "
        "product names, customer names, and dates.\n"
        "If any part is blurry, crossed out, or hard to read, do NOT guess—list it in "
        "unreadable_sections.\n"
        "Return strict JSON with keys:\n"
        "- extracted_text (string): full transcribed text\n"
        "- is_readable (boolean): false if the image is blank/completely illegible\n"
        "- unreadable_sections (array of strings): any uncertain or illegible parts\n"
        "- ocr_confidence (number 0..1)"
    )

    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=[
                types.Part.from_bytes(data=content, mime_type=mime_type),
                prompt,
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.1,
            ),
        )
        data = json.loads(response.text or "{}")
        return {
            "extracted_text": (data.get("extracted_text") or "").strip(),
            "is_readable": bool(data.get("is_readable", True)),
            "unreadable_sections": data.get("unreadable_sections") or [],
            "ocr_confidence": float(data.get("ocr_confidence") or 0.0),
        }
    except Exception as exc:
        raise OcrServiceError(f"OCR processing failed: {exc}") from exc


def extract_document_text(file_path: Path, ext: str, content: bytes) -> Dict[str, Any]:
    """Extract text from PDF (pypdf + Gemini fallback) or Image (Gemini OCR)."""
    if ext == ".pdf":
        try:
            reader = PdfReader(io.BytesIO(content))
            pages_text = [page.extract_text() or "" for page in reader.pages]
            text = "\n".join(p.strip() for p in pages_text if p.strip()).strip()
        except Exception as exc:
            raise DocumentValidationError(
                f"Unable to read PDF document: {exc}"
            ) from exc

        if text:
            return {
                "extracted_text": text,
                "is_readable": True,
                "unreadable_sections": [],
                "ocr_confidence": 0.98,
                "extraction_method": "pypdf",
            }

        # Scanned PDF without embedded text -> Gemini multimodal OCR
        ocr_res = _gemini_ocr(content, MIME_TYPES[ext])
        ocr_res["extraction_method"] = "gemini_pdf_ocr"
        return ocr_res

    ocr_res = _gemini_ocr(content, MIME_TYPES[ext])
    ocr_res["extraction_method"] = "gemini_image_ocr"
    return ocr_res
