import cv2
import numpy as np

from app.schemas import ClassificationResult, ImageMetrics


def extract_primary_contours(
    binary_mask: np.ndarray,
) -> tuple[np.ndarray | None, np.ndarray | None, list[np.ndarray]]:
    """Return (outer_contour, hole_contour, significant_external_contours)."""
    contours, hierarchy = cv2.findContours(
        binary_mask,
        cv2.RETR_TREE,
        cv2.CHAIN_APPROX_SIMPLE,
    )
    if not contours or hierarchy is None:
        return None, None, []

    total_area = float(binary_mask.shape[0] * binary_mask.shape[1])
    min_sig_area = total_area * 0.005
    min_primary_area = total_area * 0.01

    hier = hierarchy[0]
    external_indices = [idx for idx, h in enumerate(hier) if h[3] == -1]
    significant_externals = [
        contours[idx] for idx in external_indices if cv2.contourArea(contours[idx]) >= min_sig_area
    ]

    valid_externals = [
        (idx, cv2.contourArea(contours[idx]))
        for idx in external_indices
        if cv2.contourArea(contours[idx]) >= min_primary_area
    ]
    if not valid_externals:
        return None, None, significant_externals

    outer_idx, _ = max(valid_externals, key=lambda item: item[1])
    outer_contour = contours[outer_idx]

    child_indices = [idx for idx, h in enumerate(hier) if h[3] == outer_idx]
    hole_contour: np.ndarray | None = None
    if child_indices:
        best_child_idx = max(child_indices, key=lambda idx: cv2.contourArea(contours[idx]))
        if cv2.contourArea(contours[best_child_idx]) > 0:
            hole_contour = contours[best_child_idx]

    return outer_contour, hole_contour, significant_externals


def classify_piece(
    binary_mask: np.ndarray,
    *,
    precomputed_contours: tuple[np.ndarray | None, np.ndarray | None, list[np.ndarray]]
    | None = None,
) -> tuple[ClassificationResult, ImageMetrics]:
    """Classify a piece structurally as Macho, Hembra, or Indeterminado and compute metrics."""
    height, width = binary_mask.shape[:2]
    total_pixels = float(binary_mask.size)
    white_pixels = float(cv2.countNonZero(binary_mask))
    white_area_pct = (white_pixels / total_pixels) * 100.0 if total_pixels else 0.0
    black_area_pct = 100.0 - white_area_pct

    outer_contour, hole_contour, sig_externals = (
        precomputed_contours
        if precomputed_contours is not None
        else extract_primary_contours(binary_mask)
    )
    metrics = ImageMetrics(
        width=width,
        height=height,
        white_area_pct=round(white_area_pct, 2),
        black_area_pct=round(black_area_pct, 2),
        contour_count=len(sig_externals),
    )

    if outer_contour is None:
        return (
            ClassificationResult(
                piece_type="Indeterminado",
                confidence=0.0,
                reason="No se detectó una geometría principal clara",
            ),
            metrics,
        )

    outer_area = float(cv2.contourArea(outer_contour))
    (_, _), (rw, rh), _ = cv2.minAreaRect(outer_contour)
    rect_area = float(rw * rh)
    rectangularity = outer_area / rect_area if rect_area > 0 else 0.0

    hole_area = float(cv2.contourArea(hole_contour)) if hole_contour is not None else 0.0
    hole_ratio = hole_area / outer_area if outer_area > 0 else 0.0

    if rectangularity >= 0.80 and hole_ratio >= 0.08:
        confidence = round(min(0.98, 0.75 + 0.20 * rectangularity), 2)
        return (
            ClassificationResult(
                piece_type="Macho",
                confidence=confidence,
                reason="Bloque rectangular con cavidad interior detectada",
            ),
            metrics,
        )

    if outer_area / total_pixels >= 0.02:
        confidence = round(min(0.95, 0.70 + 0.25 * (1.0 - min(rectangularity, 1.0))), 2)
        return (
            ClassificationResult(
                piece_type="Hembra",
                confidence=confidence,
                reason="Silueta directa de pieza sin marco contenedor",
            ),
            metrics,
        )

    return (
        ClassificationResult(
            piece_type="Indeterminado",
            confidence=0.0,
            reason="No se detectó una geometría principal clara",
        ),
        metrics,
    )
