import asyncio
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

import cv2
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile

from app.config import Settings
from app.database import PieceRepository
from app.routers.common import read_upload_limited, require_non_blank, require_write_auth
from app.schemas import AnalyzeResponse, PieceResponse
from app.vision.classifier import classify_piece
from app.vision.matcher import VisualMatcher
from app.vision.preprocessing import (
    apply_normalized_crop,
    decode_image_bytes,
    encode_png_base64,
    to_binary_mask,
    to_grayscale,
)

router = APIRouter(prefix="/api/vision", tags=["vision"])


def _analyze_sync(
    *,
    raw_bytes: bytes,
    effective_threshold: float,
    crop_x: float | None,
    crop_y: float | None,
    crop_w: float | None,
    crop_h: float | None,
    auto_register: bool,
    register_name: str | None,
    material: str,
    piece_type: str | None,
    uploads_dir: Path,
    repo: PieceRepository,
    matcher: VisualMatcher,
) -> AnalyzeResponse:
    try:
        bgr = decode_image_bytes(raw_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    cropped_bgr = apply_normalized_crop(bgr, crop_x, crop_y, crop_w, crop_h)
    gray = to_grayscale(cropped_bgr)
    mask = to_binary_mask(gray)
    classification, metrics = classify_piece(mask)
    preview_b64 = encode_png_base64(mask)

    pieces = repo.list_pieces(piece_type=piece_type)
    catalog_items: list[tuple[PieceResponse, Path]] = [
        (piece, uploads_dir / piece.image_filename) for piece in pieces
    ]
    candidates = matcher.rank_candidates(gray, mask, classification, catalog_items)
    top_candidates = candidates[:3]

    best_candidate = candidates[0] if candidates else None
    matched = best_candidate is not None and best_candidate.similarity >= effective_threshold

    registered_piece: PieceResponse | None = None
    if not matched and auto_register:
        uploads_dir.mkdir(parents=True, exist_ok=True)
        dest_filename = f"{uuid.uuid4()}.png"
        dest_path = uploads_dir / dest_filename
        if not cv2.imwrite(str(dest_path), cropped_bgr):
            raise HTTPException(
                status_code=500,
                detail="No se pudo guardar la imagen procesada en disco.",
            )

        default_name = f"Pieza {datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}"
        final_name = (
            register_name.strip() if register_name and register_name.strip() else default_name
        )
        try:
            registered_piece = repo.create_piece(
                name=final_name,
                piece_type=classification.piece_type,
                material=material,
                notes="Registrada automáticamente desde el escáner visual.",
                image_filename=dest_filename,
                width=metrics.width,
                height=metrics.height,
                white_area_pct=metrics.white_area_pct,
                contour_count=metrics.contour_count,
            )
        except Exception:
            dest_path.unlink(missing_ok=True)
            raise

    return AnalyzeResponse(
        matched=matched,
        threshold=effective_threshold,
        best_match=best_candidate if matched else None,
        top_candidates=top_candidates,
        classification=classification,
        metrics=metrics,
        preview_threshold_base64=preview_b64,
        registered_piece=registered_piece,
    )


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze_image(
    request: Request,
    image: Annotated[UploadFile, File(...)],
    threshold: Annotated[float | None, Form(ge=0.0, le=1.0)] = None,
    crop_x: Annotated[float | None, Form(ge=0.0, le=1.0)] = None,
    crop_y: Annotated[float | None, Form(ge=0.0, le=1.0)] = None,
    crop_w: Annotated[float | None, Form(gt=0.0, le=1.0)] = None,
    crop_h: Annotated[float | None, Form(gt=0.0, le=1.0)] = None,
    auto_register: Annotated[bool, Form()] = False,
    register_name: Annotated[str | None, Form(max_length=120)] = None,
    material: Annotated[str, Form(min_length=1, max_length=80)] = "Madera / CNC",
    piece_type: Annotated[str | None, Form()] = None,
) -> AnalyzeResponse:
    settings: Settings = request.app.state.settings
    repo: PieceRepository = request.app.state.repo
    matcher: VisualMatcher = request.app.state.matcher
    assert settings.uploads_dir is not None

    if auto_register:
        require_write_auth(request, request.headers.get("X-API-Key"))

    clean_material = require_non_blank(material, "material")
    effective_threshold = (
        threshold if threshold is not None else settings.default_similarity_threshold
    )
    raw_bytes = await read_upload_limited(image, settings.max_upload_bytes)

    return await asyncio.to_thread(
        _analyze_sync,
        raw_bytes=raw_bytes,
        effective_threshold=effective_threshold,
        crop_x=crop_x,
        crop_y=crop_y,
        crop_w=crop_w,
        crop_h=crop_h,
        auto_register=auto_register,
        register_name=register_name,
        material=clean_material,
        piece_type=piece_type,
        uploads_dir=settings.uploads_dir,
        repo=repo,
        matcher=matcher,
    )
