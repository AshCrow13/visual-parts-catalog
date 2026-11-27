from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import Settings
from app.database import PieceRepository
from app.routers import pieces, vision
from app.schemas import HealthResponse
from app.vision.matcher import VisualMatcher


def create_app(settings: Settings | None = None) -> FastAPI:
    """Application factory configured for local dev, Docker, and isolated tests."""
    app_settings = settings or Settings()
    assert app_settings.db_path is not None
    assert app_settings.uploads_dir is not None

    app_settings.data_dir.mkdir(parents=True, exist_ok=True)
    app_settings.uploads_dir.mkdir(parents=True, exist_ok=True)

    repo = PieceRepository(app_settings.db_path)
    repo.init_db()
    matcher = VisualMatcher()

    @asynccontextmanager
    async def lifespan(fastapi_app: FastAPI):
        repo.init_db()
        yield

    application = FastAPI(
        title="Visual Parts Catalog API",
        version="0.1.0",
        lifespan=lifespan,
    )

    application.state.settings = app_settings
    application.state.repo = repo
    application.state.matcher = matcher

    application.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.get("/api/health", response_model=HealthResponse, tags=["health"])
    def health(request: Request) -> HealthResponse:
        return HealthResponse(
            status="ok",
            pieces_count=request.app.state.repo.count_pieces(),
        )

    application.include_router(pieces.router)
    application.include_router(vision.router)
    application.mount(
        "/uploads",
        StaticFiles(directory=str(app_settings.uploads_dir)),
        name="uploads",
    )

    return application


app = create_app()
