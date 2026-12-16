import { useEffect, useRef, useState } from "react";
import {
  Camera,
  CheckCircle2,
  FlipHorizontal,
  PlusCircle,
  ScanSearch,
  Sparkles,
  Upload,
  VideoOff,
} from "lucide-react";
import { analyzeImage, createPiece } from "../api/client";
import type { AnalyzeResponse, Piece } from "../types/piece";

interface ScannerViewProps {
  active: boolean;
  onPieceCreated: (piece: Piece) => void;
  onNotify: (message: string, variant?: "success" | "error") => void;
}

type InputMode = "upload" | "camera";

export function ScannerView({ active, onPieceCreated, onNotify }: ScannerViewProps) {
  const [mode, setMode] = useState<InputMode>("upload");
  const [selectedBlob, setSelectedBlob] = useState<Blob | null>(null);
  const [selectedName, setSelectedName] = useState<string>("pieza.png");
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);

  const [threshold, setThreshold] = useState(0.65);
  const [autoRegister, setAutoRegister] = useState(false);
  const [autoRegisterName, setAutoRegisterName] = useState("");
  const [autoRegisterMaterial, setAutoRegisterMaterial] = useState("Madera / CNC");
  const [analyzing, setAnalyzing] = useState(false);
  const [result, setResult] = useState<AnalyzeResponse | null>(null);

  // Quick register form when unmatched
  const [quickName, setQuickName] = useState("");
  const [quickMaterial, setQuickMaterial] = useState("Madera / CNC");
  const [quickNotes, setQuickNotes] = useState("");
  const [registering, setRegistering] = useState(false);

  // Camera state
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [cameraActive, setCameraActive] = useState(false);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const [facingMode, setFacingMode] = useState<"environment" | "user">("environment");

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  useEffect(() => {
    function stopTracks() {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
      }
      if (videoRef.current) {
        videoRef.current.srcObject = null;
      }
      setCameraActive(false);
    }

    if (!active || mode !== "camera") {
      stopTracks();
      return;
    }

    let cancelled = false;

    async function initCamera() {
      stopTracks();
      setCameraError(null);

      if (!navigator.mediaDevices?.getUserMedia) {
        setCameraError("Tu navegador no soporta acceso a cámara en este contexto.");
        return;
      }

      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: { ideal: facingMode } },
          audio: false,
        });
        if (cancelled) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }
        streamRef.current = stream;
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          await videoRef.current.play();
        }
        if (!cancelled) {
          setCameraActive(true);
        }
      } catch {
        if (!cancelled) {
          setCameraError(
            "No se pudo acceder a la cámara. Verifica permisos o usa subida de archivo."
          );
        }
      }
    }

    void initCamera();

    return () => {
      cancelled = true;
      stopTracks();
    };
  }, [active, mode, facingMode]);

  function handleModeChange(nextMode: InputMode) {
    setMode(nextMode);
  }

  function setImageFile(blob: Blob, filename: string) {
    const url = URL.createObjectURL(blob);
    setSelectedBlob(blob);
    setSelectedName(filename);
    setPreviewUrl(url);
    setResult(null);
  }

  function handleFileInput(files: FileList | null) {
    if (!files || files.length === 0) return;
    const file = files[0];
    setImageFile(file, file.name);
  }

  function captureSnapshot() {
    const video = videoRef.current;
    if (!video || !video.videoWidth || !video.videoHeight) return;

    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(
      (blob) => {
        if (!blob) return;
        setImageFile(blob, `captura_${Date.now()}.png`);
        onNotify("Fotograma capturado listo para analizar.", "success");
      },
      "image/png",
      1
    );
  }

  async function handleAnalyze() {
    if (!selectedBlob) {
      onNotify("Primero sube o captura una imagen de pieza.", "error");
      return;
    }
    setAnalyzing(true);
    try {
      const data = await analyzeImage({
        image: selectedBlob,
        filename: selectedName,
        threshold,
        auto_register: autoRegister,
        register_name: autoRegister ? autoRegisterName : undefined,
        material: autoRegister ? autoRegisterMaterial : undefined,
      });
      setResult(data);
      if (data.registered_piece) {
        onPieceCreated(data.registered_piece);
        onNotify(`Pieza registrada automáticamente: ${data.registered_piece.name}`, "success");
      } else if (data.matched && data.best_match) {
        onNotify(`Coincidencia encontrada: ${data.best_match.piece.name}`, "success");
      }
    } catch (err) {
      onNotify(err instanceof Error ? err.message : "Error analizando imagen.", "error");
    } finally {
      setAnalyzing(false);
    }
  }

  async function handleQuickRegister(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedBlob || !result || !quickName.trim()) return;
    setRegistering(true);
    try {
      const created = await createPiece({
        image: selectedBlob,
        filename: selectedName,
        name: quickName.trim(),
        piece_type: result.classification.piece_type,
        material: quickMaterial.trim() || "Madera / CNC",
        notes: quickNotes.trim(),
      });
      onPieceCreated(created);
      setResult({ ...result, registered_piece: created });
      setQuickName("");
      setQuickNotes("");
      onNotify(`"${created.name}" guardada en el catálogo.`, "success");
    } catch (err) {
      onNotify(err instanceof Error ? err.message : "No se pudo registrar la pieza.", "error");
    } finally {
      setRegistering(false);
    }
  }

  function badgeClass(type: string) {
    if (type === "Macho") return "badge badge-macho";
    if (type === "Hembra") return "badge badge-hembra";
    return "badge badge-indeterminado";
  }

  return (
    <div className="scanner-grid">
      {/* Left column: Input & Controls */}
      <section className="panel" aria-label="Captura de imagen">
        <div className="panel-header">
          <h2 className="panel-title">1. Entrada de imagen</h2>
        </div>

        <div className="mode-switch">
          <button
            type="button"
            className={`btn ${mode === "upload" ? "btn-primary" : ""}`}
            onClick={() => handleModeChange("upload")}
          >
            <Upload size={16} />
            Subir archivo
          </button>
          <button
            type="button"
            className={`btn ${mode === "camera" ? "btn-primary" : ""}`}
            onClick={() => handleModeChange("camera")}
          >
            <Camera size={16} />
            Cámara en vivo
          </button>
        </div>

        {mode === "upload" ? (
          <div
            className={`dropzone ${dragging ? "dragging" : ""}`}
            role="button"
            tabIndex={0}
            onClick={() => fileInputRef.current?.click()}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                fileInputRef.current?.click();
              }
            }}
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragging(false);
              handleFileInput(e.dataTransfer.files);
            }}
          >
            <Upload size={28} style={{ color: "var(--accent)" }} />
            <p className="dropzone-title">Arrastra una imagen o haz clic para elegir</p>
            <p className="dropzone-sub">Formatos soportados: JPG, PNG, WEBP, BMP</p>
            <input
              ref={fileInputRef}
              type="file"
              accept="image/*"
              hidden
              onChange={(e) => {
                handleFileInput(e.target.files);
                e.target.value = "";
              }}
            />
          </div>
        ) : (
          <div>
            <div className="camera-box">
              <video
                ref={videoRef}
                className="camera-video"
                playsInline
                muted
                style={{ display: cameraError ? "none" : "block" }}
              />
              {cameraError && (
                <div style={{ padding: 20, textAlign: "center", color: "var(--text-secondary)" }}>
                  <VideoOff size={28} style={{ marginBottom: 8 }} />
                  <p style={{ margin: 0, fontSize: "0.86rem" }}>{cameraError}</p>
                </div>
              )}
            </div>
            <div className="camera-actions">
              <button
                type="button"
                className="btn btn-primary"
                onClick={captureSnapshot}
                disabled={!cameraActive}
              >
                <Camera size={16} />
                Capturar fotograma
              </button>
              <button
                type="button"
                className="btn"
                onClick={() => {
                  setFacingMode((prev) => (prev === "environment" ? "user" : "environment"));
                }}
              >
                <FlipHorizontal size={16} />
                Cambiar cámara
              </button>
            </div>
          </div>
        )}

        {previewUrl && (
          <div className="selected-preview-box">
            <p className="preview-card-title">Imagen seleccionada: {selectedName}</p>
            <img src={previewUrl} alt="Vista previa seleccionada" className="selected-preview-img" />
          </div>
        )}

        <div className="form-group">
          <label className="form-label" htmlFor="threshold-slider">
            <span>Umbral mínimo de similitud</span>
            <strong>{Math.round(threshold * 100)}%</strong>
          </label>
          <input
            id="threshold-slider"
            type="range"
            min={0.4}
            max={0.95}
            step={0.05}
            value={threshold}
            onChange={(e) => setThreshold(Number(e.target.value))}
          />
        </div>

        <label className="checkbox-row">
          <input
            type="checkbox"
            checked={autoRegister}
            onChange={(e) => setAutoRegister(e.target.checked)}
          />
          Registrar automáticamente si no hay coincidencia
        </label>

        {autoRegister && (
          <div
            style={{
              marginTop: 10,
              padding: 12,
              borderRadius: "var(--radius-sm)",
              background: "var(--bg-card)",
              border: "1px solid var(--border-subtle)",
            }}
          >
            <div className="form-group" style={{ marginTop: 0 }}>
              <label className="form-label" htmlFor="auto-register-name">
                Nombre opcional (auto-registro)
              </label>
              <input
                id="auto-register-name"
                className="input"
                placeholder="Se generará automático si se deja vacío"
                value={autoRegisterName}
                onChange={(e) => setAutoRegisterName(e.target.value)}
              />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="auto-register-material">
                Material
              </label>
              <input
                id="auto-register-material"
                className="input"
                value={autoRegisterMaterial}
                onChange={(e) => setAutoRegisterMaterial(e.target.value)}
              />
            </div>
          </div>
        )}

        <button
          type="button"
          className="btn btn-primary"
          style={{ width: "100%", marginTop: 18 }}
          onClick={handleAnalyze}
          disabled={!selectedBlob || analyzing}
        >
          <ScanSearch size={17} />
          {analyzing ? "Analizando con OpenCV..." : "Analizar y buscar en catálogo"}
        </button>
      </section>

      {/* Right column: Analysis Results */}
      <section className="panel" aria-label="Resultados de análisis">
        <div className="panel-header">
          <h2 className="panel-title">2. Resultado del reconocimiento</h2>
          {result && (
            <span className={badgeClass(result.classification.piece_type)}>
              {result.classification.piece_type} · {Math.round(result.classification.confidence * 100)}%
            </span>
          )}
        </div>

        {!result ? (
          <div className="empty-state">
            <Sparkles size={32} style={{ color: "var(--accent)", marginBottom: 10 }} />
            <h3 style={{ margin: "0 0 6px" }}>Listo para analizar</h3>
            <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.9rem" }}>
              Sube una de las piezas de muestra (o toma una foto) para clasificar su geometría
              (Macho/Hembra) y compararla contra el catálogo mediante SIFT + RANSAC.
            </p>
          </div>
        ) : (
          <div>
            {result.matched && result.best_match ? (
              <div className="status-banner matched">
                <div>
                  <div style={{ display: "flex", alignItems: "center", gap: 8, fontWeight: 700 }}>
                    <CheckCircle2 size={18} color="#10b981" />
                    Coincidencia encontrada: {result.best_match.piece.name}
                  </div>
                  <p style={{ margin: "4px 0 0", fontSize: "0.85rem", color: "var(--text-secondary)" }}>
                    Similitud: <strong>{Math.round(result.best_match.similarity * 100)}%</strong> ·
                    Inliers RANSAC: {result.best_match.inliers} · Método: {result.best_match.method}
                  </p>
                </div>
                <span className={badgeClass(result.best_match.piece.piece_type)}>
                  {result.best_match.piece.piece_type}
                </span>
              </div>
            ) : (
              <div className="status-banner unmatched">
                <div>
                  <div style={{ fontWeight: 700 }}>
                    {result.registered_piece
                      ? `Pieza nueva registrada como "${result.registered_piece.name}"`
                      : "No se encontró coincidencia sobre el umbral"}
                  </div>
                  <p style={{ margin: "4px 0 0", fontSize: "0.85rem", color: "var(--text-secondary)" }}>
                    {result.classification.reason}
                  </p>
                </div>
              </div>
            )}

            <div className="preview-triptych">
              {previewUrl && (
                <div className="preview-card">
                  <p className="preview-card-title">Entrada original</p>
                  <img src={previewUrl} alt="Entrada original" />
                </div>
              )}
              <div className="preview-card">
                <p className="preview-card-title">Máscara umbralizada (OpenCV)</p>
                <img
                  src={`data:image/png;base64,${result.preview_threshold_base64}`}
                  alt="Máscara binaria procesada"
                />
              </div>
              {result.best_match && (
                <div className="preview-card">
                  <p className="preview-card-title">Mejor coincidencia en catálogo</p>
                  <img
                    src={result.best_match.piece.image_url}
                    alt={result.best_match.piece.name}
                  />
                </div>
              )}
            </div>

            <p style={{ margin: "0 0 6px", fontSize: "0.85rem", color: "var(--text-secondary)" }}>
              Clasificación estructural: <strong>{result.classification.piece_type}</strong> —{" "}
              {result.classification.reason}
            </p>

            <div className="metrics-grid">
              <div className="metric-box">
                <span className="metric-label">Dimensiones</span>
                <span className="metric-value">
                  {result.metrics.width}×{result.metrics.height}
                </span>
              </div>
              <div className="metric-box">
                <span className="metric-label">Área blanca</span>
                <span className="metric-value">{result.metrics.white_area_pct}%</span>
              </div>
              <div className="metric-box">
                <span className="metric-label">Área negra</span>
                <span className="metric-value">{result.metrics.black_area_pct}%</span>
              </div>
              <div className="metric-box">
                <span className="metric-label">Contornos</span>
                <span className="metric-value">{result.metrics.contour_count}</span>
              </div>
            </div>

            {result.top_candidates.length > 0 && (
              <div style={{ marginTop: 12 }}>
                <h3 style={{ margin: "0 0 10px", fontSize: "0.94rem" }}>
                  Top candidatos en catálogo
                </h3>
                <div className="candidate-list">
                  {result.top_candidates.map((cand) => {
                    const pct = Math.round(cand.similarity * 100);
                    return (
                      <div key={cand.piece.id} className="candidate-row">
                        <img
                          src={cand.piece.image_url}
                          alt={cand.piece.name}
                          className="candidate-thumb"
                        />
                        <div style={{ flex: 1 }}>
                          <div
                            style={{
                              display: "flex",
                              justifyContent: "space-between",
                              fontSize: "0.88rem",
                              fontWeight: 600,
                            }}
                          >
                            <span>
                              {cand.piece.name}{" "}
                              <span style={{ color: "var(--text-secondary)", fontWeight: 400 }}>
                                ({cand.piece.piece_type})
                              </span>
                            </span>
                            <span>{pct}%</span>
                          </div>
                          <div className="progress-track">
                            <div className="progress-fill" style={{ width: `${pct}%` }} />
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {!result.matched && !result.registered_piece && (
              <form
                onSubmit={handleQuickRegister}
                style={{
                  marginTop: 18,
                  padding: 16,
                  borderRadius: "var(--radius-md)",
                  background: "var(--bg-card)",
                  border: "1px solid var(--border-subtle)",
                }}
              >
                <h3 style={{ margin: "0 0 8px", fontSize: "0.95rem" }}>
                  Registrar como pieza nueva
                </h3>
                <div className="form-group" style={{ marginTop: 8 }}>
                  <label className="form-label" htmlFor="quick-name">
                    Nombre de la pieza
                  </label>
                  <input
                    id="quick-name"
                    className="input"
                    required
                    placeholder="Ej: Engranaje lateral B2"
                    value={quickName}
                    onChange={(e) => setQuickName(e.target.value)}
                  />
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="quick-material">
                    Material
                  </label>
                  <input
                    id="quick-material"
                    className="input"
                    value={quickMaterial}
                    onChange={(e) => setQuickMaterial(e.target.value)}
                  />
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="quick-notes">
                    Notas (opcional)
                  </label>
                  <input
                    id="quick-notes"
                    className="input"
                    placeholder="Observaciones de tolerancia o lote..."
                    value={quickNotes}
                    onChange={(e) => setQuickNotes(e.target.value)}
                  />
                </div>
                <button
                  type="submit"
                  className="btn btn-primary"
                  style={{ marginTop: 14 }}
                  disabled={registering || !quickName.trim()}
                >
                  <PlusCircle size={16} />
                  {registering ? "Guardando..." : "Guardar en catálogo"}
                </button>
              </form>
            )}
          </div>
        )}
      </section>
    </div>
  );
}
