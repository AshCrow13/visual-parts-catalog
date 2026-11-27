from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture()
def sample_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "sample_data"


@pytest.fixture()
def client(tmp_path: Path, sample_dir: Path) -> TestClient:
    settings = Settings(
        data_dir=tmp_path / "data",
        sample_data_dir=sample_dir,
    )
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client
