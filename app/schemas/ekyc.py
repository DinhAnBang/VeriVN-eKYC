from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class QualityCheckResult(BaseModel):
    """Quantitative image quality assessment results for blur, glare, and moire."""

    passed: bool
    laplacian_var: float | None = None
    glare_ratio: float | None = None
    moire_score: float | None = None
    error_codes: list[str] = Field(default_factory=list)


class OcrExtractedFields(BaseModel):
    """Structured identity fields parsed from OCR and cross-checked with QR."""

    id_number: str | None = None
    full_name: str | None = None
    date_of_birth: str | None = None
    gender: str | None = None
    place_of_origin: str | None = None
    place_of_residence: str | None = None
    expiry_date: str | None = None
    qr_raw: str | None = None
    qr_matched: bool | None = None
    rule_errors: list[str] = Field(default_factory=list)


class FaceVerificationResult(BaseModel):
    """Face liveness and 1:1 face matching output."""

    liveness_passed: bool | None = None
    liveness_score: float | None = None
    face_matched: bool | None = None
    face_score: float | None = None
    threshold: float | None = None
    error_codes: list[str] = Field(default_factory=list)


class EkycVerifyResponse(BaseModel):
    """Response returned by POST /api/v1/ekyc/verify."""

    session_id: UUID
    status: str  # PASS | RETRY | REVIEW | REJECT
    error_codes: list[str] = Field(default_factory=list)
    quality: QualityCheckResult | None = None
    ocr: OcrExtractedFields | None = None
    face: FaceVerificationResult | None = None
    latency_ms: float


class EkycSessionDetailResponse(BaseModel):
    """Detailed session view returned by GET /api/v1/ekyc/{session_id}."""

    session_id: UUID
    status: str
    quality_result: dict[str, Any] | None = None
    ocr_result: dict[str, Any] | None = None
    face_result: dict[str, Any] | None = None
    error_codes: list[str] | None = None
    latency_ms: float | None = None
    created_at: datetime
