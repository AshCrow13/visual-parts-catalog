import { Plus, Search, Sparkles } from "lucide-react";
import type { Piece, PieceType } from "../types/piece";

interface CatalogViewProps {
  pieces: Piece[];
  loading: boolean;
  search: string;
  onSearchChange: (value: string) => void;
  typeFilter: PieceType | "";
  onTypeFilterChange: (value: PieceType | "") => void;
  materialFilter: string;
  onMaterialFilterChange: (value: string) => void;
  hasActiveFilters: boolean;
  onClearFilters: () => void;
  onSelectPiece: (piece: Piece) => void;
  onOpenCreate: () => void;
  onSeedSamples: () => void;
}

const TYPE_FILTERS: Array<{ label: string; value: PieceType | "" }> = [
  { label: "Todos", value: "" },
  { label: "Macho", value: "Macho" },
  { label: "Hembra", value: "Hembra" },
  { label: "Indeterminado", value: "Indeterminado" },
];

export function CatalogView({
  pieces,
  loading,
  search,
  onSearchChange,
  typeFilter,
  onTypeFilterChange,
  materialFilter,
  onMaterialFilterChange,
  hasActiveFilters,
  onClearFilters,
  onSelectPiece,
  onOpenCreate,
  onSeedSamples,
}: CatalogViewProps) {
  function badgeClass(type: PieceType) {
    if (type === "Macho") return "badge badge-macho";
    if (type === "Hembra") return "badge badge-hembra";
    return "badge badge-indeterminado";
  }

  return (
    <section className="panel" aria-label="Catálogo de piezas">
      <div className="toolbar">
        <div className="toolbar-filters">
          <div className="search-box">
            <Search size={16} />
            <input
              type="search"
              className="input"
              placeholder="Buscar por nombre o notas..."
              value={search}
              onChange={(e) => onSearchChange(e.target.value)}
            />
          </div>

          <input
            type="text"
            className="input"
            style={{ maxWidth: 190 }}
            placeholder="Filtrar por material..."
            value={materialFilter}
            onChange={(e) => onMaterialFilterChange(e.target.value)}
          />

          <div className="filter-pills" role="group" aria-label="Filtrar por tipo">
            {TYPE_FILTERS.map((item) => (
              <button
                key={item.label}
                type="button"
                className={`pill ${typeFilter === item.value ? "active" : ""}`}
                onClick={() => onTypeFilterChange(item.value)}
              >
                {item.label}
              </button>
            ))}
          </div>
        </div>

        <button type="button" className="btn btn-primary" onClick={onOpenCreate}>
          <Plus size={16} />
          Nueva pieza
        </button>
      </div>

      {loading ? (
        <div className="empty-state">
          <p style={{ margin: 0, color: "var(--text-secondary)" }}>Cargando catálogo...</p>
        </div>
      ) : pieces.length === 0 ? (
        hasActiveFilters ? (
          <div className="empty-state">
            <Search size={30} style={{ color: "var(--accent)", marginBottom: 10 }} />
            <h3 style={{ margin: "0 0 6px" }}>No se encontraron piezas con estos filtros</h3>
            <p style={{ margin: "0 0 16px", color: "var(--text-secondary)", fontSize: "0.9rem" }}>
              Ajusta o limpia los criterios de búsqueda para ver todo el catálogo.
            </p>
            <button type="button" className="btn btn-primary" onClick={onClearFilters}>
              Limpiar filtros
            </button>
          </div>
        ) : (
          <div className="empty-state">
            <Sparkles size={30} style={{ color: "var(--accent)", marginBottom: 10 }} />
            <h3 style={{ margin: "0 0 6px" }}>No hay piezas registradas</h3>
            <p style={{ margin: "0 0 16px", color: "var(--text-secondary)", fontSize: "0.9rem" }}>
              Puedes cargar las 4 piezas de muestra del Laboratorio CIM o registrar una pieza nueva.
            </p>
            <div style={{ display: "flex", gap: 10, justifyContent: "center", flexWrap: "wrap" }}>
              <button type="button" className="btn btn-primary" onClick={onSeedSamples}>
                <Sparkles size={15} />
                Cargar 4 piezas de muestra
              </button>
              <button type="button" className="btn" onClick={onOpenCreate}>
                <Plus size={15} />
                Registrar manualmente
              </button>
            </div>
          </div>
        )
      ) : (
        <div className="catalog-grid">
          {pieces.map((piece) => (
            <button
              key={piece.id}
              type="button"
              className="piece-card"
              onClick={() => onSelectPiece(piece)}
            >
              <div className="piece-card-media">
                <img src={piece.image_url} alt={piece.name} loading="lazy" />
              </div>
              <div className="piece-card-body">
                <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                  <h3 className="piece-card-title">{piece.name}</h3>
                  <span className={badgeClass(piece.piece_type)}>{piece.piece_type}</span>
                </div>
                <div className="piece-card-meta">
                  <span>{piece.material}</span>
                  <span>
                    {piece.width}×{piece.height} px
                  </span>
                </div>
                <div className="piece-card-meta">
                  <span>Área blanca: {piece.white_area_pct}%</span>
                  <span>{new Date(piece.created_at).toLocaleDateString("es-CL")}</span>
                </div>
              </div>
            </button>
          ))}
        </div>
      )}
    </section>
  );
}
