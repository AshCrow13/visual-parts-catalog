import { useCallback, useEffect, useRef, useState } from "react";
import {
  createPiece,
  deletePiece,
  getHealth,
  listPieces,
  seedSamples,
  updatePiece,
} from "./api/client";
import { CatalogView } from "./components/CatalogView";
import { CreatePieceModal } from "./components/CreatePieceModal";
import { Header, type AppTab } from "./components/Header";
import { PieceDetailModal } from "./components/PieceDetailModal";
import { ScannerView } from "./components/ScannerView";
import { ToastContainer, type ToastItem } from "./components/Toast";
import type { Piece, PieceType, PieceUpdatePayload } from "./types/piece";

export function App() {
  const [activeTab, setActiveTab] = useState<AppTab>("scanner");
  const [apiOnline, setApiOnline] = useState(false);
  const [totalPiecesCount, setTotalPiecesCount] = useState(0);

  const [pieces, setPieces] = useState<Piece[]>([]);
  const [loadingPieces, setLoadingPieces] = useState(false);
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState<PieceType | "">("");
  const [materialFilter, setMaterialFilter] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [debouncedMaterial, setDebouncedMaterial] = useState("");

  const [selectedPiece, setSelectedPiece] = useState<Piece | null>(null);
  const [createModalOpen, setCreateModalOpen] = useState(false);
  const [seeding, setSeeding] = useState(false);
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const fetchControllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(search);
      setDebouncedMaterial(materialFilter);
    }, 250);
    return () => window.clearTimeout(timer);
  }, [search, materialFilter]);

  const notify = useCallback((message: string, variant: "success" | "error" = "success") => {
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setToasts((prev) => [...prev, { id, message, variant }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((item) => item.id !== id));
    }, 4200);
  }, []);

  const refreshHealth = useCallback(async () => {
    try {
      const health = await getHealth();
      setApiOnline(health.status === "ok");
      setTotalPiecesCount(health.pieces_count);
    } catch {
      setApiOnline(false);
    }
  }, []);

  const fetchPieces = useCallback(async () => {
    fetchControllerRef.current?.abort();
    const controller = new AbortController();
    fetchControllerRef.current = controller;

    setLoadingPieces(true);
    try {
      const data = await listPieces({
        search: debouncedSearch,
        piece_type: typeFilter,
        material: debouncedMaterial,
        signal: controller.signal,
      });
      if (!controller.signal.aborted) {
        setPieces(data);
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }
      if (err instanceof Error && err.name === "AbortError") {
        return;
      }
      notify(err instanceof Error ? err.message : "Error cargando catálogo.", "error");
    } finally {
      if (fetchControllerRef.current === controller) {
        setLoadingPieces(false);
      }
    }
  }, [debouncedMaterial, debouncedSearch, notify, typeFilter]);

  useEffect(() => {
    void refreshHealth();
  }, [refreshHealth]);

  useEffect(() => {
    void fetchPieces();
    return () => {
      fetchControllerRef.current?.abort();
    };
  }, [fetchPieces]);

  async function handleSeedSamples() {
    setSeeding(true);
    try {
      const res = await seedSamples();
      await Promise.all([refreshHealth(), fetchPieces()]);
      if (res.created_count > 0) {
        notify(`Se cargaron ${res.created_count} piezas de muestra.`, "success");
      } else {
        notify("Las 4 piezas de muestra ya estaban en el catálogo.", "success");
      }
    } catch (err) {
      notify(err instanceof Error ? err.message : "Error cargando muestras.", "error");
    } finally {
      setSeeding(false);
    }
  }

  async function handleCreatePiece(payload: {
    image: Blob;
    filename: string;
    name: string;
    piece_type?: PieceType;
    material: string;
    notes: string;
  }) {
    try {
      const created = await createPiece(payload);
      await Promise.all([refreshHealth(), fetchPieces()]);
      notify(`Pieza "${created.name}" creada.`, "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "No se pudo crear la pieza.", "error");
      throw err;
    }
  }

  async function handleUpdatePiece(pieceId: string, payload: PieceUpdatePayload) {
    try {
      const updated = await updatePiece(pieceId, payload);
      await Promise.all([refreshHealth(), fetchPieces()]);
      notify(`Pieza "${updated.name}" actualizada.`, "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Error actualizando pieza.", "error");
      throw err;
    }
  }

  async function handleDeletePiece(pieceId: string) {
    try {
      await deletePiece(pieceId);
      await Promise.all([refreshHealth(), fetchPieces()]);
      notify("Pieza eliminada del catálogo.", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Error eliminando pieza.", "error");
      throw err;
    }
  }

  const hasActiveFilters = Boolean(search.trim() || typeFilter || materialFilter.trim());

  function handleClearFilters() {
    setSearch("");
    setTypeFilter("");
    setMaterialFilter("");
    setDebouncedSearch("");
    setDebouncedMaterial("");
  }

  return (
    <div className="app-shell">
      <Header
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        piecesCount={totalPiecesCount}
        apiOnline={apiOnline}
        onSeedSamples={handleSeedSamples}
        seeding={seeding}
      />

      <main className="app-main">
        <div hidden={activeTab !== "scanner"}>
          <ScannerView
            active={activeTab === "scanner"}
            onPieceCreated={() => {
              void refreshHealth();
              void fetchPieces();
            }}
            onNotify={notify}
          />
        </div>
        {activeTab === "catalog" && (
          <CatalogView
            pieces={pieces}
            loading={loadingPieces}
            search={search}
            onSearchChange={setSearch}
            typeFilter={typeFilter}
            onTypeFilterChange={setTypeFilter}
            materialFilter={materialFilter}
            onMaterialFilterChange={setMaterialFilter}
            hasActiveFilters={hasActiveFilters}
            onClearFilters={handleClearFilters}
            onSelectPiece={setSelectedPiece}
            onOpenCreate={() => setCreateModalOpen(true)}
            onSeedSamples={handleSeedSamples}
          />
        )}
      </main>

      <PieceDetailModal
        piece={selectedPiece}
        onClose={() => setSelectedPiece(null)}
        onSave={handleUpdatePiece}
        onDelete={handleDeletePiece}
      />

      <CreatePieceModal
        open={createModalOpen}
        onClose={() => setCreateModalOpen(false)}
        onCreate={handleCreatePiece}
      />

      <ToastContainer
        toasts={toasts}
        onDismiss={(id) => setToasts((prev) => prev.filter((item) => item.id !== id))}
      />
    </div>
  );
}
