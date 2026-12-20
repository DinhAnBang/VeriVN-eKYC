"""Card detection and ISO/IEC 7810 ID-1 perspective warp (Stage 1.2)."""

from dataclasses import dataclass

import cv2
import numpy as np

TARGET_WIDTH = 1000
TARGET_HEIGHT = 630

# Standard ID-1 ratio is ~1.586 (85.6mm / 53.98mm). Allow tilt tolerance.
MIN_ASPECT_RATIO = 1.25
MAX_ASPECT_RATIO = 2.05
MIN_AREA_RATIO = 0.10
MAX_AREA_RATIO = 0.95
BORDER_MARGIN_PX = 8


@dataclass
class CardDetectionResult:
    """Result of locating and warping the ID card onto a normalized plane."""

    found: bool
    warped_image: np.ndarray | None = None
    corners: np.ndarray | None = None
    error_code: str | None = None


def _order_corners(points: np.ndarray) -> np.ndarray:
    """Order 4 points as: top-left, top-right, bottom-right, bottom-left."""
    pts = points.reshape(4, 2).astype(np.float32)
    ordered = np.zeros((4, 2), dtype=np.float32)

    coord_sum = pts.sum(axis=1)
    coord_diff = np.diff(pts, axis=1).reshape(4)

    ordered[0] = pts[np.argmin(coord_sum)]   # top-left
    ordered[2] = pts[np.argmax(coord_sum)]   # bottom-right
    ordered[1] = pts[np.argmin(coord_diff)]  # top-right
    ordered[3] = pts[np.argmax(coord_diff)]  # bottom-left
    return ordered


def _touches_image_border(points: np.ndarray, width: int, height: int) -> bool:
    """Return True if any corner lies on or right next to the image border."""
    xs = points[:, 0]
    ys = points[:, 1]
    return bool(
        np.any(xs <= BORDER_MARGIN_PX)
        or np.any(xs >= width - 1 - BORDER_MARGIN_PX)
        or np.any(ys <= BORDER_MARGIN_PX)
        or np.any(ys >= height - 1 - BORDER_MARGIN_PX)
    )


def _is_valid_id1_ratio(ordered_pts: np.ndarray) -> bool:
    """Check whether the detected quad matches an ID-1 card aspect ratio."""
    tl, tr, br, bl = ordered_pts
    top_w = float(np.linalg.norm(tr - tl))
    bot_w = float(np.linalg.norm(br - bl))
    left_h = float(np.linalg.norm(bl - tl))
    right_h = float(np.linalg.norm(br - tr))

    avg_w = (top_w + bot_w) / 2.0
    avg_h = (left_h + right_h) / 2.0
    if avg_w < 50 or avg_h < 50:
        return False

    ratio = max(avg_w, avg_h) / min(avg_w, avg_h)
    return MIN_ASPECT_RATIO <= ratio <= MAX_ASPECT_RATIO


def _build_edge_candidates(gray: np.ndarray) -> list[np.ndarray]:
    """Generate binary edge/mask candidates to handle clean, blurry, and moire scenes."""
    # Stronger blur first helps suppress moire ripples while preserving card borders.
    blurred = cv2.GaussianBlur(gray, (9, 9), 0)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))

    canny_edges = cv2.Canny(blurred, 35, 110)
    canny_closed = cv2.morphologyEx(canny_edges, cv2.MORPH_CLOSE, kernel, iterations=2)

    _, otsu_thresh = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    otsu_closed = cv2.morphologyEx(otsu_thresh, cv2.MORPH_CLOSE, kernel, iterations=2)

    return [canny_closed, otsu_closed]


def _find_best_quad(image: np.ndarray) -> tuple[np.ndarray | None, bool]:
    """Find the largest 4-corner card contour and report if it is cropped."""
    height, width = image.shape[:2]
    image_area = float(width * height)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    if float(np.std(gray)) < 3.0:
        return None, False

    cropped_detected = False

    for mask in _build_edge_candidates(gray):
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        contours = sorted(contours, key=cv2.contourArea, reverse=True)[:5]

        for contour in contours:
            area = cv2.contourArea(contour)
            if area < image_area * MIN_AREA_RATIO or area >= image_area * MAX_AREA_RATIO:
                continue

            perimeter = cv2.arcLength(contour, True)
            approx = cv2.approxPolyDP(contour, 0.02 * perimeter, True)

            if len(approx) != 4 or not cv2.isContourConvex(approx):
                # A large contour touching the border with >4 vertices is often a clipped card.
                x, y, bw, bh = cv2.boundingRect(contour)
                box_pts = np.float32([[x, y], [x + bw, y], [x + bw, y + bh], [x, y + bh]])
                if _touches_image_border(box_pts, width, height):
                    cropped_detected = True
                continue

            ordered = _order_corners(approx)
            if _touches_image_border(ordered, width, height):
                cropped_detected = True
                continue

            if _is_valid_id1_ratio(ordered):
                return ordered, False

    return None, cropped_detected


def _warp_perspective(image: np.ndarray, ordered_pts: np.ndarray) -> np.ndarray:
    """Warp the 4 ordered card corners into a flat 1000x630 landscape card."""
    tl, tr, br, bl = ordered_pts
    width_top = np.linalg.norm(tr - tl)
    height_left = np.linalg.norm(bl - tl)

    # Rotate 90 deg in destination if the user photographed the card vertically.
    if height_left > width_top:
        src_pts = np.float32([tr, br, bl, tl])
    else:
        src_pts = ordered_pts

    dst_pts = np.float32(
        [
            [0, 0],
            [TARGET_WIDTH - 1, 0],
            [TARGET_WIDTH - 1, TARGET_HEIGHT - 1],
            [0, TARGET_HEIGHT - 1],
        ]
    )
    matrix = cv2.getPerspectiveTransform(src_pts, dst_pts)
    return cv2.warpPerspective(image, matrix, (TARGET_WIDTH, TARGET_HEIGHT))


def detect_and_warp_card(image: np.ndarray | None) -> CardDetectionResult:
    """Detect the 4 corners of an ID card and apply perspective warp.

    Returns:
        CardDetectionResult with warped 1000x630 card image, or error_code:
        - ERR_CARD_NOT_FOUND: No valid ID-1 card frame found.
        - ERR_CARD_CROPPED: Card touches image border or has clipped corners.
    """
    if image is None or image.size == 0:
        return CardDetectionResult(found=False, error_code="ERR_CARD_NOT_FOUND")

    corners, is_cropped = _find_best_quad(image)
    if corners is None:
        error = "ERR_CARD_CROPPED" if is_cropped else "ERR_CARD_NOT_FOUND"
        return CardDetectionResult(found=False, error_code=error)

    warped = _warp_perspective(image, corners)
    return CardDetectionResult(found=True, warped_image=warped, corners=corners)
