import { Camera, Database, Layers, Sparkles } from "lucide-react";

export type AppTab = "scanner" | "catalog";

interface HeaderProps {
  activeTab: AppTab;
  onSelectTab: (tab: AppTab) => void;
  piecesCount: number;
  apiOnline: boolean;
  onSeedSamples: () => void;
  seeding: boolean;
}

export function Header({
  activeTab,
  onSelectTab,
  piecesCount,
  apiOnline,
  onSeedSamples,
  seeding,
}: HeaderProps) {
  return (
    <header className="app-header">
      <div className="header-inner">
        <div className="brand">
          <div className="brand-icon" aria-hidden="true">
            <Layers size={20} />
          </div>
          <div>
            <h1 className="brand-title">Catálogo Visual de Piezas</h1>
            <p className="brand-subtitle">
              Reconocimiento SIFT + RANSAC y clasificación geométrica
            </p>
          </div>
        </div>

        <div className="header-controls">
          <nav className="nav-tabs" aria-label="Navegación principal">
            <button
              type="button"
              className={`nav-tab ${activeTab === "scanner" ? "active" : ""}`}
              onClick={() => onSelectTab("scanner")}
            >
              <Camera size={16} />
              Escáner
            </button>
            <button
              type="button"
              className={`nav-tab ${activeTab === "catalog" ? "active" : ""}`}
              onClick={() => onSelectTab("catalog")}
            >
              <Database size={16} />
              Catálogo
              <span className="count-pill">{piecesCount}</span>
            </button>
          </nav>

          <button
            type="button"
            className="btn"
            onClick={onSeedSamples}
            disabled={seeding || !apiOnline}
            title="Importar las 4 piezas de muestra del Laboratorio CIM"
          >
            <Sparkles size={15} />
            {seeding ? "Cargando..." : "Cargar muestras"}
          </button>

          <div className="health-chip" title={apiOnline ? "Backend conectado" : "Backend sin conexión"}>
            <span className={`health-dot ${apiOnline ? "ok" : "down"}`} />
            {apiOnline ? "API Activa" : "Sin conexión"}
          </div>
        </div>
      </div>
    </header>
  );
}
