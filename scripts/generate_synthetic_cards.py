"""Generate synthetic Vietnamese sample ID cards (front + back) and ground-truth labels (Stage 1.1).

Creates safe, non-official sample ID cards ("VERIVN LAB — SYNTHETIC SAMPLE ID")
with Vietnamese diacritics, pipe-delimited QR codes, stylized portraits,
simulated chip & fingerprint boxes, ICAO 9303 TD1 MRZ lines, and five realistic
image conditions on desk backgrounds:
  1. clean
  2. blur
  3. glare
  4. moire
  5. cropped_or_skewed
"""

from __future__ import annotations

import argparse
import json
import math
import random
import shutil
import sys
import unicodedata
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from pathlib import Path

import cv2
import numpy as np
import qrcode
from faker import Faker
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

CARD_WIDTH = 1000
CARD_HEIGHT = 630
SCENE_WIDTH = 1400
SCENE_HEIGHT = 960

CATEGORIES = ("clean", "blur", "glare", "moire", "cropped_or_skewed")

PROVINCES = (
    "Hà Nội",
    "TP. Hồ Chí Minh",
    "Đà Nẵng",
    "Hải Phòng",
    "Cần Thơ",
    "Nghệ An",
    "Thanh Hóa",
    "Thừa Thiên Huế",
    "Bình Dương",
    "Đồng Nai",
    "Quảng Ninh",
    "Khánh Hòa",
)

STREETS = (
    "Nguyễn Trãi",
    "Lê Lợi",
    "Trần Hưng Đạo",
    "Lý Thường Kiệt",
    "Hai Bà Trưng",
    "Hoàng Quốc Việt",
    "Cầu Giấy",
    "Phạm Văn Đồng",
    "Điện Biên Phủ",
    "Nguyễn Văn Linh",
)

WARDS = (
    "Phường Bến Nghé",
    "Phường Dịch Vọng",
    "Phường Thanh Xuân Trung",
    "Phường Hải Châu I",
    "Phường Lê Chân",
    "Phường Tân Phú",
    "Phường Hòa Cường Bắc",
    "Phường Xuân Thủy",
)

IDENTIFYING_FEATURES = (
    "Nốt ruồi C: 2cm dưới sau đuôi mắt phải",
    "Nốt ruồi C: 1.5cm trên cánh mũi trái",
    "Sẹo chấm C: 1cm sau đuôi lông mày trái",
    "Nốt ruồi C: 3cm dưới khóe miệng phải",
    "Không có đặc điểm nhận dạng đặc biệt",
)


@dataclass
class SyntheticPerson:
    """Ground-truth fields encoded on a synthetic two-sided sample ID card."""

    id_number: str
    old_id_number: str
    full_name: str
    date_of_birth: str
    gender: str
    nationality: str
    place_of_origin: str
    place_of_residence: str
    issue_date: str
    expiry_date: str
    identifying_feature: str
    qr_raw: str
    mrz_lines: list[str]


@dataclass
class FontPack:
    """TrueType fonts supporting full Vietnamese Unicode diacritics and monospace MRZ."""

    title: ImageFont.FreeTypeFont
    subtitle: ImageFont.FreeTypeFont
    label: ImageFont.FreeTypeFont
    value: ImageFont.FreeTypeFont
    value_bold: ImageFont.FreeTypeFont
    small: ImageFont.FreeTypeFont
    mrz: ImageFont.FreeTypeFont


def _resolve_font_path(candidates: tuple[str, ...]) -> str | None:
    for candidate in candidates:
        if Path(candidate).exists():
            return candidate
    return None


def _load_fonts() -> FontPack:
    regular = _resolve_font_path(
        (
            r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        )
    )
    bold = _resolve_font_path(
        (
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        )
    )
    mono = _resolve_font_path(
        (
            r"C:\Windows\Fonts\consolab.ttf",
            r"C:\Windows\Fonts\courbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        )
    )
    if regular is None or bold is None or mono is None:
        raise FileNotFoundError("Required Vietnamese/monospace TrueType fonts not found on system.")

    return FontPack(
        title=ImageFont.truetype(bold, 31),
        subtitle=ImageFont.truetype(regular, 17),
        label=ImageFont.truetype(regular, 18),
        value=ImageFont.truetype(regular, 23),
        value_bold=ImageFont.truetype(bold, 26),
        small=ImageFont.truetype(regular, 15),
        mrz=ImageFont.truetype(mono, 32),
    )


def _strip_vietnamese_accents(text: str) -> str:
    replaced = text.replace("Đ", "D").replace("đ", "d")
    normalized = unicodedata.normalize("NFD", replaced)
    return "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")


