from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

PieceType = Literal["Macho", "Hembra", "Indeterminado"]


class PieceResponse(BaseModel):
    id: str
    name: str
    piece_type: PieceType
    material: str
    notes: str
    image_filename: str
    image_url: str
    width: int
    height: int
    white_area_pct: float
    contour_count: int
    created_at: str
    updated_at: str


class PieceUpdateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=120)
    piece_type: PieceType | None = None
    material: str | None = Field(default=None, min_length=1, max_length=80)
    notes: str | None = Field(default=None, max_length=500)


class ClassificationResult(BaseModel):
    piece_type: PieceType
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str


class ImageMetrics(BaseModel):
    width: int
    height: int
    white_area_pct: float
    black_area_pct: float
    contour_count: int


class MatchCandidate(BaseModel):
    piece: PieceResponse
    similarity: float = Field(ge=0.0, le=1.0)
    inliers: int
    good_matches: int
    method: str


class AnalyzeResponse(BaseModel):
    matched: bool
    threshold: float
    best_match: MatchCandidate | None
    top_candidates: list[MatchCandidate]
    classification: ClassificationResult
    metrics: ImageMetrics
    preview_threshold_base64: str
    registered_piece: PieceResponse | None = None


class SeedResponse(BaseModel):
    created_count: int
    skipped_count: int
    pieces: list[PieceResponse]


class HealthResponse(BaseModel):
    status: str
    pieces_count: int
