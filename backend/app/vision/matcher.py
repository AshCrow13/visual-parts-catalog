import math
from pathlib import Path

import cv2
import numpy as np

from app.schemas import ClassificationResult, MatchCandidate, PieceResponse
from app.vision.classifier import classify_piece, extract_primary_contours
from app.vision.preprocessing import to_binary_mask


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def _prep_for_sift(gray: np.ndarray, size: tuple[int, int] = (320, 240)) -> np.ndarray:
    resized = cv2.resize(gray, size, interpolation=cv2.INTER_AREA)
    return cv2.GaussianBlur(resized, (3, 3), 0)


class VisualMatcher:
    """Combines SIFT + RANSAC homography matching with Hu-moment shape comparison."""

    def __init__(self) -> None:
        self._sift = cv2.SIFT_create()
        self._matcher = cv2.BFMatcher(cv2.NORM_L2)

    def _compute_sift_ransac(
        self,
        kp_query: tuple[cv2.KeyPoint, ...],
        desc_query: np.ndarray | None,
        cat_sift_img: np.ndarray,
    ) -> tuple[float, int, int]:
        if desc_query is None or len(kp_query) < 4:
            return 0.0, 0, 0

        kp_cat, desc_cat = self._sift.detectAndCompute(cat_sift_img, None)
        if desc_cat is None or len(kp_cat) < 4:
            return 0.0, 0, 0

        raw_matches = self._matcher.knnMatch(desc_query, desc_cat, k=2)
        good_matches = [
            pair[0]
            for pair in raw_matches
            if len(pair) == 2 and pair[0].distance < 0.75 * pair[1].distance
        ]
        good_count = len(good_matches)
        if good_count < 4:
            return 0.0, 0, good_count

        src_pts = np.float32([kp_query[m.queryIdx].pt for m in good_matches]).reshape(-1, 1, 2)
        dst_pts = np.float32([kp_cat[m.trainIdx].pt for m in good_matches]).reshape(-1, 1, 2)

        _, mask = cv2.findHomography(src_pts, dst_pts, cv2.RANSAC, 5.0)
        inliers = int(np.sum(mask)) if mask is not None else 0
        if inliers < 4:
            return 0.0, inliers, good_count

        sift_score = 0.6 * min(inliers / 12.0, 1.0) + 0.4 * (inliers / max(good_count, 1))
        return _clamp01(sift_score), inliers, good_count

    @staticmethod
    def _compute_shape_score(
        query_mask: np.ndarray,
        query_type: str,
        cat_mask: np.ndarray,
        cat_type: str,
    ) -> float:
        q_outer, q_hole, _ = extract_primary_contours(query_mask)
        c_outer, c_hole, _ = extract_primary_contours(cat_mask)

        if q_outer is None or c_outer is None:
            return 0.0

        hu_outer = cv2.matchShapes(q_outer, c_outer, cv2.CONTOURS_MATCH_I1, 0.0)
        if (
            query_type == "Macho"
            and cat_type == "Macho"
            and q_hole is not None
            and c_hole is not None
        ):
            hu_hole = cv2.matchShapes(q_hole, c_hole, cv2.CONTOURS_MATCH_I1, 0.0)
            hu_dist = 0.35 * hu_outer + 0.65 * hu_hole
        else:
            hu_dist = hu_outer

        hu_score = math.exp(-2.5 * hu_dist)

        q_white_pct = cv2.countNonZero(query_mask) / float(query_mask.size)
        c_white_pct = cv2.countNonZero(cat_mask) / float(cat_mask.size)
        area_diff = abs(q_white_pct - c_white_pct)
        area_factor = max(0.25, 1.0 - area_diff * 1.5)

        return _clamp01(hu_score * area_factor)

    def rank_candidates(
        self,
        query_gray: np.ndarray,
        query_mask: np.ndarray,
        query_classification: ClassificationResult,
        catalog_items: list[tuple[PieceResponse, Path]],
    ) -> list[MatchCandidate]:
        """Compare a query piece against every stored catalog piece, sorted by similarity."""
        if not catalog_items:
            return []

        query_sift_img = _prep_for_sift(query_gray)
        kp_query, desc_query = self._sift.detectAndCompute(query_sift_img, None)
        query_type = query_classification.piece_type

        candidates: list[MatchCandidate] = []
        for piece, image_path in catalog_items:
            if not image_path.exists():
                continue

            cat_gray = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
            if cat_gray is None:
                continue

            cat_mask = to_binary_mask(cat_gray)
            cat_class, _ = classify_piece(cat_gray, cat_mask)
            cat_type = (
                piece.piece_type if piece.piece_type != "Indeterminado" else cat_class.piece_type
            )

            cat_sift_img = _prep_for_sift(cat_gray)
            sift_score, inliers, good_matches = self._compute_sift_ransac(
                kp_query,
                desc_query,
                cat_sift_img,
            )
            shape_score = self._compute_shape_score(query_mask, query_type, cat_mask, cat_type)

            if inliers >= 6:
                raw_sim = 0.70 * sift_score + 0.30 * shape_score
                method = "sift_ransac"
            else:
                raw_sim = max(sift_score, 0.90 * shape_score)
                method = "hybrid_shape"

            polarity_mismatch = (
                query_type in ("Macho", "Hembra")
                and cat_type in ("Macho", "Hembra")
                and query_type != cat_type
            )
            if polarity_mismatch:
                raw_sim *= 0.35

            similarity = round(_clamp01(raw_sim), 4)
            candidates.append(
                MatchCandidate(
                    piece=piece,
                    similarity=similarity,
                    inliers=inliers,
                    good_matches=good_matches,
                    method=method,
                )
            )

        candidates.sort(key=lambda item: item.similarity, reverse=True)
        return candidates
