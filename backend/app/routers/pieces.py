import asyncio
import shutil
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile

from app.config import Settings
from app.database import PieceRepository
from app.routers.common import read_upload_limited, require_non_blank, require_write_auth
from app.schemas import PieceResponse, PieceType, PieceUpdateRequest, SeedResponse
from app.vision.classifier import classify_piece
from app.vision.preprocessing import decode_image_bytes, to_binary_mask, to_grayscale

router = APIRouter(prefix="/api/pieces", tags=["pieces"])

SAMPLE_SEEDS: list[dict[str, str]] = [
    {
        "filename": "EspadaHembra.jpg",
        "name": "Espada Hembra",
        "material": "Madera / CNC",
        "notes": "Pieza de muestra del Laboratorio CIM (silueta directa).",
    },
    {
        "filename": "EspadaMacho.jpg",
        "name": "Espada Macho",
        "material": "Madera / CNC",
        "notes": "Pieza de muestra del Laboratorio CIM (bloque con cavidad).",
    },
    {
        "filename": "RodamientoHembra.jpg",
        "name": "Rodamiento Hembra",
        "material": "Madera / CNC",
        "notes": "Pieza de muestra del Laboratorio CIM (silueta dentada).",
    },
    {
        "filename": "RodamientoMacho.jpg",
        "name": "Rodamiento Macho",
        "material": "Madera / CNC",
        "notes": "Pieza de muestra del Laboratorio CIM (bloque con cavidad dentada).",
    },
]


def _get_repo(request: Request) -> PieceRepository:
    return request.app.state.repo


def _get_settings(request: Request) -> Settings:
    return request.app.state.settings


def _safe_suffix(filename: str | None) -> str:
    suffix = Path(filename or "").suffix.lower()
    if suffix in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}:
        return suffix
    return ".png"


@router.get("", response_model=list[PieceResponse])
def list_pieces(
    request: Request,
    search: Annotated[str | None, Query()] = None,
    piece_type: Annotated[PieceType | None, Query()] = None,
    material: Annotated[str | None, Query()] = None,
) -> list[PieceResponse]:
    repo = _get_repo(request)
    return repo.list_pieces(search=search, piece_type=piece_type, material=material)


@router.post("/seed", response_model=SeedResponse, dependencies=[Depends(require_write_auth)])
def seed_sample_pieces(request: Request) -> SeedResponse:
    repo = _get_repo(request)
    settings = _get_settings(request)
    assert settings.uploads_dir is not None
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)

    created_count = 0
    skipped_count = 0
    seeded_pieces: list[PieceResponse] = []

    for item in SAMPLE_SEEDS:
        existing = repo.get_piece_by_name(item["name"])
        if existing is not None:
            skipped_count += 1
            seeded_pieces.append(existing)
            continue

        src_path = settings.sample_data_dir / item["filename"]
        if not src_path.exists():
            raise HTTPException(
                status_code=500,
                detail=f"No se encontró el archivo de muestra: {item['filename']}",
            )

        raw_bytes = src_path.read_bytes()
        img = decode_image_bytes(raw_bytes)
        gray = to_grayscale(img)
        mask = to_binary_mask(gray)
        classification, metrics = classify_piece(mask)

        dest_filename = f"{uuid.uuid4()}{src_path.suffix.lower()}"
        dest_path = settings.uploads_dir / dest_filename
        shutil.copy2(src_path, dest_path)

        try:
            created = repo.create_piece(
                name=item["name"],
                piece_type=classification.piece_type,
                material=item["material"],
                notes=item["notes"],
                image_filename=dest_filename,
                width=metrics.width,
                height=metrics.height,
                white_area_pct=metrics.white_area_pct,
                contour_count=metrics.contour_count,
            )
        except Exception:
            dest_path.unlink(missing_ok=True)
            raise

        created_count += 1
        seeded_pieces.append(created)

    return SeedResponse(
        created_count=created_count,
        skipped_count=skipped_count,
        pieces=seeded_pieces,
    )


@router.get("/{piece_id}", response_model=PieceResponse)
def get_piece(piece_id: str, request: Request) -> PieceResponse:
    piece = _get_repo(request).get_piece(piece_id)
    if piece is None:
        raise HTTPException(status_code=404, detail="Pieza no encontrada.")
    return piece


def _process_and_store_piece(
    *,
    raw_bytes: bytes,
    filename: str | None,
    name: str,
    piece_type: PieceType | None,
    material: str,
    notes: str,
    uploads_dir: Path,
    repo: PieceRepository,
) -> PieceResponse:
    try:
        bgr = decode_image_bytes(raw_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    gray = to_grayscale(bgr)
    mask = to_binary_mask(gray)
    classification, metrics = classify_piece(mask)

    final_type = piece_type if piece_type is not None else classification.piece_type
    dest_filename = f"{uuid.uuid4()}{_safe_suffix(filename)}"
    dest_path = uploads_dir / dest_filename
    dest_path.write_bytes(raw_bytes)

    try:
        return repo.create_piece(
            name=name,
            piece_type=final_type,
            material=material,
            notes=notes,
            image_filename=dest_filename,
            width=metrics.width,
            height=metrics.height,
            white_area_pct=metrics.white_area_pct,
            contour_count=metrics.contour_count,
        )
    except Exception:
        dest_path.unlink(missing_ok=True)
        raise


@router.post(
    "",
    response_model=PieceResponse,
    status_code=201,
    dependencies=[Depends(require_write_auth)],
)
async def create_piece(
    request: Request,
    image: Annotated[UploadFile, File(...)],
    name: Annotated[str, Form(min_length=1, max_length=120)],
    piece_type: Annotated[PieceType | None, Form()] = None,
    material: Annotated[str, Form(min_length=1, max_length=80)] = "Madera / CNC",
    notes: Annotated[str, Form(max_length=500)] = "",
) -> PieceResponse:
    clean_name = require_non_blank(name, "name")
    clean_material = require_non_blank(material, "material")

    repo = _get_repo(request)
    settings = _get_settings(request)
    assert settings.uploads_dir is not None
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)

    raw_bytes = await read_upload_limited(image, settings.max_upload_bytes)
    return await asyncio.to_thread(
        _process_and_store_piece,
        raw_bytes=raw_bytes,
        filename=image.filename,
        name=clean_name,
        piece_type=piece_type,
        material=clean_material,
        notes=notes,
        uploads_dir=settings.uploads_dir,
        repo=repo,
    )


@router.patch(
    "/{piece_id}",
    response_model=PieceResponse,
    dependencies=[Depends(require_write_auth)],
)
def update_piece(
    piece_id: str,
    payload: PieceUpdateRequest,
    request: Request,
) -> PieceResponse:
    updated = _get_repo(request).update_piece(
        piece_id,
        name=payload.name,
        piece_type=payload.piece_type,
        material=payload.material,
        notes=payload.notes,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="Pieza no encontrada.")
    return updated


@router.delete(
    "/{piece_id}",
    status_code=204,
    dependencies=[Depends(require_write_auth)],
)
def delete_piece(piece_id: str, request: Request) -> None:
    repo = _get_repo(request)
    settings = _get_settings(request)
    assert settings.uploads_dir is not None

    deleted = repo.delete_piece(piece_id)
    if deleted is None:
        raise HTTPException(status_code=404, detail="Pieza no encontrada.")

    uploads_root = settings.uploads_dir.resolve()
    safe_name = Path(deleted.image_filename).name
    image_path = (uploads_root / safe_name).resolve()
    if image_path.is_relative_to(uploads_root):
        image_path.unlink(missing_ok=True)
    request.app.state.matcher.invalidate(image_path)
