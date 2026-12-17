# Catálogo Visual de Piezas (`visual-parts-catalog`)

**Idioma / Language:** **Español** | [English](README.en.md)

Aplicación web full-stack para **reconocimiento visual, clasificación geométrica (Macho / Hembra) y gestión de catálogo de piezas industriales** mediante OpenCV, FastAPI, SQLite y React.

> **Origen del proyecto:** Evolución y consolidación arquitectónica de dos prototipos desarrollados durante mi práctica profesional en el Laboratorio CIM (UBB):
> - El algoritmo de comparación por características **SIFT + RANSAC** originalmente prototipado en Python de escritorio (`Robot-imagen`).
> - El flujo de catálogo móvil **escanear → comparar → registrar → administrar historial en SQLite** (`opencv-app-python`), eliminando Chaquopy, duplicación de SDKs nativos y dependencias acopladas.

---

## Características principales

- **Escáner dual (PC y móvil):** Soporta subida de archivos (arrastrar y soltar) y captura en vivo desde cámara web o móvil mediante `getUserMedia`.
- **Reconocimiento visual híbrido:**
  - **SIFT + BFMatcher (ratio test de Lowe) + Homografía RANSAC**, evaluando *inliers* geométricos para resistir rotaciones, cambios de escala e iluminación.
  - **Descriptores de forma por momentos de Hu** (`cv2.matchShapes`) y consistencia estructural como respaldo en siluetas binarias de baja resolución.
- **Clasificación estructural automática (`Macho` / `Hembra` / `Indeterminado`):** Analiza la jerarquía de contornos (`RETR_TREE`), rectangularidad mínima (`minAreaRect`) y presencia de cavidades interiores.
- **Catálogo CRUD persistente en SQLite:** Búsqueda por texto, filtros por tipo y material, edición en línea, eliminación sincronizada con almacenamiento en disco y carga rápida de 4 piezas de muestra reales (`Espada Hembra`, `Espada Macho`, `Rodamiento Hembra`, `Rodamiento Macho`).

---

## Capturas

| Escáner y análisis SIFT/RANSAC | Catálogo CRUD con piezas de muestra |
| :---: | :---: |
| ![Escáner y análisis OpenCV](docs/screenshots/scanner-analysis.png) | ![Catálogo de piezas](docs/screenshots/catalog.png) |

---

## Arquitectura

```mermaid
flowchart LR
    UI["Frontend React + Vite (TypeScript)"] -->|REST / Multipart| API["Backend FastAPI (Python 3.11)"]
    API --> Vision["Motor OpenCV (Preprocesamiento + Clasificador + SIFT/RANSAC)"]
    API --> DB[("SQLite catalog.db")]
    API --> Files["Uploads en disco (/uploads)"]
```

---

## Stack tecnológico

| Capa | Tecnología |
| :--- | :--- |
| **Frontend** | React 18, TypeScript, Vite, Lucide Icons, CSS moderno con `<dialog>` nativo |
| **Backend** | Python 3.11, FastAPI, Pydantic v2, Uvicorn |
| **Visión Artificial** | OpenCV (`opencv-python-headless`), NumPy |
| **Persistencia** | SQLite3 + sistema de archivos local |
| **Calidad & Contenedores** | Pytest, HTTPX, Ruff, Docker & Docker Compose |

---

## Ejecución local

### Requisitos previos
- [uv](https://docs.astral.sh/uv/) (Python 3.11)
- [Node.js](https://nodejs.org/) 20+ y `npm`

### 1. Backend (FastAPI)

```bash
cd backend
cp .env.example .env   # opcional: ajusta variables CATALOG_*
uv sync
uv run uvicorn app.main:app --reload --port 8000
```

Las variables de entorno opcionales (`CATALOG_DATA_DIR`, `CATALOG_DB_PATH`, `CATALOG_UPLOADS_DIR`, `CATALOG_SAMPLE_DATA_DIR`, `CATALOG_DEFAULT_SIMILARITY_THRESHOLD`, `CATALOG_MAX_UPLOAD_BYTES`, `CATALOG_API_KEY`, `CATALOG_CORS_ORIGINS`) están documentadas en [`backend/.env.example`](backend/.env.example) y se cargan automáticamente desde `backend/.env`.

> **Uso local y seguridad:** Por defecto (`CATALOG_API_KEY` sin definir) la API funciona en modo abierto para uso local/laboratorio. Si se expone en red, configura `CATALOG_API_KEY` para exigir el header `X-API-Key` en operaciones de escritura (`POST`/`PATCH`/`DELETE` en `/api/pieces` y `auto_register=true` en `/api/vision/analyze`).

La API quedará disponible en `http://127.0.0.1:8000` (documentación interactiva en `/docs`).

### 2. Frontend (React + Vite)

En otra terminal:

```bash
cd frontend
npm install
npm run dev
```

Abre `http://localhost:5173` en tu navegador. El servidor de Vite redirige automáticamente `/api` y `/uploads` al backend en el puerto `8000`.

### 3. Con Docker Compose

```bash
docker compose up --build
```

- Frontend: `http://localhost:5173`
- Backend API: `http://localhost:8000`

---

## Endpoints principales de la API

| Método | Ruta | Descripción |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Estado del servicio y cantidad de piezas registradas |
| `GET` | `/api/pieces` | Lista piezas con filtros opcionales (`search`, `piece_type`, `material`) |
| `POST` | `/api/pieces` | Registra una pieza nueva (clasificación automática si se omite `piece_type`) |
| `POST` | `/api/pieces/seed` | Carga de forma idempotente las 4 piezas de muestra del Lab CIM |
| `GET` | `/api/pieces/{id}` | Obtiene el detalle de una pieza |
| `PATCH` | `/api/pieces/{id}` | Actualiza nombre, tipo, material o notas |
| `DELETE` | `/api/pieces/{id}` | Elimina la pieza y su imagen asociada |
| `POST` | `/api/vision/analyze` | Clasifica una imagen, devuelve máscara umbralizada y busca coincidencias |

---

## Pruebas automatizadas y linter

```bash
cd backend
uv run pytest -v
uv run ruff check app tests
```

Los tests verifican la clasificación `Macho` / `Hembra` sobre las 4 piezas reales, la invarianza ante rotación (`20°`) y escala en el motor de matching, el manejo de imágenes vacías y todos los endpoints REST.
