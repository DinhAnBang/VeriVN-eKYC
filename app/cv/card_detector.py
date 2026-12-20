"""Card detection and ISO/IEC 7810 ID-1 perspective warp (Stage 1.2)."""

from dataclasses import dataclass
from typing import Any


@dataclass
class CardDetectionResult:
    """Result of locating and warping the ID card onto a normalized plane."""

    found: bool
    warped_image: Any | None = None
    error_code: str | None = None


def detect_and_warp_card(image: Any) -> CardDetectionResult:
    """Detect the 4 corners of an ID card and apply perspective warp."""
    raise NotImplementedError("Implemented in Stage 1.2")
