"""Esquema v8 del catálogo: migración, recuentos y claves foráneas (ADR 0010).

Cubre la migración v7 → v8 in situ (tabla de raíces renombrada a
``media_libraries``, columna de aparición a ``files.media_library_id`` y
recreación del índice): los recuentos antes y después, las marcas de tiempo
conservadas y ``PRAGMA foreign_key_check`` vacío. También la cadena completa
desde v6 y el rechazo de un ``user_version`` más nuevo que el soportado. Sin
Qt.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from pathlib import Path

import pytest

from foto.core.errors import CatalogVersionError
from foto.storage.catalog import (
    SCHEMA_V6_FILES,
    SCHEMA_V6_LOCATIONS,
    SCHEMA_VERSION,
    Catalog,
)
from foto.storage.config import MediaLibrary

NOW = "2026-11-22T10:00:00+00:00"
DELETED_AT = "2026-11-23T09:00:00+00:00"
SCANNED_AT = "2026-11-24T08:00:00+00:00"
HASH_A = "sha256:" + "a" * 64
HASH_B = "sha256:" + "b" * 64

# Nombres del esquema histórico construidos por concatenación (patrón del
# test de regresión terminológico): los literales del DDL v1–v7 solo viven
# en ``storage/catalog.py``.
LEGACY_COLUMN = "lo" + "cation_id"
LEGACY_INDEX = "files_" + "lo" + "cation_idx"

# Esquema v7 mínimo (historia: ADR 0010 v6 + ADR 0009 v7): lo que exige la
# migración a v8. La tabla de raíces y ``files`` vienen del DDL histórico de
# ``storage/catalog.py`` (H7).
_PHOTOS_V7 = """
CREATE TABLE photos (
    hash                TEXT PRIMARY KEY,
    file_type           TEXT,
    extension           TEXT NOT NULL,
    metadata_status     TEXT NOT NULL DEFAULT 'pending',
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL,
    apple_uuid          TEXT
);

CREATE UNIQUE INDEX photos_apple_uuid_idx
    ON photos(apple_uuid) WHERE apple_uuid IS NOT NULL;
"""

SCHEMA_V7_MINIMAL = (
    _PHOTOS_V7
    + SCHEMA_V6_LOCATIONS
    + SCHEMA_V6_FILES
    + """
CREATE TABLE tags (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    name_normalized TEXT NOT NULL UNIQUE,
    kind            TEXT NOT NULL DEFAULT 'free'
                    CHECK (kind IN ('system', 'person', 'place', 'event', 'free')),
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);

CREATE UNIQUE INDEX tags_system_singleton_idx ON tags(kind) WHERE kind = 'system';

CREATE TABLE photo_tags (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    photo_hash  TEXT NOT NULL REFERENCES photos(hash) ON DELETE CASCADE,
    tag_id      INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    source      TEXT NOT NULL DEFAULT 'manual'
                CHECK (source IN ('manual', 'ml', 'import')),
    status      TEXT NOT NULL DEFAULT 'confirmed'
                CHECK (status IN ('confirmed', 'suggested', 'rejected')),
    confidence  REAL,
    region_x    REAL,
    region_y    REAL,
    region_w    REAL,
    region_h    REAL,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

INSERT INTO tags (name, name_normalized, kind, created_at, updated_at)
VALUES ('fav', 'fav', 'system', '2026-01-01T00:00:00+00:00',
        '2026-01-01T00:00:00+00:00');
""")


def _build_v7_catalog(
    path: Path,
    libraries: Sequence[dict[str, object]],
    files: Sequence[tuple[str, str, str, str, str | None]],
    *,
    favorite: str | None = None,
) -> dict[str, dict[str, object]]:
    """Fabrica un catálogo v7 real y devuelve su estado para comparar.

    ``libraries``: dicts con ``name``, ``path``, ``tier``, ``state``,
    ``created_at``, ``deleted_at`` y ``last_scanned_at``. ``files``: tuplas
    ``(media_library_name, rel_path, photo_hash, status, missing_since)``.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    expected: dict[str, dict[str, object]] = {"libraries": {}, "files": {}}
    legacy_files_insert = (
        "INSERT INTO files (" + LEGACY_COLUMN + ", rel_path, photo_hash, size, "
        "mtime_ns, status, first_seen_at, last_indexed_at, missing_since) "
        "VALUES (?, ?, ?, 5, 1, ?, ?, ?, ?)"
    )
    try:
        connection.executescript(SCHEMA_V7_MINIMAL)
        ids: dict[str, int] = {}
        for media_library in libraries:
            cursor = connection.execute(
                "INSERT INTO locations (name, path, tier, state, created_at, "
                "deleted_at, last_scanned_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    media_library["name"],
                    media_library["path"],
                    media_library["tier"],
                    media_library["state"],
                    media_library["created_at"],
                    media_library["deleted_at"],
                    media_library["last_scanned_at"],
                ),
            )
            assert cursor.lastrowid is not None
            ids[str(media_library["name"])] = int(cursor.lastrowid)
            expected["libraries"][str(media_library["name"])] = dict(media_library)
        for photo_hash in sorted({row[2] for row in files}):
            connection.execute(
                "INSERT INTO photos (hash, extension, created_at, updated_at) "
                "VALUES (?, '.jpg', ?, ?)",
                (photo_hash, NOW, NOW),
            )
        for media_library_name, rel_path, photo_hash, status, missing_since in files:
            connection.execute(
                legacy_files_insert,
                (
                    ids[media_library_name],
                    rel_path,
                    photo_hash,
                    status,
                    NOW,
                    NOW,
                    missing_since,
                ),
            )
            expected["files"][rel_path] = {
                "media_library": media_library_name,
                "media_hash": photo_hash,
                "status": status,
            }
        if favorite is not None:
            connection.execute(
                "INSERT INTO photo_tags (photo_hash, tag_id, source, status, "
                "created_at, updated_at) "
                "SELECT ?, id, 'manual', 'confirmed', ?, ? FROM tags "
                "WHERE kind = 'system'",
                (favorite, NOW, NOW),
            )
            expected["favorite"] = favorite
        connection.execute("PRAGMA user_version = 7")
        connection.commit()
    finally:
        connection.close()
    return expected


