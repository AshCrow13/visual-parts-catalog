from pathlib import Path

import cv2
import numpy as np
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _encode_synthetic_triangle() -> bytes:
    img = np.zeros((240, 320, 3), dtype=np.uint8)
    pts = np.array([[160, 40], [60, 200], [260, 200]], dtype=np.int32)
    cv2.fillPoly(img, [pts], (255, 255, 255))
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def test_health_and_idempotent_seed(client: TestClient) -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "pieces_count": 0}

    seed1 = client.post("/api/pieces/seed")
    assert seed1.status_code == 200
    body1 = seed1.json()
    assert body1["created_count"] == 4
    assert body1["skipped_count"] == 0
    assert len(body1["pieces"]) == 4

    seed2 = client.post("/api/pieces/seed")
    assert seed2.status_code == 200
    body2 = seed2.json()
    assert body2["created_count"] == 0
    assert body2["skipped_count"] == 4

    res_after = client.get("/api/health")
    assert res_after.json()["pieces_count"] == 4


def test_pieces_crud_and_filters(client: TestClient) -> None:
    client.post("/api/pieces/seed")

    machos = client.get("/api/pieces", params={"piece_type": "Macho"}).json()
    assert len(machos) == 2
    assert all(p["piece_type"] == "Macho" for p in machos)

    espadas = client.get("/api/pieces", params={"search": "Espada"}).json()
    assert len(espadas) == 2

    img_bytes = _encode_synthetic_triangle()
    create_res = client.post(
        "/api/pieces",
        data={"name": "Triángulo Test", "material": "Acero", "notes": "Creada en test"},
        files={"image": ("triangulo.png", img_bytes, "image/png")},
    )
    assert create_res.status_code == 201
    created = create_res.json()
    assert created["name"] == "Triángulo Test"
    assert created["piece_type"] == "Hembra"

    patch_res = client.patch(
        f"/api/pieces/{created['id']}",
        json={"name": "Triángulo Actualizado", "notes": "Editado"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["name"] == "Triángulo Actualizado"

    del_res = client.delete(f"/api/pieces/{created['id']}")
    assert del_res.status_code == 204

    get_missing = client.get(f"/api/pieces/{created['id']}")
    assert get_missing.status_code == 404


def test_vision_analyze_match_and_auto_register(client: TestClient, sample_dir: Path) -> None:
    client.post("/api/pieces/seed")

    sample_bytes = (sample_dir / "RodamientoMacho.jpg").read_bytes()
    match_res = client.post(
        "/api/vision/analyze",
        data={"threshold": "0.65"},
        files={"image": ("query.jpg", sample_bytes, "image/jpeg")},
    )
    assert match_res.status_code == 200
    match_data = match_res.json()
    assert match_data["matched"] is True
    assert match_data["best_match"] is not None
    assert match_data["best_match"]["piece"]["name"] == "Rodamiento Macho"
    assert match_data["classification"]["piece_type"] == "Macho"
    assert match_data["preview_threshold_base64"]

    novel_bytes = _encode_synthetic_triangle()
    unmatched_res = client.post(
        "/api/vision/analyze",
        data={
            "threshold": "0.85",
            "auto_register": "true",
            "register_name": "Cuña Triangular",
            "material": "Aluminio",
        },
        files={"image": ("novel.png", novel_bytes, "image/png")},
    )
    assert unmatched_res.status_code == 200
    unmatched_data = unmatched_res.json()
    assert unmatched_data["matched"] is False
    assert unmatched_data["best_match"] is None
    assert unmatched_data["registered_piece"] is not None
    assert unmatched_data["registered_piece"]["name"] == "Cuña Triangular"
    assert unmatched_data["registered_piece"]["material"] == "Aluminio"


def test_upload_size_limit_returns_413(tmp_path: Path, sample_dir: Path) -> None:
    settings = Settings(
        data_dir=tmp_path / "limit_data",
        sample_data_dir=sample_dir,
        max_upload_bytes=64,
    )
    app = create_app(settings)
    oversized = _encode_synthetic_triangle()
    assert len(oversized) > 64

    with TestClient(app) as limited_client:
        create_res = limited_client.post(
            "/api/pieces",
            data={"name": "Too Big", "material": "Madera"},
            files={"image": ("big.png", oversized, "image/png")},
        )
        assert create_res.status_code == 413

        analyze_res = limited_client.post(
            "/api/vision/analyze",
            data={"threshold": "0.65"},
            files={"image": ("big.png", oversized, "image/png")},
        )
        assert analyze_res.status_code == 413


def test_whitespace_validation_and_default_threshold_and_delete_cleanup(
    tmp_path: Path, sample_dir: Path
) -> None:
    settings = Settings(
        data_dir=tmp_path / "data",
        sample_data_dir=sample_dir,
        default_similarity_threshold=0.72,
    )
    app = create_app(settings)
    img_bytes = _encode_synthetic_triangle()

    with TestClient(app) as api_client:
        blank_name = api_client.post(
            "/api/pieces",
            data={"name": "   ", "material": "Acero"},
            files={"image": ("tri.png", img_bytes, "image/png")},
        )
        assert blank_name.status_code == 422

        blank_material = api_client.post(
            "/api/pieces",
            data={"name": "Triangulo", "material": "   "},
            files={"image": ("tri.png", img_bytes, "image/png")},
        )
        assert blank_material.status_code == 422

        created_res = api_client.post(
            "/api/pieces",
            data={"name": "Triangulo Valido", "material": "Acero"},
            files={"image": ("tri.png", img_bytes, "image/png")},
        )
        assert created_res.status_code == 201
        created = created_res.json()
        assert settings.uploads_dir is not None
        uploaded_file = settings.uploads_dir / created["image_filename"]
        assert uploaded_file.exists()

        patch_blank = api_client.patch(
            f"/api/pieces/{created['id']}",
            json={"name": "   "},
        )
        assert patch_blank.status_code == 422

        analyze_blank_mat = api_client.post(
            "/api/vision/analyze",
            data={"material": "   "},
            files={"image": ("tri.png", img_bytes, "image/png")},
        )
        assert analyze_blank_mat.status_code == 422

        analyze_default_thresh = api_client.post(
            "/api/vision/analyze",
            files={"image": ("tri.png", img_bytes, "image/png")},
        )
        assert analyze_default_thresh.status_code == 200
        assert analyze_default_thresh.json()["threshold"] == 0.72

        del_res = api_client.delete(f"/api/pieces/{created['id']}")
        assert del_res.status_code == 204
        assert not uploaded_file.exists()


def test_write_endpoints_require_api_key_when_configured(
    tmp_path: Path, sample_dir: Path
) -> None:
    settings = Settings(
        data_dir=tmp_path / "data",
        sample_data_dir=sample_dir,
        api_key="super-secret-key",
    )
    app = create_app(settings)
    img_bytes = _encode_synthetic_triangle()
    valid_headers = {"X-API-Key": "super-secret-key"}
    invalid_headers = {"X-API-Key": "wrong-key"}

    with TestClient(app) as api_client:
        assert api_client.get("/api/health").status_code == 200
        assert api_client.get("/api/pieces").status_code == 200

        assert api_client.post("/api/pieces/seed").status_code == 401
        assert api_client.post("/api/pieces/seed", headers=invalid_headers).status_code == 401

        create_no_key = api_client.post(
            "/api/pieces",
            data={"name": "Sin Key", "material": "Acero"},
            files={"image": ("tri.png", img_bytes, "image/png")},
        )
        assert create_no_key.status_code == 401

        analyze_readonly = api_client.post(
            "/api/vision/analyze",
            data={"auto_register": "false"},
            files={"image": ("tri.png", img_bytes, "image/png")},
        )
        assert analyze_readonly.status_code == 200

        analyze_autoreg_no_key = api_client.post(
            "/api/vision/analyze",
            data={"auto_register": "true", "register_name": "Auto Sin Key"},
            files={"image": ("tri.png", img_bytes, "image/png")},
        )
        assert analyze_autoreg_no_key.status_code == 401

        seed_ok = api_client.post("/api/pieces/seed", headers=valid_headers)
        assert seed_ok.status_code == 200

        create_ok = api_client.post(
            "/api/pieces",
            headers=valid_headers,
            data={"name": "Con Key", "material": "Acero"},
            files={"image": ("tri.png", img_bytes, "image/png")},
        )
        assert create_ok.status_code == 201
        piece_id = create_ok.json()["id"]

        assert (
            api_client.patch(f"/api/pieces/{piece_id}", json={"name": "Bloqueado"}).status_code
            == 401
        )
        assert (
            api_client.patch(
                f"/api/pieces/{piece_id}",
                headers=valid_headers,
                json={"name": "Actualizado"},
            ).status_code
            == 200
        )

        assert api_client.delete(f"/api/pieces/{piece_id}").status_code == 401
        del_ok = api_client.delete(f"/api/pieces/{piece_id}", headers=valid_headers)
        assert del_ok.status_code == 204


def test_vision_analyze_prefilters_by_piece_type(client: TestClient, sample_dir: Path) -> None:
    seed_res = client.post("/api/pieces/seed")
    assert seed_res.status_code == 200

    img_bytes = (sample_dir / "EspadaHembra.jpg").read_bytes()
    filtered_hembra = client.post(
        "/api/vision/analyze",
        data={"threshold": "0.5", "piece_type": "Hembra"},
        files={"image": ("espada.jpg", img_bytes, "image/jpeg")},
    )
    assert filtered_hembra.status_code == 200
    hembra_candidates = filtered_hembra.json()["top_candidates"]
    assert len(hembra_candidates) > 0
    assert all(c["piece"]["piece_type"] == "Hembra" for c in hembra_candidates)

    filtered_macho = client.post(
        "/api/vision/analyze",
        data={"threshold": "0.5", "piece_type": "Macho"},
        files={"image": ("espada.jpg", img_bytes, "image/jpeg")},
    )
    assert filtered_macho.status_code == 200
    macho_candidates = filtered_macho.json()["top_candidates"]
    assert len(macho_candidates) > 0
    assert all(c["piece"]["piece_type"] == "Macho" for c in macho_candidates)


