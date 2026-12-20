"""Face detection, liveness anti-spoofing, and 1:1 ArcFace matching (Stage 1.5)."""

from typing import Any

from app.schemas.ekyc import FaceVerificationResult


def verify_face(
    card_image: Any,
    selfie_image: Any | None = None,
) -> FaceVerificationResult:
    """Verify selfie liveness and match against the portrait on the ID card."""
    raise NotImplementedError("Implemented in Stage 1.5")