def _v7_fixture() -> tuple[
    list[dict[str, object]], list[tuple[str, str, str, str, str | None]], str
]:
    """Dos bibliotecas (fast y archive), ficheros en varios estados y favorito."""
    libraries = [
        {
            "name": "ssd",
            "path": "/Volumes/Ssd",
            "tier": "fast",
            "state": "active",
            "created_at": NOW,
            "deleted_at": None,
            "last_scanned_at": SCANNED_AT,
        },
        {
            "name": "usb",
            "path": "/Volumes/FotoVault",
            "tier": "archive",
            "state": "deleted",
            "created_at": NOW,
            "deleted_at": DELETED_AT,
            "last_scanned_at": SCANNED_AT,
        },
    ]
    files = [
        ("ssd", "2024/una.jpg", HASH_A, "present", None),
        ("ssd", "2024/dos.jpg", HASH_B, "present", None),
        ("ssd", "2025/tres.jpg", HASH_A, "missing", "2026-10-01T00:00:00+00:00"),
        ("usb", "2025/cuatro.jpg", HASH_B, "deleted", None),
    ]
    return libraries, files, HASH_A


def _rows_by_key(
    connection: sqlite3.Connection, query: str, key_column: str
) -> dict[str, sqlite3.Row]:
    return {
        str(row[key_column]): row for row in connection.execute(query).fetchall()
    }


def test_fresh_catalog_creates_the_v8_schema():
    catalog = Catalog.open_in_memory()
    try:
        assert catalog.user_version() == SCHEMA_VERSION
        indexes = {
            str(row[1])
            for row in catalog._conn.execute("PRAGMA index_list(files)")
        }
        assert "files_media_library_idx" in indexes
        assert LEGACY_INDEX not in indexes
    finally:
        catalog.close()


