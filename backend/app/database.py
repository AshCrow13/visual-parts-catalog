import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from app.schemas import PieceResponse, PieceType


class PieceRepository:
    """SQLite persistence layer for registered visual parts."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 15000")
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def init_db(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS pieces (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    piece_type TEXT NOT NULL,
                    material TEXT NOT NULL,
                    notes TEXT NOT NULL DEFAULT '',
                    image_filename TEXT NOT NULL,
                    width INTEGER NOT NULL,
                    height INTEGER NOT NULL,
                    white_area_pct REAL NOT NULL,
                    contour_count INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute("PRAGMA journal_mode = WAL")

    @staticmethod
    def _row_to_piece(row: sqlite3.Row) -> PieceResponse:
        filename = row["image_filename"]
        return PieceResponse(
            id=row["id"],
            name=row["name"],
            piece_type=row["piece_type"],
            material=row["material"],
            notes=row["notes"],
            image_filename=filename,
            image_url=f"/uploads/{filename}",
            width=row["width"],
            height=row["height"],
            white_area_pct=row["white_area_pct"],
            contour_count=row["contour_count"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def create_piece(
        self,
        *,
        name: str,
        piece_type: PieceType,
        material: str,
        notes: str,
        image_filename: str,
        width: int,
        height: int,
        white_area_pct: float,
        contour_count: int,
    ) -> PieceResponse:
        piece_id = str(uuid.uuid4())
        now = datetime.now(UTC).isoformat()
        clean_name = name.strip()
        clean_material = material.strip()
        clean_notes = notes.strip()
        rounded_white_area = round(white_area_pct, 2)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO pieces (
                    id, name, piece_type, material, notes, image_filename,
                    width, height, white_area_pct, contour_count, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    piece_id,
                    clean_name,
                    piece_type,
                    clean_material,
                    clean_notes,
                    image_filename,
                    width,
                    height,
                    rounded_white_area,
                    contour_count,
                    now,
                    now,
                ),
            )
        return PieceResponse(
            id=piece_id,
            name=clean_name,
            piece_type=piece_type,
            material=clean_material,
            notes=clean_notes,
            image_filename=image_filename,
            image_url=f"/uploads/{image_filename}",
            width=width,
            height=height,
            white_area_pct=rounded_white_area,
            contour_count=contour_count,
            created_at=now,
            updated_at=now,
        )

    def list_pieces(
        self,
        *,
        search: str | None = None,
        piece_type: str | None = None,
        material: str | None = None,
    ) -> list[PieceResponse]:
        clauses: list[str] = []
        params: list[str] = []

        if search and search.strip():
            escaped_search = (
                search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            )
            term = f"%{escaped_search}%"
            clauses.append(
                "(name LIKE ? ESCAPE '\\' OR notes LIKE ? ESCAPE '\\' "
                "OR material LIKE ? ESCAPE '\\')"
            )
            params.extend([term, term, term])
        if piece_type and piece_type.strip():
            clauses.append("piece_type = ?")
            params.append(piece_type.strip())
        if material and material.strip():
            escaped_material = (
                material.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            )
            clauses.append("material LIKE ? ESCAPE '\\'")
            params.append(f"%{escaped_material}%")

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        query = f"SELECT * FROM pieces {where_sql} ORDER BY created_at DESC"

        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._row_to_piece(row) for row in rows]

    def get_piece(self, piece_id: str) -> PieceResponse | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM pieces WHERE id = ?", (piece_id,)).fetchone()
        return self._row_to_piece(row) if row is not None else None

    def get_piece_by_name(self, name: str) -> PieceResponse | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM pieces WHERE LOWER(name) = LOWER(?)",
                (name.strip(),),
            ).fetchone()
        return self._row_to_piece(row) if row is not None else None

    def update_piece(
        self,
        piece_id: str,
        *,
        name: str | None = None,
        piece_type: PieceType | None = None,
        material: str | None = None,
        notes: str | None = None,
    ) -> PieceResponse | None:
        existing = self.get_piece(piece_id)
        if existing is None:
            return None

        updated_name = name.strip() if name is not None else existing.name
        updated_type = piece_type if piece_type is not None else existing.piece_type
        updated_material = material.strip() if material is not None else existing.material
        updated_notes = notes.strip() if notes is not None else existing.notes
        now = datetime.now(UTC).isoformat()

        with self._connect() as conn:
            conn.execute(
                """
                UPDATE pieces
                SET name = ?, piece_type = ?, material = ?, notes = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    updated_name,
                    updated_type,
                    updated_material,
                    updated_notes,
                    now,
                    piece_id,
                ),
            )
        return existing.model_copy(
            update={
                "name": updated_name,
                "piece_type": updated_type,
                "material": updated_material,
                "notes": updated_notes,
                "updated_at": now,
            }
        )

    def delete_piece(self, piece_id: str) -> PieceResponse | None:
        existing = self.get_piece(piece_id)
        if existing is None:
            return None
        with self._connect() as conn:
            conn.execute("DELETE FROM pieces WHERE id = ?", (piece_id,))
        return existing

    def count_pieces(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM pieces").fetchone()
        return int(row["cnt"]) if row is not None else 0
