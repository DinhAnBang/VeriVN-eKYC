"""End-to-end deterministic Stage 1 eKYC orchestration pipeline (Stage 1.5)."""

from typing import Any


def run_ekyc_pipeline(
    front_image: Any,
    back_image: Any | None = None,
    selfie_image: Any | None = None,
) -> dict[str, Any]:
    """Run card warp -> quality -> QR/OCR/rules -> face check and decide status."""
    raise NotImplementedError("Implemented in Stage 1.5")