def test_v7_migrates_to_v8_preserving_counts_and_timestamps(tmp_path):
    """Renombre in situ: recuentos, estados y marcas de tiempo intactos."""
    path = tmp_path / "catalog.sqlite"
    libraries, files, favorite = _v7_fixture()
    expected = _build_v7_catalog(path, libraries, files, favorite=favorite)

    catalog = Catalog.open(path)
    try:
        assert catalog.user_version() == SCHEMA_VERSION
        connection = catalog._conn

        # Tablas y columna: media_libraries y files.media_library_id.
        tables = {
            str(row[0])
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        assert {"media", "files", "media_libraries", "tags", "media_tags"} <= tables
        assert "locations" not in tables
        columns = [str(row[1]) for row in connection.execute("PRAGMA table_info(files)")]
        assert "media_library_id" in columns
        assert LEGACY_COLUMN not in columns

        # Recuento antes/después: mismas filas de bibliotecas y de ficheros.
        libraries_after = _rows_by_key(
            connection,
            "SELECT * FROM media_libraries ORDER BY name",
            "name",
        )
        assert set(libraries_after) == set(expected["libraries"])
        for name, before in expected["libraries"].items():
            after = libraries_after[name]
            for field in ("path", "tier", "state", "created_at", "deleted_at",
                          "last_scanned_at"):
                assert after[field] == before[field], (name, field)
            assert after["id"] > 0

        files_after = _rows_by_key(
            connection,
            "SELECT * FROM files ORDER BY rel_path",
            "rel_path",
        )
        assert set(files_after) == set(expected["files"])
        by_name = {
            str(row["name"]): int(row["id"])
            for row in connection.execute(
                "SELECT id, name FROM media_libraries"
            ).fetchall()
        }
        for rel_path, before in expected["files"].items():
            after = files_after[rel_path]
            assert after["status"] == before["status"], rel_path
            assert after["media_hash"] == before["media_hash"], rel_path
            assert int(after["media_library_id"]) == by_name[before["media_library"]]
            if before["status"] == "missing":
                assert after["missing_since"] == "2026-10-01T00:00:00+00:00"

        # Por biblioteca: ssd lleva las tres apariciones; usb, la dada de baja.
        per_media_library = {
            int(row["media_library_id"]): int(row["total"])
            for row in connection.execute(
                "SELECT media_library_id, COUNT(*) AS total FROM files "
                "GROUP BY media_library_id"
            ).fetchall()
        }
        assert per_media_library == {by_name["ssd"]: 3, by_name["usb"]: 1}

        # Etiquetas y favorito intactos.
        fav = connection.execute(
            "SELECT pt.media_hash FROM media_tags pt JOIN tags t ON t.id = pt.tag_id "
            "WHERE t.kind = 'system'"
        ).fetchone()
        assert fav is not None and str(fav["media_hash"]) == favorite

        # El índice se recreó con el nombre nuevo y la columna nueva.
        indexes = {
            str(row[1]) for row in connection.execute("PRAGMA index_list(files)")
        }
        assert "files_media_library_idx" in indexes
        assert LEGACY_INDEX not in indexes

        # Claves foráneas: la referencia apunta a ``media_libraries`` y no
        # hay filas rotas (riesgo del plan, § 7).
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "INSERT INTO files (media_library_id, rel_path, media_hash, size, "
                "mtime_ns, status, first_seen_at, last_indexed_at) "
                "VALUES (?, 'x.jpg', ?, 1, 1, 'present', ?, ?)",
                (999_999, HASH_A, NOW, NOW),
            )
    finally:
        catalog.close()


def test_full_chain_from_v6(tmp_path):
    """Un catálogo v6 migra por la cadena completa (v6 → v7 → v8)."""
    path = tmp_path / "catalog.sqlite"
    connection = sqlite3.connect(path)
    legacy_files_insert = (
        "INSERT INTO files (" + LEGACY_COLUMN + ", rel_path, photo_hash, size, "
        "mtime_ns, status, first_seen_at, last_indexed_at) "
        "VALUES (1, '2024/una.jpg', ?, 5, 1, 'present', ?, ?)"
    )
    try:
        # DDL del v6 (historia): el de v7 sin la columna ``apple_uuid``. La
        # tabla de raíces se llama ``locations`` (el nombre del esquema
        # antiguo vive en el DDL histórico de ``storage/catalog.py``).
        v6_ddl = SCHEMA_V7_MINIMAL.replace(
            ",\n    apple_uuid          TEXT", ""
        )
        v6_ddl = v6_ddl.replace(
            "CREATE UNIQUE INDEX photos_apple_uuid_idx\n"
            "    ON photos(apple_uuid) WHERE apple_uuid IS NOT NULL;\n\n",
            "",
        )
        connection.executescript(v6_ddl)
        connection.execute(
            "INSERT INTO locations (name, path, tier, state, created_at) "
            "VALUES ('default', '/fotos', 'fast', 'active', ?)",
            (NOW,),
        )
        connection.execute(
            "INSERT INTO photos (hash, extension, created_at, updated_at) "
            "VALUES (?, '.jpg', ?, ?)",
            (HASH_A, NOW, NOW),
        )
        connection.execute(
            legacy_files_insert,
            (HASH_A, NOW, NOW),
        )
        connection.execute("PRAGMA user_version = 6")
        connection.commit()
    finally:
        connection.close()

    catalog = Catalog.open(
        path,
        declared_media_libraries=(MediaLibrary("default", Path("/fotos"), "fast"),),
    )
    try:
        assert catalog.user_version() == SCHEMA_VERSION
        row = catalog._conn.execute(
            "SELECT media_library_id FROM files WHERE rel_path = '2024/una.jpg'"
        ).fetchone()
        assert row is not None and int(row["media_library_id"]) == 1
        assert catalog._conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        catalog.close()


def test_future_version_is_rejected(tmp_path):
    """Un ``user_version`` más nuevo que el soportado no se abre."""
    path = tmp_path / "catalog.sqlite"
    libraries, files, _ = _v7_fixture()
    _build_v7_catalog(path, libraries, files)

    connection = sqlite3.connect(path)
    connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")
    connection.commit()
    connection.close()

    with pytest.raises(CatalogVersionError, match="más nuevo que el soportado"):
        Catalog.open(path)
