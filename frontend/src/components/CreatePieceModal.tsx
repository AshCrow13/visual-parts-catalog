import { useEffect, useRef, useState } from "react";
import { Plus, X } from "lucide-react";
import type { PieceType } from "../types/piece";

interface CreatePieceModalProps {
  open: boolean;
  onClose: () => void;
  onCreate: (payload: {
    image: Blob;
    filename: string;
    name: string;
    piece_type?: PieceType;
    material: string;
    notes: string;
  }) => Promise<void>;
}

export function CreatePieceModal({ open, onClose, onCreate }: CreatePieceModalProps) {
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState("");
  const [pieceType, setPieceType] = useState<PieceType | "">("");
  const [material, setMaterial] = useState("Madera / CNC");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (open) {
      setFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
      setName("");
      setPieceType("");
      setMaterial("Madera / CNC");
      setNotes("");
      if (!dialog.open) dialog.showModal();
    } else if (dialog.open) {
      dialog.close();
    }
  }, [open]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!file || !name.trim() || !material.trim()) return;
    setSubmitting(true);
    try {
      await onCreate({
        image: file,
        filename: file.name,
        name: name.trim(),
        piece_type: pieceType || undefined,
        material: material.trim(),
        notes: notes.trim(),
      });
      onClose();
    } catch {
      // Error already surfaced via toast in App
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <dialog
      ref={dialogRef}
      className="modal-dialog"
      onClick={(e) => {
        if (e.target === dialogRef.current) onClose();
      }}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
    >
      <div className="modal-header">
        <h2 className="panel-title">Registrar nueva pieza</h2>
        <button type="button" className="btn btn-ghost" onClick={onClose} aria-label="Cerrar">
          <X size={18} />
        </button>
      </div>
      <div className="modal-body">
        <form onSubmit={handleSubmit}>
          <div className="form-group" style={{ marginTop: 0 }}>
            <label className="form-label" htmlFor="new-piece-file">
              Imagen de la pieza
            </label>
            <input
              ref={fileInputRef}
              id="new-piece-file"
              type="file"
              accept="image/*"
              className="input"
              required
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            />
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="new-piece-name">
              Nombre
            </label>
            <input
              id="new-piece-name"
              className="input"
              required
              placeholder="Ej: Brida de soporte A1"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="new-piece-type">
              Clasificación (opcional — automático si se omite)
            </label>
            <select
              id="new-piece-type"
              className="select"
              value={pieceType}
              onChange={(e) => setPieceType(e.target.value as PieceType | "")}
            >
              <option value="">Detectar automáticamente con OpenCV</option>
              <option value="Macho">Macho</option>
              <option value="Hembra">Hembra</option>
              <option value="Indeterminado">Indeterminado</option>
            </select>
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="new-piece-material">
              Material
            </label>
            <input
              id="new-piece-material"
              className="input"
              required
              value={material}
              onChange={(e) => setMaterial(e.target.value)}
            />
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="new-piece-notes">
              Notas
            </label>
            <textarea
              id="new-piece-notes"
              className="textarea"
              rows={3}
              placeholder="Detalles de fabricación o referencia..."
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
          </div>

          <div style={{ display: "flex", justifyContent: "flex-end", gap: 10, marginTop: 20 }}>
            <button type="button" className="btn" onClick={onClose}>
              Cancelar
            </button>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={submitting || !file || !name.trim() || !material.trim()}
            >
              <Plus size={16} />
              {submitting ? "Guardando..." : "Crear pieza"}
            </button>
          </div>
        </form>
      </div>
    </dialog>
  );
}
