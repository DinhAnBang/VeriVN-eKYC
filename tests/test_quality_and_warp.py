"""Unit tests for card detection, perspective warp, and quality checks (Stage 1.2 & 1.3)."""

import cv2
import numpy as np

from app.cv.card_detector import TARGET_HEIGHT, TARGET_WIDTH, detect_and_warp_card


def _make_blank_scene_with_card(offset_x: int = 180, offset_y: int = 140) -> np.ndarray:
    """Create a dark background with a white tilted ID-1 card rectangle."""
    scene = np.full((800, 1200, 3), 45, dtype=np.uint8)
    card = np.full((440, 700, 3), 235, dtype=np.uint8)
    cv2.rectangle(card, (20, 20), (679, 419), (40, 90, 150), 4)

    y1, x1 = max(offset_y, 0), max(offset_x, 0)
    y2, x2 = min(offset_y + 440, 800), min(offset_x + 700, 1200)
    cy1, cx1 = y1 - offset_y, x1 - offset_x
    cy2, cx2 = cy1 + (y2 - y1), cx1 + (x2 - x1)
    scene[y1:y2, x1:x2] = card[cy1:cy2, cx1:cx2]
    return scene


def test_detect_and_warp_valid_card() -> None:
    """Valid card inside scene should warp cleanly to 1000x630."""
    scene = _make_blank_scene_with_card(offset_x=220, offset_y=160)
    result = detect_and_warp_card(scene)

    assert result.found is True
    assert result.error_code is None
    assert result.warped_image is not None
    assert result.warped_image.shape == (TARGET_HEIGHT, TARGET_WIDTH, 3)


def test_detect_card_cropped_at_border() -> None:
    """Card cut off at the right border should return ERR_CARD_CROPPED."""
    scene = _make_blank_scene_with_card(offset_x=780, offset_y=160)
    result = detect_and_warp_card(scene)

    assert result.found is False
    assert result.error_code == "ERR_CARD_CROPPED"


def test_detect_card_not_found_on_empty_image() -> None:
    """Uniform blank image with no card should return ERR_CARD_NOT_FOUND."""
    blank = np.full((600, 800, 3), 80, dtype=np.uint8)
    result = detect_and_warp_card(blank)

    assert result.found is False
    assert result.error_code == "ERR_CARD_NOT_FOUND"
