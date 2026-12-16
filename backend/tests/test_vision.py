from pathlib import Path

import cv2
import numpy as np
import pytest

from app.schemas import PieceResponse
from app.vision.classifier import classify_piece
from app.vision.matcher import VisualMatcher
from app.vision.preprocessing import apply_normalized_crop, to_binary_mask


def _build_piece(name: str, piece_type: str, filename: str) -> PieceResponse:
    return PieceResponse(
        id=name.lower().replace(" ", "-"),
        name=name,
        piece_type=piece_type,  # type: ignore[arg-type]
        material="Madera / CNC",
        notes="",
        image_filename=filename,
        image_url=f"/uploads/{filename}",
        width=160,
        height=100,
        white_area_pct=25.0,
        contour_count=1,
        created_at="2026-01-01T00:00:00Z",
        updated_at="2026-01-01T00:00:00Z",
    )


def _rotate_and_scale(img: np.ndarray, angle: float, scale: float = 0.92) -> np.ndarray:
    h, w = img.shape[:2]
    center = (w / 2.0, h / 2.0)
    matrix = cv2.getRotationMatrix2D(center, angle, scale)
    rotated = cv2.warpAffine(
        img,
        matrix,
        (w, h),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=0,
    )
    return cv2.GaussianBlur(rotated, (3, 3), 0)


@pytest.mark.parametrize(
    ("filename", "expected_type"),
    [
        ("EspadaHembra.jpg", "Hembra"),
        ("EspadaMacho.jpg", "Macho"),
        ("RodamientoHembra.jpg", "Hembra"),
        ("RodamientoMacho.jpg", "Macho"),
    ],
)
def test_classify_sample_pieces(sample_dir: Path, filename: str, expected_type: str) -> None:
    gray = cv2.imread(str(sample_dir / filename), cv2.IMREAD_GRAYSCALE)
    assert gray is not None
    mask = to_binary_mask(gray)
    classification, metrics = classify_piece(mask)

    assert classification.piece_type == expected_type
    assert classification.confidence >= 0.70
    assert metrics.contour_count >= 1


def test_matcher_exact_self_match(sample_dir: Path) -> None:
    matcher = VisualMatcher()
    samples = [
        ("Espada Hembra", "Hembra", "EspadaHembra.jpg"),
        ("Espada Macho", "Macho", "EspadaMacho.jpg"),
        ("Rodamiento Hembra", "Hembra", "RodamientoHembra.jpg"),
        ("Rodamiento Macho", "Macho", "RodamientoMacho.jpg"),
    ]
    catalog_items = [
        (_build_piece(name, ptype, fname), sample_dir / fname) for name, ptype, fname in samples
    ]

    for name, _, fname in samples:
        gray = cv2.imread(str(sample_dir / fname), cv2.IMREAD_GRAYSCALE)
        assert gray is not None
        mask = to_binary_mask(gray)
        classification, _ = classify_piece(mask)

        ranked = matcher.rank_candidates(gray, mask, classification, catalog_items)
        assert ranked
        assert ranked[0].piece.name == name
        assert ranked[0].similarity >= 0.85


def test_matcher_rotated_and_scaled_variants(sample_dir: Path) -> None:
    matcher = VisualMatcher()
    samples = [
        ("Espada Hembra", "Hembra", "EspadaHembra.jpg"),
        ("Espada Macho", "Macho", "EspadaMacho.jpg"),
        ("Rodamiento Hembra", "Hembra", "RodamientoHembra.jpg"),
        ("Rodamiento Macho", "Macho", "RodamientoMacho.jpg"),
    ]
    catalog_items = [
        (_build_piece(name, ptype, fname), sample_dir / fname) for name, ptype, fname in samples
    ]

    for name, _, fname in samples:
        gray = cv2.imread(str(sample_dir / fname), cv2.IMREAD_GRAYSCALE)
        assert gray is not None
        variant = _rotate_and_scale(gray, angle=20.0, scale=0.92)
        mask = to_binary_mask(variant)
        classification, _ = classify_piece(mask)

        ranked = matcher.rank_candidates(variant, mask, classification, catalog_items)
        assert ranked
        assert ranked[0].piece.name == name
        assert ranked[0].similarity >= 0.65


