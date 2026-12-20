"""Vietnamese OCR extraction, keyword/regex parsing, and rule checks (Stage 1.4)."""

from typing import Any

from app.schemas.ekyc import OcrExtractedFields


def extract_and_validate_ocr(
    card_image: Any,
    qr_fields: dict[str, str] | None = None,
) -> OcrExtractedFields:
    """Run OCR on a warped card, parse fields, validate rules, and cross-check QR."""
    raise NotImplementedError("Implemented in Stage 1.4")
