import { useEffect, useRef, useState } from "react";
import { Save, Trash2, X } from "lucide-react";
import type { Piece, PieceType, PieceUpdatePayload } from "../types/piece";

interface PieceDetailModalProps {
  piece: Piece | null;
  onClose: () => void;
  onSave: (pieceId: string, payload: PieceUpdatePayload) => Promise<void>;
  onDelete: (pieceId: string) => Promise<void>;
}

export function PieceDetailModal({
  piece,
  onClose,
  onSave,
  onDelete,
}: PieceDetailModalProps) {
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const [name, setName] = useState("");
  const [pieceType, setPieceType] = useState<PieceType>("Indeterminado");
  const [material, setMaterial] = useState("");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (piece) {
      setName(piece.name);
      setPieceType(piece.piece_type);
      setMaterial(piece.material);
      setNotes(piece.notes);
      setConfirmDelete(false);
      if (!dialog.open) dialog.showModal();
    } else if (dialog.open) {
      dialog.close();
    }
  }, [piece]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!piece || !name.trim() || !material.trim()) return;
    setSaving(true);
    try {
      await onSave(piece.id, {
        name: name.trim(),
        piece_type: pieceType,
        material: material.trim(),
        notes: notes.trim(),
      });
      onClose();
    } catch {
      // Error already surfaced via toast in App
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete() {
    if (!piece) return;
    setSaving(true);
    try {
      await onDelete(piece.id);
      onClose();
    } catch {
      // Error already surfaced via toast in App
    } finally {
      setSaving(false);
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
      {piece && (
        <>
          <div className="modal-header">
            <h2 className="panel-title">Detalle de pieza</h2>
            <button type="button" className="btn btn-ghost" onClick={onClose} aria-label="Cerrar">
              <X size={18} />
            </button>
          </div>
          <div className="modal-body">
            <img src={piece.image_url} alt={piece.name} className="modal-detail-media" />

            <div className="metrics-grid" style={{ marginTop: 0 }}>
              <div className="metric-box">
                <span className="metric-label">Dimensiones</span>
                <span className="metric-value">
                  {piece.width}×{piece.height}
                </span>
              </div>
              <div className="metric-box">
                <span className="metric-label">Área blanca</span>
                <span className="metric-value">{piece.white_area_pct}%</span>
              </div>
              <div className="metric-box">
                <span className="metric-label">Contornos</span>
                <span className="metric-value">{piece.contour_count}</span>
              </div>
            </div>

            <form onSubmit={handleSubmit}>
              <div className="form-group">
                <label className="form-label" htmlFor="edit-name">
                  Nombre
                </label>
                <input
                  id="edit-name"
                  className="input"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                />
              </div>

              <div className="form-group">
                <label className="form-label" htmlFor="edit-type">
                  Tipo de pieza
                </label>
                <select
                  id="edit-type"
                  className="select"
                  value={pieceType}
                  onChange={(e) => setPieceType(e.target.value as PieceType)}
                >
                  <option value="Macho">Macho</option>
                  <option value="Hembra">Hembra</option>
                  <option value="Indeterminado">Indeterminado</option>
                </select>
              </div>

              <div className="form-group">
                <label className="form-label" htmlFor="edit-material">
                  Material
                </label>
                <input
                  id="edit-material"
                  className="input"
                  required
                  value={material}
                  onChange={(e) => setMaterial(e.target.value)}
                />
              </div>

              <div className="form-group">
                <label className="form-label" htmlFor="edit-notes">
                  Notas
                </label>
                <textarea
                  id="edit-notes"
                  className="textarea"
                  rows={3}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                />
              </div>

              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  gap: 10,
                  marginTop: 20,
                  flexWrap: "wrap",
                }}
              >
                {!confirmDelete ? (
                  <button
                    type="button"
                    className="btn btn-danger"
                    onClick={() => setConfirmDelete(true)}
                  >
                    <Trash2 size={15} />
                    Eliminar
                  </button>
                ) : (
                  <div style={{ display: "flex", gap: 8 }}>
                    <button
                      type="button"
                      className="btn btn-danger"
                      onClick={handleDelete}
                      disabled={saving}
                    >
                      Confirmar eliminación
                    </button>
                    <button
                      type="button"
                      className="btn"
                      onClick={() => setConfirmDelete(false)}
                    >
                      Cancelar
                    </button>
                  </div>
                )}

                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={saving || !name.trim() || !material.trim()}
                >
                  <Save size={15} />
                  {saving ? "Guardando..." : "Guardar cambios"}
                </button>
              </div>
            </form>
          </div>
        </>
      )}
    </dialog>
  );
}
