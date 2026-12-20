"""QR code reader and pipe-delimited identity payload parser (Stage 1.4)."""

from typing import Any


def read_and_parse_qr(image: Any) -> dict[str, str] | None:
    """Decode a card QR code and parse its pipe-delimited fields."""
    raise NotImplementedError("Implemented in Stage 1.4")
