import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(__dirname, "..");

function readFrontendFile(relPath) {
  return fs.readFileSync(path.join(frontendRoot, relPath), "utf8");
}

test("API client exposes expected backend endpoints", () => {
  const clientSrc = readFrontendFile("src/api/client.ts");

  const expectedRoutes = [
    "/api/health",
    "/api/pieces",
    "/api/pieces/seed",
    "/api/pieces/${encodeURIComponent(pieceId)}",
    "/api/vision/analyze",
  ];

  for (const route of expectedRoutes) {
    assert.ok(
      clientSrc.includes(route),
      `Expected API route "${route}" to be present in src/api/client.ts`
    );
  }
});

test("TypeScript contract defines PieceType and core response interfaces", () => {
  const typesSrc = readFrontendFile("src/types/piece.ts");

  assert.match(typesSrc, /export type PieceType = "Macho" \| "Hembra" \| "Indeterminado";/);

  const requiredInterfaces = [
    "export interface Piece",
    "export interface PieceUpdatePayload",
    "export interface ClassificationResult",
    "export interface ImageMetrics",
    "export interface MatchCandidate",
    "export interface AnalyzeResponse",
    "export interface SeedResponse",
    "export interface HealthResponse",
  ];

  for (const iface of requiredInterfaces) {
    assert.ok(
      typesSrc.includes(iface),
      `Expected interface "${iface}" to be defined in src/types/piece.ts`
    );
  }
});

test("ScannerView keeps default threshold and video element mounted across camera errors", () => {
  const scannerSrc = readFrontendFile("src/components/ScannerView.tsx");

  assert.ok(scannerSrc.includes("useState(0.65)"), "Default similarity threshold should be 0.65");
  assert.ok(
    scannerSrc.includes('useState("Madera / CNC")'),
    'Default material should be "Madera / CNC"'
  );
  assert.match(
    scannerSrc,
    /<video[\s\S]*?ref=\{videoRef\}[\s\S]*?display:\s*cameraError\s*\?\s*"none"\s*:\s*"block"/,
    "<video ref={videoRef}> must stay mounted and hide via CSS when cameraError is set"
  );
});

test("index.html and public assets include og-preview.png", () => {
  const indexHtml = readFrontendFile("index.html");
  assert.ok(
    indexHtml.includes('<meta property="og:image" content="/og-preview.png" />'),
    "index.html should reference /og-preview.png"
  );
  assert.ok(
    fs.existsSync(path.join(frontendRoot, "public", "og-preview.png")),
    "public/og-preview.png must exist"
  );
});