def _mrz_check_digit(value: str) -> str:
    weights = (7, 3, 1)
    total = 0
    for idx, ch in enumerate(value):
        if ch.isdigit():
            val = int(ch)
        elif "A" <= ch <= "Z":
            val = ord(ch) - ord("A") + 10
        else:
            val = 0
        total += val * weights[idx % 3]
    return str(total % 10)


def _build_td1_mrz(
    id_number: str,
    dob: date,
    gender: str,
    expiry: date,
    full_name: str,
) -> list[str]:
    """Build 3-line ICAO 9303 TD1 MRZ strings (30 chars each)."""
    doc_num = id_number[:12]
    doc_cd = _mrz_check_digit(doc_num)
    line1 = f"IDVNM{doc_num}{doc_cd}{'<' * 12}"[:30]

    dob_mrz = dob.strftime("%y%m%d")
    dob_cd = _mrz_check_digit(dob_mrz)
    sex_char = "M" if gender == "Nam" else "F"
    exp_mrz = expiry.strftime("%y%m%d")
    exp_cd = _mrz_check_digit(exp_mrz)
    composite = f"{doc_num}{doc_cd}{dob_mrz}{dob_cd}{exp_mrz}{exp_cd}"
    comp_cd = _mrz_check_digit(composite)
    line2 = f"{dob_mrz}{dob_cd}{sex_char}{exp_mrz}{exp_cd}VNM{'<' * 11}{comp_cd}"[:30]

    ascii_name = _strip_vietnamese_accents(full_name).upper().strip()
    parts = [p for p in ascii_name.split() if p]
    if len(parts) >= 2:
        # Format SURNAME<<GIVEN<NAMES
        name_field = f"{parts[-1]}<<{'<'.join(parts[:-1])}"
    else:
        name_field = ascii_name.replace(" ", "<")
    line3 = name_field.ljust(30, "<")[:30]
    return [line1, line2, line3]


def _generate_person(fake: Faker, rng: random.Random) -> SyntheticPerson:
    gender = rng.choice(["Nam", "Nữ"])
    full_name = (
        fake.name_male() if gender == "Nam" else fake.name_female()
    ).upper()

    dob_year = rng.randint(1975, 2005)
    dob = date(dob_year, rng.randint(1, 12), rng.randint(1, 28))
    issue_dt = date(2024, rng.randint(1, 12), rng.randint(1, 28))
    expiry_dt = issue_dt + timedelta(days=365 * 15)

    province_code = f"{rng.randint(1, 96):03d}"
    century_gender = "0" if dob_year < 2000 else "2"
    if gender == "Nữ":
        century_gender = "1" if dob_year < 2000 else "3"
    id_number = f"{province_code}{century_gender}{dob_year % 100:02d}{rng.randint(100000, 999999)}"
    old_id_number = f"{rng.randint(100000000, 999999999)}"

    origin_province = rng.choice(PROVINCES)
    res_province = rng.choice(PROVINCES)
    residence = f"Số {rng.randint(1, 240)} {rng.choice(STREETS)}, {rng.choice(WARDS)}, {res_province}"
    identifying_feature = rng.choice(IDENTIFYING_FEATURES)

    dob_str = dob.strftime("%d/%m/%Y")
    dob_compact = dob.strftime("%d%m%Y")
    issue_str = issue_dt.strftime("%d/%m/%Y")
    issue_compact = issue_dt.strftime("%d%m%Y")
    expiry_str = expiry_dt.strftime("%d/%m/%Y")

    qr_raw = "|".join(
        [
            id_number,
            old_id_number,
            full_name,
            dob_compact,
            gender,
            residence,
            issue_compact,
        ]
    )
    mrz_lines = _build_td1_mrz(id_number, dob, gender, expiry_dt, full_name)

    return SyntheticPerson(
        id_number=id_number,
        old_id_number=old_id_number,
        full_name=full_name,
        date_of_birth=dob_str,
        gender=gender,
        nationality="Việt Nam",
        place_of_origin=origin_province,
        place_of_residence=residence,
        issue_date=issue_str,
        expiry_date=expiry_str,
        identifying_feature=identifying_feature,
        qr_raw=qr_raw,
        mrz_lines=mrz_lines,
    )


