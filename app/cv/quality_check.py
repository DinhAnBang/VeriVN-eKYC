"""Image quality checks for blur, glare, and screen moire patterns (Stage 1.3)."""

from typing import Any

from app.schemas.ekyc import QualityCheckResult


def check_image_quality(card_image: Any) -> QualityCheckResult:
    """Evaluate blur (Laplacian), glare ratio, and 2D-FFT moire score."""
    raise NotImplementedError("Implemented in Stage 1.3")
