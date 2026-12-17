import type {
  AnalyzeResponse,
  HealthResponse,
  Piece,
  PieceType,
  PieceUpdatePayload,
  SeedResponse,
} from "../types/piece";

interface ValidationErrorItem {
  msg?: string;
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `Error HTTP ${res.status}`;
    try {
      const body = (await res.json()) as {
        detail?: string | ValidationErrorItem[];
      };
      if (typeof body.detail === "string" && body.detail.trim()) {
        detail = body.detail;
      } else if (Array.isArray(body.detail)) {
        const messages = body.detail
          .map((item) => (typeof item?.msg === "string" ? item.msg : ""))
          .filter(Boolean);
        if (messages.length > 0) {
          detail = messages.join("; ");
        }
      }
    } catch {
      // Ignore JSON parsing failure for non-JSON error payloads
    }
    throw new Error(detail);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}

export async function getHealth(): Promise<HealthResponse> {
  const res = await fetch("/api/health");
  return handleResponse<HealthResponse>(res);
}

export async function listPieces(params?: {
  search?: string;
  piece_type?: PieceType | "";
  material?: string;
  signal?: AbortSignal;
}): Promise<Piece[]> {
  const query = new URLSearchParams();
  if (params?.search?.trim()) query.set("search", params.search.trim());
  if (params?.piece_type) query.set("piece_type", params.piece_type);
  if (params?.material?.trim()) query.set("material", params.material.trim());

  const qs = query.toString();
  const res = await fetch(`/api/pieces${qs ? `?${qs}` : ""}`, {
    signal: params?.signal,
  });
  return handleResponse<Piece[]>(res);
}

export async function seedSamples(): Promise<SeedResponse> {
  const res = await fetch("/api/pieces/seed", { method: "POST" });
  return handleResponse<SeedResponse>(res);
}

export async function createPiece(payload: {
  image: Blob;
  filename?: string;
  name: string;
  piece_type?: PieceType;
  material: string;
  notes?: string;
}): Promise<Piece> {
  const form = new FormData();
  form.append("image", payload.image, payload.filename ?? "piece.png");
  form.append("name", payload.name);
  if (payload.piece_type) form.append("piece_type", payload.piece_type);
  form.append("material", payload.material);
  form.append("notes", payload.notes ?? "");

  const res = await fetch("/api/pieces", {
    method: "POST",
    body: form,
  });
  return handleResponse<Piece>(res);
}

export async function updatePiece(
  pieceId: string,
  payload: PieceUpdatePayload
): Promise<Piece> {
  const res = await fetch(`/api/pieces/${encodeURIComponent(pieceId)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<Piece>(res);
}

export async function deletePiece(pieceId: string): Promise<void> {
  const res = await fetch(`/api/pieces/${encodeURIComponent(pieceId)}`, {
    method: "DELETE",
  });
  return handleResponse<void>(res);
}

export async function analyzeImage(payload: {
  image: Blob;
  filename?: string;
  threshold: number;
  auto_register?: boolean;
  register_name?: string;
  material?: string;
  crop?: { x: number; y: number; w: number; h: number };
  pieceType?: PieceType | string;
}): Promise<AnalyzeResponse> {
  const form = new FormData();
  form.append("image", payload.image, payload.filename ?? "query.png");
  form.append("threshold", String(payload.threshold));
  form.append("auto_register", String(Boolean(payload.auto_register)));
  if (payload.register_name?.trim()) {
    form.append("register_name", payload.register_name.trim());
  }
  if (payload.material?.trim()) {
    form.append("material", payload.material.trim());
  }
  if (payload.crop) {
    form.append("crop_x", String(payload.crop.x));
    form.append("crop_y", String(payload.crop.y));
    form.append("crop_w", String(payload.crop.w));
    form.append("crop_h", String(payload.crop.h));
  }
  if (payload.pieceType?.trim()) {
    form.append("piece_type", payload.pieceType.trim());
  }

  const res = await fetch("/api/vision/analyze", {
    method: "POST",
    body: form,
  });
  return handleResponse<AnalyzeResponse>(res);
}