def _draw_card_background() -> Image.Image:
    """Create a soft security-style synthetic card background (non-official)."""
    y_grid, x_grid = np.mgrid[0:CARD_HEIGHT, 0:CARD_WIDTH]
    base_r = 224 + 14 * np.sin(x_grid / 180.0)
    base_g = 238 + 10 * np.cos(y_grid / 150.0)
    base_b = 242 + 8 * np.sin((x_grid + y_grid) / 220.0)

    wave = 5.0 * np.sin(x_grid * 0.045 + 3.0 * np.sin(y_grid * 0.03))
    img_np = np.stack(
        [
            np.clip(base_r + wave, 0, 255),
            np.clip(base_g + wave * 0.8, 0, 255),
            np.clip(base_b - wave * 0.5, 0, 255),
        ],
        axis=-1,
    ).astype(np.uint8)
    return Image.fromarray(img_np, mode="RGB")


def _draw_synthetic_portrait(width: int, height: int, rng: random.Random) -> Image.Image:
    """Draw a stylized synthetic portrait placeholder inside the card photo box."""
    bg_colors = [(210, 226, 242), (222, 232, 240), (205, 222, 235)]
    skin_tones = [(235, 198, 170), (224, 183, 152), (242, 210, 186)]
    hair_colors = [(35, 30, 28), (52, 40, 32), (22, 22, 26)]
    shirt_colors = [(38, 78, 128), (52, 95, 78), (72, 68, 96), (48, 60, 78)]

    portrait = Image.new("RGB", (width, height), rng.choice(bg_colors))
    draw = ImageDraw.Draw(portrait)

    skin = rng.choice(skin_tones)
    hair = rng.choice(hair_colors)
    shirt = rng.choice(shirt_colors)

    cx = width // 2
    draw.ellipse([cx - 105, int(height * 0.68), cx + 105, int(height * 1.18)], fill=shirt)
    draw.rectangle([cx - 22, int(height * 0.56), cx + 22, int(height * 0.74)], fill=skin)
    draw.ellipse([cx - 64, int(height * 0.16), cx + 64, int(height * 0.60)], fill=hair)
    draw.ellipse([cx - 52, int(height * 0.22), cx + 52, int(height * 0.60)], fill=skin)
    draw.chord([cx - 54, int(height * 0.17), cx + 54, int(height * 0.42)], 180, 360, fill=hair)

    eye_y = int(height * 0.39)
    draw.ellipse([cx - 24, eye_y - 4, cx - 14, eye_y + 4], fill=(35, 35, 35))
    draw.ellipse([cx + 14, eye_y - 4, cx + 24, eye_y + 4], fill=(35, 35, 35))
    draw.arc([cx - 16, int(height * 0.47), cx + 16, int(height * 0.54)], 15, 165, fill=(155, 85, 80), width=3)

    draw.rectangle([0, 0, width - 1, height - 1], outline=(140, 160, 180), width=2)
    return portrait


