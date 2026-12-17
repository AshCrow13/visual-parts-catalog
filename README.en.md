# Visual Parts Catalog (`visual-parts-catalog`)

**Language / Idioma:** [Español](README.md) | **English**

Full-stack web application for **visual recognition, geometric classification (Male / Female), and catalog management of industrial mechanical parts** powered by OpenCV, FastAPI, SQLite, and React.

> **Project origin:** Architectural evolution and consolidation of two prototypes built during my internship at the CIM Laboratory (UBB):
> - The **SIFT + RANSAC** feature-matching algorithm originally prototyped in desktop Python (`Robot-imagen`).
> - The mobile catalog workflow **scan → compare → register → manage SQLite history** (`opencv-app-python`), eliminating Chaquopy, duplicated native SDKs, and tightly coupled dependencies.

---

## Key Features

- **Dual scanner (desktop & mobile):** Supports drag-and-drop file uploads and live webcam/mobile capture via `getUserMedia`.
- **Hybrid visual recognition:**
  - **SIFT + BFMatcher (Lowe's ratio test) + RANSAC Homography**, evaluating geometric *inliers* for invariance to rotation, scale, and lighting changes.
  - **Hu Moments shape descriptors** (`cv2.matchShapes`) and structural consistency fallback for low-resolution binary silhouettes.
- **Automatic structural classification (`Macho` / `Hembra` / `Indeterminado`):** Analyzes contour hierarchy (`RETR_TREE`), minimum-area rectangularity (`minAreaRect`), and interior cavities.
- **Persistent SQLite CRUD catalog:** Text search, type and material filters, inline editing, disk-synchronized deletion, and 1-click seeding of 4 real sample parts (`Espada Hembra`, `Espada Macho`, `Rodamiento Hembra`, `Rodamiento Macho`).

---

## Screenshots

| SIFT/RANSAC Scanner & Analysis | CRUD Catalog with Sample Parts |
| :---: | :---: |
| ![OpenCV Scanner & Analysis](docs/screenshots/scanner-analysis.png) | ![Parts Catalog](docs/screenshots/catalog.png) |

---

## Architecture

```mermaid
flowchart LR
    UI["Frontend React + Vite (TypeScript)"] -->|REST / Multipart| API["Backend FastAPI (Python 3.11)"]
    API --> Vision["OpenCV Engine (Preprocessing + Classifier + SIFT/RANSAC)"]
    API --> DB[("SQLite catalog.db")]
    API --> Files["Disk Uploads (/uploads)"]
```

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Frontend** | React 18, TypeScript, Vite, Lucide Icons, modern CSS with native `<dialog>` |
| **Backend** | Python 3.11, FastAPI, Pydantic v2, Uvicorn |
| **Computer Vision** | OpenCV (`opencv-python-headless`), NumPy |
| **Persistence** | SQLite3 + local filesystem |
| **Quality & Containers** | Pytest, HTTPX, Ruff, Docker & Docker Compose |

---

## Local Setup

### Prerequisites
- [uv](https://docs.astral.sh/uv/) (Python 3.11)
- [Node.js](https://nodejs.org/) 20+ and `npm`

### 1. Backend (FastAPI)

```bash
cd backend
cp .env.example .env   # optional: customize CATALOG_* variables
uv sync
uv run uvicorn app.main:app --reload --port 8000
```

Optional environment variables (`CATALOG_DATA_DIR`, `CATALOG_DB_PATH`, `CATALOG_UPLOADS_DIR`, `CATALOG_SAMPLE_DATA_DIR`, `CATALOG_DEFAULT_SIMILARITY_THRESHOLD`, `CATALOG_MAX_UPLOAD_BYTES`, `CATALOG_API_KEY`, `CATALOG_CORS_ORIGINS`) are documented in [`backend/.env.example`](backend/.env.example) and loaded automatically from `backend/.env`.

> **Local usage & security:** By default (`CATALOG_API_KEY` unset), the API runs in open mode for local/lab use. When exposed on a network, set `CATALOG_API_KEY` to require the `X-API-Key` header on write operations (`POST`/`PATCH`/`DELETE` on `/api/pieces` and `auto_register=true` on `/api/vision/analyze`).

The API will be available at `http://127.0.0.1:8000` (interactive docs at `/docs`).

### 2. Frontend (React + Vite)

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser. The Vite dev server automatically proxies `/api` and `/uploads` to the backend on port `8000`.

### 3. With Docker Compose

```bash
docker compose up --build
```

- Frontend: `http://localhost:5173`
- Backend API: `http://localhost:8000`

---

## Main API Endpoints

| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service status and registered parts count |
| `GET` | `/api/pieces` | List parts with optional filters (`search`, `piece_type`, `material`) |
| `POST` | `/api/pieces` | Register a new part (auto-classified if `piece_type` is omitted) |
| `POST` | `/api/pieces/seed` | Idempotently seed the 4 CIM Lab sample parts |
| `GET` | `/api/pieces/{id}` | Retrieve a single part's details |
| `PATCH` | `/api/pieces/{id}` | Update name, type, material, or notes |
| `DELETE` | `/api/pieces/{id}` | Delete a part and its associated image |
| `POST` | `/api/vision/analyze` | Classify an image, return threshold mask, and search matches |

---

## Automated Tests & Linter

```bash
cd backend
uv run pytest -v
uv run ruff check app tests
```

Tests verify `Macho` / `Hembra` classification on the 4 real parts, rotation (`20°`) and scale invariance in the matching engine, empty-image handling, and all REST endpoints.
