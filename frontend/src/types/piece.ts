export type PieceType = "Macho" | "Hembra" | "Indeterminado";

export interface Piece {
  id: string;
  name: string;
  piece_type: PieceType;
  material: string;
  notes: string;
  image_filename: string;
  image_url: string;
  width: number;
  height: number;
  white_area_pct: number;
  contour_count: number;
  created_at: string;
  updated_at: string;
}

export interface PieceUpdatePayload {
  name?: string;
  piece_type?: PieceType;
  material?: string;
  notes?: string;
}

export interface ClassificationResult {
  piece_type: PieceType;
  confidence: number;
  reason: string;
}

export interface ImageMetrics {
  width: number;
  height: number;
  white_area_pct: number;
  black_area_pct: number;
  contour_count: number;
}

export interface MatchCandidate {
  piece: Piece;
  similarity: number;
  inliers: number;
  good_matches: number;
  method: string;
}

export interface AnalyzeResponse {
  matched: boolean;
  threshold: number;
  best_match: MatchCandidate | null;
  top_candidates: MatchCandidate[];
  classification: ClassificationResult;
  metrics: ImageMetrics;
  preview_threshold_base64: string;
  registered_piece: Piece | null;
}

export interface SeedResponse {
  created_count: number;
  skipped_count: number;
  pieces: Piece[];
}

export interface HealthResponse {
  status: string;
  pieces_count: number;
}