def _draw_simulated_chip(draw: ImageDraw.ImageDraw, x: int, y: int, w: int = 128, h: int = 98) -> None:
    """Draw a simulated ISO contact chip pad (strictly synthetic graphic)."""
    draw.rounded_rectangle([x, y, x + w, y + h], radius=14, fill=(214, 178, 92), outline=(140, 108, 42), width=3)
    draw.line([(x + w // 3, y), (x + w // 3, y + h)], fill=(140, 108, 42), width=2)
    draw.line([(x + 2 * w // 3, y), (x + 2 * w // 3, y + h)], fill=(140, 108, 42), width=2)
    draw.line([(x, y + h // 3), (x + w // 3, y + h // 3)], fill=(140, 108, 42), width=2)
    draw.line([(x, y + 2 * h // 3), (x + w // 3, y + 2 * h // 3)], fill=(140, 108, 42), width=2)
    draw.line([(x + 2 * w // 3, y + h // 3), (x + w, y + h // 3)], fill=(140, 108, 42), width=2)
    draw.line([(x + 2 * w // 3, y + 2 * h // 3), (x + w, y + 2 * h // 3)], fill=(140, 108, 42), width=2)
    draw.rounded_rectangle([x + w // 3 + 6, y + 18, x + 2 * w // 3 - 6, y + h - 18], radius=8, outline=(140, 108, 42), width=2)


def _draw_synthetic_fingerprint(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int]) -> None:
    """Draw a synthetic concentric-ellipse placeholder inside a fingerprint box."""
    x0, y0, x1, y1 = box
    draw.rectangle([x0, y0, x1, y1], fill=(242, 246, 248), outline=(130, 150, 165), width=2)
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    for r in range(14, 72, 10):
        draw.arc([cx - int(r * 0.7), cy - r, cx + int(r * 0.7), cy + r], 20, 340, fill=(175, 190, 200), width=2)


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        bbox = draw.textbbox((0, 0), candidate, font=font)
        if bbox[2] - bbox[0] <= max_width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _render_card_front(person: SyntheticPerson, fonts: FontPack, rng: random.Random) -> Image.Image:
    card = _draw_card_background()
    draw = ImageDraw.Draw(card)

    draw.rounded_rectangle([4, 4, CARD_WIDTH - 5, CARD_HEIGHT - 5], radius=22, outline=(70, 115, 140), width=3)

    # Centered geometric VERIVN sample badge
    draw.ellipse([36, 26, 128, 118], fill=(22, 82, 140), outline=(215, 175, 65), width=4)
    draw.text((82, 72), "VERIVN", fill=(255, 255, 255), font=fonts.subtitle, anchor="mm")

    draw.text((155, 28), "VERIVN LAB — SYNTHETIC SAMPLE ID", fill=(18, 56, 102), font=fonts.title)
    draw.text(
        (155, 70),
        "THẺ MẪU THỬ NGHIỆM (KHÔNG CÓ GIÁ TRỊ PHÁP LÝ)",
        fill=(155, 35, 40),
        font=fonts.subtitle,
    )
    draw.line([(155, 102), (805, 102)], fill=(90, 130, 160), width=2)

    qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=4, border=2)
    qr.add_data(person.qr_raw)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    qr_img = qr_img.resize((152, 152), Image.Resampling.NEAREST)
    card.paste(qr_img, (818, 24))

    portrait = _draw_synthetic_portrait(225, 295, rng)
    card.paste(portrait, (36, 155))

    draw.text((36, 470), "Có giá trị đến / Date of expiry:", fill=(35, 55, 75), font=fonts.small)
    draw.text((36, 494), person.expiry_date, fill=(20, 25, 35), font=fonts.value)
    draw.text((36, 565), "SYNTHETIC TEST SAMPLE", fill=(110, 130, 145), font=fonts.small)

    x_col = 290
    draw.text((x_col, 126), "Số / No.:", fill=(35, 55, 75), font=fonts.label)
    draw.text((x_col + 105, 121), person.id_number, fill=(165, 25, 30), font=fonts.value_bold)

    draw.text((x_col, 174), "Họ và tên / Full name:", fill=(35, 55, 75), font=fonts.label)
    draw.text((x_col, 200), person.full_name, fill=(15, 20, 30), font=fonts.value_bold)

    draw.text((x_col, 248), "Ngày sinh / Date of birth:", fill=(35, 55, 75), font=fonts.label)
    draw.text((x_col + 235, 244), person.date_of_birth, fill=(15, 20, 30), font=fonts.value)

    draw.text((x_col, 294), "Giới tính / Sex:", fill=(35, 55, 75), font=fonts.label)
    draw.text((x_col + 145, 290), person.gender, fill=(15, 20, 30), font=fonts.value)

    draw.text((x_col + 260, 294), "Quốc tịch / Nationality:", fill=(35, 55, 75), font=fonts.label)
    draw.text((x_col + 465, 290), person.nationality, fill=(15, 20, 30), font=fonts.value)

    draw.text((x_col, 344), "Quê quán / Place of origin:", fill=(35, 55, 75), font=fonts.label)
    draw.text((x_col, 370), person.place_of_origin, fill=(15, 20, 30), font=fonts.value)

    draw.text((x_col, 422), "Nơi thường trú / Place of residence:", fill=(35, 55, 75), font=fonts.label)
    res_lines = _wrap_text(draw, person.place_of_residence, fonts.value, max_width=670)
    for idx, line in enumerate(res_lines[:2]):
        draw.text((x_col, 448 + idx * 30), line, fill=(15, 20, 30), font=fonts.value)

    draw.text((x_col, 535), f"Ngày cấp / Issue date: {person.issue_date}", fill=(50, 70, 90), font=fonts.small)

    return card


def _render_card_back(person: SyntheticPerson, fonts: FontPack) -> Image.Image:
    """Render synthetic back side with features, issue date, chip graphic, and TD1 MRZ."""
    card = _draw_card_background()
    draw = ImageDraw.Draw(card)

    draw.rounded_rectangle([4, 4, CARD_WIDTH - 5, CARD_HEIGHT - 5], radius=22, outline=(70, 115, 140), width=3)

    # Top-left metadata
    draw.text((42, 34), "Đặc điểm nhận dạng / Personal identification:", fill=(35, 55, 75), font=fonts.label)
    feat_lines = _wrap_text(draw, person.identifying_feature, fonts.value, max_width=450)
    for idx, line in enumerate(feat_lines[:2]):
        draw.text((42, 64 + idx * 28), line, fill=(15, 20, 30), font=fonts.value)

    draw.text((42, 140), "Ngày, tháng, năm / Date, month, year:", fill=(35, 55, 75), font=fonts.label)
    draw.text((380, 136), person.issue_date, fill=(15, 20, 30), font=fonts.value)

    draw.text((42, 184), "ĐƠN VỊ MÔ PHỎNG: VERIVN EKYC TEST LAB", fill=(18, 56, 102), font=fonts.subtitle)
    draw.text((42, 208), "MẪU MẶT SAU THỬ NGHIỆM (KHÔNG CÓ GIÁ TRỊ PHÁP LÝ)", fill=(155, 35, 40), font=fonts.small)

    # Simulated contact chip
    _draw_simulated_chip(draw, x=98, y=262, w=134, h=102)
    draw.text((98, 376), "SIMULATED CHIP", fill=(110, 125, 140), font=fonts.small)

    # Right synthetic fingerprint boxes
    _draw_synthetic_fingerprint(draw, (530, 34, 738, 290))
    _draw_synthetic_fingerprint(draw, (748, 34, 956, 290))
    draw.text((634, 306), "Ngón trỏ trái / Left index", fill=(35, 55, 75), font=fonts.small, anchor="mm")
    draw.text((852, 306), "Ngón trỏ phải / Right index", fill=(35, 55, 75), font=fonts.small, anchor="mm")

    # White MRZ band at bottom (ICAO 9303 TD1)
    draw.rectangle([16, 418, CARD_WIDTH - 16, CARD_HEIGHT - 18], fill=(247, 250, 252), outline=(185, 200, 212), width=1)
    for idx, mrz_line in enumerate(person.mrz_lines):
        draw.text((44, 444 + idx * 52), mrz_line, fill=(20, 24, 30), font=fonts.mrz)

    return card


def _create_desk_background(rng: random.Random) -> np.ndarray:
    """Create a realistic textured desk surface in BGR format."""
    base_tone = rng.randint(45, 110)
    bg = np.full((SCENE_HEIGHT, SCENE_WIDTH, 3), base_tone, dtype=np.float32)
    bg[:, :, 0] += rng.randint(-10, 10)
    bg[:, :, 1] += rng.randint(-5, 15)
    bg[:, :, 2] += rng.randint(5, 25)

    y_idx = np.linspace(0, 6 * math.pi, SCENE_HEIGHT).reshape(-1, 1)
    grain = 6.0 * np.sin(y_idx) + np.random.default_rng(rng.randint(0, 10000)).normal(
        0, 5.5, (SCENE_HEIGHT, SCENE_WIDTH)
    )
    bg += grain[:, :, None]
    return np.clip(bg, 0, 255).astype(np.uint8)


def _place_card_on_desk(
    card_bgr: np.ndarray,
    desk_bgr: np.ndarray,
    angle_deg: float,
    scale: float,
    shift_x: int,
    shift_y: int,
    perspective_jitter: float,
    rng: random.Random,
) -> tuple[np.ndarray, bool]:
    """Warp the card onto the desk scene and detect if any corner falls outside."""
    h, w = card_bgr.shape[:2]
    src_pts = np.float32([[0, 0], [w, 0], [w, h], [0, h]])

    rad = math.radians(angle_deg)
    cos_a, sin_a = math.cos(rad), math.sin(rad)
    cx_card, cy_card = w / 2.0, h / 2.0
    cx_scene, cy_scene = SCENE_WIDTH / 2.0 + shift_x, SCENE_HEIGHT / 2.0 + shift_y

    dst_pts = []
    for px, py in src_pts:
        dx = (px - cx_card) * scale
        dy = (py - cy_card) * scale
        rx = dx * cos_a - dy * sin_a + cx_scene + rng.uniform(-perspective_jitter, perspective_jitter)
        ry = dx * sin_a + dy * cos_a + cy_scene + rng.uniform(-perspective_jitter, perspective_jitter)
        dst_pts.append([rx, ry])
    dst_pts_np = np.float32(dst_pts)

    is_cropped = bool(
        np.any(dst_pts_np[:, 0] < 5)
        or np.any(dst_pts_np[:, 0] > SCENE_WIDTH - 5)
        or np.any(dst_pts_np[:, 1] < 5)
        or np.any(dst_pts_np[:, 1] > SCENE_HEIGHT - 5)
    )

    matrix = cv2.getPerspectiveTransform(src_pts, dst_pts_np)
    warped_card = cv2.warpPerspective(card_bgr, matrix, (SCENE_WIDTH, SCENE_HEIGHT))
    mask = np.ones((h, w), dtype=np.uint8) * 255
    warped_mask = cv2.warpPerspective(mask, matrix, (SCENE_WIDTH, SCENE_HEIGHT))

    shadow_mask = cv2.GaussianBlur(warped_mask, (25, 25), 0).astype(np.float32) / 255.0
    scene = desk_bgr.astype(np.float32)
    scene *= 1.0 - 0.35 * shadow_mask[:, :, None]

    alpha = (warped_mask.astype(np.float32) / 255.0)[:, :, None]
    composed = scene * (1.0 - alpha) + warped_card.astype(np.float32) * alpha
    return np.clip(composed, 0, 255).astype(np.uint8), is_cropped


def _apply_motion_blur(img_bgr: np.ndarray, rng: random.Random) -> np.ndarray:
    ksize = rng.choice([15, 19, 23])
    kernel = np.zeros((ksize, ksize), dtype=np.float32)
    kernel[ksize // 2, :] = 1.0
    rot = cv2.getRotationMatrix2D((ksize / 2.0 - 0.5, ksize / 2.0 - 0.5), rng.uniform(0, 180), 1.0)
    kernel = cv2.warpAffine(kernel, rot, (ksize, ksize))
    kernel /= max(kernel.sum(), 1e-6)
    blurred = cv2.filter2D(img_bgr, -1, kernel)
    return cv2.GaussianBlur(blurred, (5, 5), 1.2)


def _apply_glare(img_bgr: np.ndarray, rng: random.Random) -> np.ndarray:
    h, w = img_bgr.shape[:2]
    glare_layer = np.zeros((h, w), dtype=np.float32)
    cx = rng.randint(int(w * 0.32), int(w * 0.68))
    cy = rng.randint(int(h * 0.30), int(h * 0.68))
    axes = (rng.randint(120, 210), rng.randint(75, 130))
    angle = rng.randint(0, 180)
    cv2.ellipse(glare_layer, (cx, cy), axes, angle, 0, 360, 1.0, -1)
    glare_layer = cv2.GaussianBlur(glare_layer, (131, 131), 0)
    glare_layer = np.clip(glare_layer * 1.6, 0.0, 0.95)
    out = img_bgr.astype(np.float32) * (1.0 - glare_layer[:, :, None]) + 255.0 * glare_layer[:, :, None]
    return np.clip(out, 0, 255).astype(np.uint8)


def _apply_moire(img_bgr: np.ndarray, rng: random.Random) -> np.ndarray:
    h, w = img_bgr.shape[:2]
    y_grid, x_grid = np.mgrid[0:h, 0:w].astype(np.float32)
    theta1 = rng.uniform(0.15, 0.6)
    theta2 = theta1 + rng.uniform(0.15, 0.45)
    freq1 = rng.uniform(0.35, 0.55)
    freq2 = rng.uniform(0.38, 0.58)

    pattern = (
        np.sin(freq1 * (x_grid * math.cos(theta1) + y_grid * math.sin(theta1)))
        + np.sin(freq2 * (x_grid * math.cos(theta2) + y_grid * math.sin(theta2)))
    )
    out = img_bgr.astype(np.float32) + 22.0 * pattern[:, :, None]
    out[:, :, 0] += 10.0
    out[:, :, 2] -= 6.0
    return np.clip(out, 0, 255).astype(np.uint8)


def _render_variant(
    card_bgr: np.ndarray,
    category: str,
    idx: int,
    rng: random.Random,
) -> tuple[np.ndarray, bool, list[str]]:
    desk = _create_desk_background(rng)

    if category == "cropped_or_skewed":
        make_cropped = (idx % 2 == 1)
        if make_cropped:
            scene, is_cropped = _place_card_on_desk(
                card_bgr,
                desk,
                angle_deg=rng.uniform(-12, 12),
                scale=0.98,
                shift_x=rng.choice([-320, 320]),
                shift_y=rng.choice([-160, 160]),
                perspective_jitter=18.0,
                rng=rng,
            )
        else:
            scene, is_cropped = _place_card_on_desk(
                card_bgr,
                desk,
                angle_deg=rng.choice([-1, 1]) * rng.uniform(16, 26),
                scale=0.82,
                shift_x=rng.randint(-40, 40),
                shift_y=rng.randint(-30, 30),
                perspective_jitter=35.0,
                rng=rng,
            )
        return scene, is_cropped, (["ERR_CARD_CROPPED"] if is_cropped else [])

    scene, is_cropped = _place_card_on_desk(
        card_bgr,
        desk,
        angle_deg=rng.uniform(-4.0, 4.0),
        scale=0.92,
        shift_x=rng.randint(-25, 25),
        shift_y=rng.randint(-20, 20),
        perspective_jitter=8.0,
        rng=rng,
    )
    if category == "blur":
        return _apply_motion_blur(scene, rng), is_cropped, ["ERR_BLUR_01"]
    if category == "glare":
        return _apply_glare(scene, rng), is_cropped, ["ERR_GLARE_02"]
    if category == "moire":
        return _apply_moire(scene, rng), is_cropped, ["ERR_MOIRE_03"]
    return scene, is_cropped, []


def generate_dataset(count: int, output_dir: Path, seed: int) -> None:
    """Generate synthetic front/back ID card pairs across all 5 categories."""
    rng = random.Random(seed)
    fake = Faker("vi_VN")
    fake.seed_instance(seed)
    fonts = _load_fonts()

    images_root = output_dir / "images"
    if images_root.exists():
        shutil.rmtree(images_root)
    for category in CATEGORIES:
        (images_root / category).mkdir(parents=True, exist_ok=True)

    records: list[dict[str, object]] = []
    for idx in range(1, count + 1):
        person = _generate_person(fake, rng)
        front_bgr = cv2.cvtColor(np.array(_render_card_front(person, fonts, rng)), cv2.COLOR_RGB2BGR)
        back_bgr = cv2.cvtColor(np.array(_render_card_back(person, fonts)), cv2.COLOR_RGB2BGR)
        person_dict = asdict(person)

        for category in CATEGORIES:
            for side, side_bgr in (("front", front_bgr), ("back", back_bgr)):
                scene, is_cropped, expected_errors = _render_variant(side_bgr, category, idx, rng)
                filename = f"card_{idx:03d}_{category}_{side}.jpg"
                rel_path = f"images/{category}/{filename}"
                cv2.imwrite(str(output_dir / rel_path), scene, [int(cv2.IMWRITE_JPEG_QUALITY), 92])

                records.append(
                    {
                        "sample_id": f"card_{idx:03d}_{category}_{side}",
                        "card_group": f"card_{idx:03d}_{category}",
                        "side": side,
                        "image_path": rel_path,
                        "category": category,
                        "is_cropped": is_cropped,
                        "expected_error_codes": expected_errors,
                        "ground_truth": person_dict,
                    }
                )

    labels_path = output_dir / "labels.json"
    labels_path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"Generated {len(records)} synthetic images ({count} cards x 2 sides x {len(CATEGORIES)} categories) in '{output_dir}'."
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate two-sided synthetic eKYC sample ID dataset.")
    parser.add_argument("--count", type=int, default=10, help="Number of unique identities (x10 images each).")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducibility.")
    parser.add_argument("--output-dir", type=Path, default=Path("data/synthetic"), help="Output directory.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    generate_dataset(count=args.count, output_dir=args.output_dir, seed=args.seed)


if __name__ == "__main__":
    main()
