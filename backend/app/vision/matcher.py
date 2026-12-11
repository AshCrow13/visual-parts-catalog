import math
import threading
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from app.schemas import ClassificationResult, MatchCandidate, PieceResponse
from app.vision.classifier import classify_piece, extract_primary_contours
from app.vision.preprocessing import to_binary_mask


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def _prep_for_sift(gray: np.ndarray, max_dim: int = 360) -> np.ndarray:
    h, w = gray.shape[:2]
    if h == 0 or w == 0:
        return gray
    scale = max_dim / float(max(h, w))
    new_w = max(1, int(round(w * scale)))
    new_h = max(1, int(round(h * scale)))
    interp = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_CUBIC
    resized = cv2.resize(gray, (new_w, new_h), interpolation=interp)
    return cv2.GaussianBlur(resized, (3, 3), 0)


@dataclass(frozen=True)
class _CatalogFeatures:
    mtime_ns: int
    file_size: int
    keypoints: tuple[cv2.KeyPoint, ...]
    descriptors: np.ndarray | None
    outer_contour: np.ndarray | None
    hole_contour: np.ndarray | None
    white_ratio: float
    classified_type: str


class VisualMatcher:
    """Combines SIFT + RANSAC homography matching with Hu-moment shape comparison."""

    def __init__(self) -> None:
        self._cache: dict[Path, _CatalogFeatures] = {}
        self._cache_lock = threading.Lock()

    def invalidate(self, image_path: Path) -> None:
        """Evict cached features for a catalog image path."""
        resolved = image_path.resolve()
        with self._cache_lock:
            self._cache.pop(image_path, None)
            self._cache.pop(resolved, None)

    def _get_catalog_features(self, image_path: Path) -> _CatalogFeatures | None:
        if not image_path.exists():
            self.invalidate(image_path)
            return None

        stat = image_path.stat()
        resolved = image_path.resolve()
        with self._cache_lock:
            cached = self._cache.get(resolved)
            if (
                cached is not None
                and cached.mtime_ns == stat.st_mtime_ns
                and cached.file_size == stat.st_size
            ):
                return cached

        cat_gray = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
        if cat_gray is None:
            return None

        cat_mask = to_binary_mask(cat_gray)
        contours_tuple = extract_primary_contours(cat_mask)
        cat_class, _ = classify_piece(cat_mask, precomputed_contours=contours_tuple)
        cat_sift_img = _prep_for_sift(cat_gray)

        sift = cv2.SIFT_create()
        kp_cat, desc_cat = sift.detectAndCompute(cat_sift_img, None)
        white_ratio = cv2.countNonZero(cat_mask) / float(cat_mask.size) if cat_mask.size else 0.0

        features = _CatalogFeatures(
            mtime_ns=stat.st_mtime_ns,
            file_size=stat.st_size,
            keypoints=tuple(kp_cat) if kp_cat is not None else (),
            descriptors=desc_cat,
            outer_contour=contours_tuple[0],
            hole_contour=contours_tuple[1],
            white_ratio=white_ratio,
            classified_type=cat_class.piece_type,
        )
        with self._cache_lock:
            self._cache[resolved] = features
        return features

    @staticmethod
    def _compute_sift_ransac(
        kp_query: tuple[cv2.KeyPoint, ...],
        desc_query: np.ndarray | None,
        kp_cat: tuple[cv2.KeyPoint, ...],
        desc_cat: np.ndarray | None,
    ) -> tuple[float, int, int]:
        if desc_query is None or len(kp_query) < 4:
            return 0.0, 0, 0
        if desc_cat is None or len(kp_cat) < 4:
            return 0.0, 0, 0

        matcher = cv2.BFMatcher(cv2.NORM_L2)
        raw_matches = matcher.knnMatch(desc_query, desc_cat, k=2)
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
        q_outer: np.ndarray | None,
        q_hole: np.ndarray | None,
        q_white_ratio: float,
        query_type: str,
        c_outer: np.ndarray | None,
        c_hole: np.ndarray | None,
        c_white_ratio: float,
        cat_type: str,
    ) -> float:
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
        area_diff = abs(q_white_ratio - c_white_ratio)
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
        sift = cv2.SIFT_create()
        kp_query_raw, desc_query = sift.detectAndCompute(query_sift_img, None)
        kp_query = tuple(kp_query_raw) if kp_query_raw is not None else ()
        query_type = query_classification.piece_type

        q_outer, q_hole, _ = extract_primary_contours(query_mask)
        q_white_ratio = (
            cv2.countNonZero(query_mask) / float(query_mask.size) if query_mask.size else 0.0
        )

        candidates: list[MatchCandidate] = []
        for piece, image_path in catalog_items:
            features = self._get_catalog_features(image_path)
            if features is None:
                continue

            cat_type = (
                piece.piece_type
                if piece.piece_type != "Indeterminado"
                else features.classified_type
            )

            sift_score, inliers, good_matches = self._compute_sift_ransac(
                kp_query,
                desc_query,
                features.keypoints,
                features.descriptors,
            )
            shape_score = self._compute_shape_score(
                q_outer,
                q_hole,
                q_white_ratio,
                query_type,
                features.outer_contour,
                features.hole_contour,
                features.white_ratio,
                cat_type,
            )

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