def test_empty_image_is_indeterminado_and_no_false_match(sample_dir: Path) -> None:
    matcher = VisualMatcher()
    empty_gray = np.zeros((240, 320), dtype=np.uint8)
    mask = to_binary_mask(empty_gray)
    classification, metrics = classify_piece(mask)

    assert classification.piece_type == "Indeterminado"
    assert metrics.contour_count == 0

    catalog_items = [
        (_build_piece("Espada Macho", "Macho", "EspadaMacho.jpg"), sample_dir / "EspadaMacho.jpg"),
    ]
    ranked = matcher.rank_candidates(empty_gray, mask, classification, catalog_items)
    assert ranked
    assert ranked[0].similarity < 0.65


def test_dark_object_on_light_background_inverts_cleanly() -> None:
    rng = np.random.default_rng(7)
    bg = np.clip(225 + rng.normal(0, 6, (240, 320)), 180, 255).astype(np.uint8)
    pts = np.array([[160, 45], [75, 195], [245, 195]], dtype=np.int32)
    cv2.fillPoly(bg, [pts], 45)

    mask = to_binary_mask(bg)
    border = np.concatenate([mask[0, :], mask[-1, :], mask[:, 0], mask[:, -1]])
    assert (np.count_nonzero(border > 127) / border.size) < 0.10

    classification, _ = classify_piece(mask)
    assert classification.piece_type == "Hembra"


def test_near_binary_dark_silhouette_on_pure_white_background_inverts_cleanly() -> None:
    img = np.full((240, 320), 255, dtype=np.uint8)
    pts = np.array([[160, 45], [75, 195], [245, 195]], dtype=np.int32)
    cv2.fillPoly(img, [pts], 0)

    mask = to_binary_mask(img)
    border = np.concatenate([mask[0, :], mask[-1, :], mask[:, 0], mask[:, -1]])
    assert (np.count_nonzero(border > 127) / border.size) < 0.05

    classification, _ = classify_piece(mask)
    assert classification.piece_type == "Hembra"


def test_matcher_cache_invalidation_and_portrait_aspect_ratio(
    sample_dir: Path, tmp_path: Path
) -> None:
    matcher = VisualMatcher()
    src = sample_dir / "EspadaMacho.jpg"
    copied = tmp_path / "espada_macho.jpg"
    copied.write_bytes(src.read_bytes())

    piece = _build_piece("Espada Macho", "Macho", "espada_macho.jpg")
    gray = cv2.imread(str(copied), cv2.IMREAD_GRAYSCALE)
    assert gray is not None

    # Create a portrait-padded variant (non-4:3 aspect ratio)
    portrait = cv2.copyMakeBorder(gray, 60, 60, 10, 10, cv2.BORDER_CONSTANT, value=0)
    mask = to_binary_mask(portrait)
    classification, _ = classify_piece(mask)

    ranked1 = matcher.rank_candidates(portrait, mask, classification, [(piece, copied)])
    assert ranked1 and ranked1[0].similarity >= 0.65
    assert copied.resolve() in matcher._cache

    matcher.invalidate(copied)
    assert copied.resolve() not in matcher._cache

    ranked2 = matcher.rank_candidates(portrait, mask, classification, [(piece, copied)])
    assert ranked2 and ranked2[0].similarity == ranked1[0].similarity


def test_apply_normalized_crop_returns_original_when_incomplete() -> None:
    img = np.zeros((100, 200, 3), dtype=np.uint8)
    assert apply_normalized_crop(img) is img
    assert apply_normalized_crop(img, 0.1, 0.1, None, 0.5) is img


def test_apply_normalized_crop_slices_expected_region_and_clamps() -> None:
    img = np.zeros((100, 200), dtype=np.uint8)
    img[25:75, 50:150] = 255

    cropped = apply_normalized_crop(img, 0.25, 0.25, 0.5, 0.5)
    assert cropped.shape == (50, 100)
    assert np.all(cropped == 255)

    clamped = apply_normalized_crop(img, -0.2, 0.8, 0.5, 0.5)
    assert clamped.shape[0] >= 1 and clamped.shape[1] >= 1
    assert clamped.shape == (20, 60)

