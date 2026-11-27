import uuid
from datetime import datetime
from pathlib import Path
from typing import Annotated

import cv2
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile

from app.config import Settings
from app.database import PieceRepository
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


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze_image(
    request: Request,
    image: Annotated[UploadFile, File(...)],
    threshold: Annotated[float, Form(ge=0.0, le=1.0)] = 0.65,
    crop_x: Annotated[float | None, Form(ge=0.0, le=1.0)] = None,
    crop_y: Annotated[float | None, Form(ge=0.0, le=1.0)] = None,
    crop_w: Annotated[float | None, Form(gt=0.0, le=1.0)] = None,
    crop_h: Annotated[float | None, Form(gt=0.0, le=1.0)] = None,
    auto_register: Annotated[bool, Form()] = False,
    register_name: Annotated[str | None, Form(max_length=120)] = None,
    material: Annotated[str, Form(min_length=1, max_length=80)] = "Madera / CNC",
) -> AnalyzeResponse:
    settings: Settings = request.app.state.settings
    repo: PieceRepository = request.app.state.repo
    matcher: VisualMatcher = request.app.state.matcher
    assert settings.uploads_dir is not None

    raw_bytes = await image.read()
    if len(raw_bytes) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail="La imagen supera el tamaño máximo permitido (10 MB).",
        )
    try:
        bgr = decode_image_bytes(raw_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    cropped_bgr = apply_normalized_crop(bgr, crop_x, crop_y, crop_w, crop_h)
    gray = to_grayscale(cropped_bgr)
    mask = to_binary_mask(gray)
    classification, metrics = classify_piece(gray, mask)
    preview_b64 = encode_png_base64(mask)

    pieces = repo.list_pieces()
    catalog_items: list[tuple[PieceResponse, Path]] = [
        (piece, settings.uploads_dir / piece.image_filename) for piece in pieces
    ]
    candidates = matcher.rank_candidates(gray, mask, classification, catalog_items)
    top_candidates = candidates[:3]

    best_candidate = candidates[0] if candidates else None
    matched = best_candidate is not None and best_candidate.similarity >= threshold

    registered_piece: PieceResponse | None = None
    if not matched and auto_register:
        settings.uploads_dir.mkdir(parents=True, exist_ok=True)
        dest_filename = f"{uuid.uuid4()}.png"
        dest_path = settings.uploads_dir / dest_filename
        cv2.imwrite(str(dest_path), cropped_bgr)

        default_name = f"Pieza {datetime.now().strftime('%Y%m%d-%H%M%S')}"
        final_name = (
            register_name.strip() if register_name and register_name.strip() else default_name
        )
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

    return AnalyzeResponse(
        matched=matched,
        threshold=threshold,
        best_match=best_candidate if matched else None,
        top_candidates=top_candidates,
        classification=classification,
        metrics=metrics,
        preview_threshold_base64=preview_b64,
        registered_piece=registered_piece,
    )
