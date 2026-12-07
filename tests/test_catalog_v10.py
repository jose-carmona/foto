"""Esquema v10 del catálogo: migración, recuentos y claves foráneas (ADR 0006).

Cubre la migración v9 → v10 in situ (tabla de asignaciones renombrada a
``media_tags`` y sus tres índices recreados con nombre nuevo): los recuentos
antes y después, todas las asignaciones conservadas —incluidas las
``rejected`` y las con región—, las marcas de tiempo y los ``region_*``
intactos, ``PRAGMA foreign_key_check`` vacío, la cadena completa desde v6 y
el rechazo de un ``user_version`` más nuevo que el soportado. Sin Qt.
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

NOW = "2026-12-05T10:00:00+00:00"
HASH_A = "sha256:" + "a" * 64
HASH_B = "sha256:" + "b" * 64
HASH_C = "sha256:" + "c" * 64

# Esquema v9 mínimo (historia: ADR 0010 v8 + ADR 0002 v9): lo que exige la
# migración a v10. La tabla de asignaciones se llama ``photo_tags`` y su
# columna de identidad ya es ``media_hash``.
_PHOTOS_V9 = """
CREATE TABLE media (
    hash                TEXT PRIMARY KEY,
    file_type           TEXT,
    extension           TEXT NOT NULL,
    metadata_status     TEXT NOT NULL DEFAULT 'pending',
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL,
    apple_uuid          TEXT
);

CREATE UNIQUE INDEX media_apple_uuid_idx
    ON media(apple_uuid) WHERE apple_uuid IS NOT NULL;
"""

_MEDIA_LIBRARIES_V9 = """
CREATE TABLE media_libraries (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL UNIQUE,
    path            TEXT NOT NULL,
    tier            TEXT NOT NULL CHECK (tier IN ('fast', 'archive')),
    state           TEXT NOT NULL DEFAULT 'active'
                    CHECK (state IN ('active', 'deleted')),
    created_at      TEXT NOT NULL,
    deleted_at      TEXT,
    last_scanned_at TEXT
);
"""

_FILES_V9 = """
CREATE TABLE files (
    media_library_id INTEGER NOT NULL REFERENCES media_libraries(id),
    rel_path         TEXT NOT NULL,
    media_hash       TEXT NOT NULL REFERENCES media(hash) ON DELETE RESTRICT,
    size             INTEGER NOT NULL,
    mtime_ns         INTEGER NOT NULL,
    inode            INTEGER,
    device           INTEGER,
    status           TEXT NOT NULL DEFAULT 'present'
                     CHECK (status IN ('present', 'missing', 'deleted')),
    first_seen_at    TEXT NOT NULL,
    last_indexed_at  TEXT NOT NULL,
    missing_since    TEXT,
    PRIMARY KEY (media_library_id, rel_path)
);

CREATE INDEX files_media_library_idx ON files(media_library_id);
CREATE INDEX files_media_hash_idx ON files(media_hash);
"""

SCHEMA_V9_MINIMAL = (
    _PHOTOS_V9
    + _MEDIA_LIBRARIES_V9
    + _FILES_V9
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
    media_hash  TEXT NOT NULL REFERENCES media(hash) ON DELETE CASCADE,
    tag_id      INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    source      TEXT NOT NULL DEFAULT 'manual'
                CHECK (source IN ('manual', 'ml', 'import')),
    status      TEXT NOT NULL DEFAULT 'confirmed'
                CHECK (status IN ('confirmed', 'suggested', 'rejected')),
    confidence  REAL CHECK (confidence IS NULL
                        OR (confidence >= 0.0 AND confidence <= 1.0)),
    region_x    REAL,
    region_y    REAL,
    region_w    REAL,
    region_h    REAL,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

CREATE UNIQUE INDEX photo_tags_assign_unique_idx
    ON photo_tags (media_hash, tag_id,
                   COALESCE(region_x, -1.0), COALESCE(region_y, -1.0),
                   COALESCE(region_w, -1.0), COALESCE(region_h, -1.0));

CREATE INDEX photo_tags_media_hash_idx ON photo_tags(media_hash);
CREATE INDEX photo_tags_tag_idx   ON photo_tags(tag_id);

INSERT INTO tags (name, name_normalized, kind, created_at, updated_at)
VALUES ('fav', 'fav', 'system', '2026-01-01T00:00:00+00:00',
        '2026-01-01T00:00:00+00:00');
""")
# Índice de la época del nombre de la columna (la v9 no renombra índices de
# ``photo_tags``): la fixture usa el nombre histórico del índice de hash.
SCHEMA_V9_MINIMAL = SCHEMA_V9_MINIMAL.replace(
    "CREATE INDEX photo_tags_media_hash_idx ON photo_tags(media_hash);",
    "CREATE INDEX photo_tags_photo_idx ON photo_tags(media_hash);",
)


def _build_v9_catalog(
    path: Path,
    libraries: Sequence[dict[str, object]],
    assignments: Sequence[tuple[str, int, str, str, str | None]],
) -> dict[str, object]:
    """Fabrica un catálogo v9 real y devuelve su estado para comparar.

    ``assignments``: ``(media_hash, tag_id, status, source, region_x)``; la
    región viaja completa (0.2, 0.1, 0.3, 0.4) cuando ``region_x`` no es
    ``None``.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    expected: dict[str, object] = {"assignments": []}
    try:
        connection.executescript(SCHEMA_V9_MINIMAL)
        ids: dict[str, int] = {}
        for media_library in libraries:
            cursor = connection.execute(
                "INSERT INTO media_libraries (name, path, tier, state, "
                "created_at) VALUES (?, ?, ?, 'active', ?)",
                (
                    media_library["name"],
                    media_library["path"],
                    media_library["tier"],
                    media_library["created_at"],
                ),
            )
            ids[str(media_library["name"])] = int(cursor.lastrowid)
        for index, photo_hash in enumerate((HASH_A, HASH_B, HASH_C), start=1):
            connection.execute(
                "INSERT INTO media (hash, extension, created_at, updated_at) "
                "VALUES (?, '.jpg', ?, ?)",
                (photo_hash, NOW, NOW),
            )
            connection.execute(
                "INSERT INTO files (media_library_id, rel_path, media_hash, "
                "size, mtime_ns, status, first_seen_at, last_indexed_at) "
                "VALUES (?, ?, ?, 5, 1, 'present', ?, ?)",
                (ids["ssd"], f"2024/x{index}.jpg", photo_hash, NOW, NOW),
            )
        for media_hash, tag_id, status, source, region_x in assignments:
            connection.execute(
                "INSERT INTO photo_tags (media_hash, tag_id, source, status, "
                "region_x, region_y, region_w, region_h, created_at, "
                "updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    media_hash,
                    tag_id,
                    source,
                    status,
                    region_x,
                    0.1 if region_x is not None else None,
                    0.3 if region_x is not None else None,
                    0.4 if region_x is not None else None,
                    NOW,
                    NOW,
                ),
            )
            expected["assignments"].append(
                {
                    "media_hash": media_hash,
                    "tag_id": tag_id,
                    "source": source,
                    "status": status,
                    "region": None if region_x is None
                    else (region_x, 0.1, 0.3, 0.4),
                    "created_at": NOW,
                    "updated_at": NOW,
                }
            )
        connection.execute("PRAGMA user_version = 9")
        connection.commit()
    finally:
        connection.close()
    return expected


def test_fresh_catalog_creates_the_v10_schema():
    catalog = Catalog.open_in_memory()
    try:
        assert catalog.user_version() == SCHEMA_VERSION
        tables = {
            str(row[0])
            for row in catalog._conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        assert {"media", "files", "media_libraries", "tags", "media_tags"} <= tables
        assert "photo_tags" not in tables
        indexes = {
            str(row[0])
            for row in catalog._conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'index'"
            )
        }
        assert {
            "media_tags_assign_unique_idx",
            "media_tags_media_hash_idx",
            "media_tags_tag_idx",
        } <= indexes
        for legacy in (
            "photo_tags_assign_unique_idx",
            "photo_tags_photo_idx",
            "photo_tags_tag_idx",
        ):
            assert legacy not in indexes
    finally:
        catalog.close()


def test_v9_migrates_to_v10_preserving_all_assignments(tmp_path):
    """Renombre in situ: todas las asignaciones —rechazadas y con región— intactas."""
    path = tmp_path / "catalog.sqlite"
    libraries = [
        {"name": "ssd", "path": "/Volumes/Ssd", "tier": "fast", "created_at": NOW},
    ]
    # Favorito completo, sugerida con región, rechazada e importada con región.
    assignments = [
        (HASH_A, 1, "confirmed", "manual", None),
        (HASH_B, 1, "suggested", "ml", 0.2),
        (HASH_B, 1, "rejected", "import", None),
        (HASH_C, 1, "suggested", "import", 0.5),
    ]
    expected = _build_v9_catalog(path, libraries, assignments)

    catalog = Catalog.open(path)
    try:
        assert catalog.user_version() == SCHEMA_VERSION
        conn = catalog._conn

        rows = conn.execute(
            "SELECT pt.media_hash, pt.tag_id, pt.source, pt.status, "
            "pt.region_x, pt.region_y, pt.region_w, pt.region_h, "
            "pt.created_at, pt.updated_at "
            "FROM media_tags pt ORDER BY pt.id"
        ).fetchall()
        got = [
            {
                "media_hash": str(row["media_hash"]),
                "tag_id": int(row["tag_id"]),
                "source": str(row["source"]),
                "status": str(row["status"]),
                "region": (
                    None
                    if row["region_x"] is None
                    else (float(row["region_x"]), float(row["region_y"]),
                          float(row["region_w"]), float(row["region_h"]))
                ),
                "created_at": str(row["created_at"]),
                "updated_at": str(row["updated_at"]),
            }
            for row in rows
        ]
        assert got == expected["assignments"]

        # Recuentos antes/después: ni ítems ni apariciones cambian.
        assert conn.execute("SELECT COUNT(*) FROM media").fetchone()[0] == 3
        assert conn.execute("SELECT COUNT(*) FROM files").fetchone()[0] == 3
        assert conn.execute("SELECT COUNT(*) FROM tags").fetchone()[0] == 1

        # Los tres índices nuevos existen y los de la época no.
        indexes = {
            str(row[0])
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'index'"
            )
        }
        assert {
            "media_tags_assign_unique_idx",
            "media_tags_media_hash_idx",
            "media_tags_tag_idx",
        } <= indexes
        assert "photo_tags_assign_unique_idx" not in indexes

        # La unicidad de asignaciones sigue en el esquema: la región completa
        # de la misma pareja ítem–etiqueta es única.
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO media_tags (media_hash, tag_id, source, status, "
                "region_x, region_y, region_w, region_h, created_at, "
                "updated_at) VALUES (?, 1, 'manual', 'confirmed', "
                "NULL, NULL, NULL, NULL, ?, ?)",
                (HASH_A, NOW, NOW),
            )

        # Claves foráneas: la referencia apunta a ``media(hash)`` y no hay
        # filas rotas (riesgo del plan, § 7).
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        catalog.close()


def test_full_chain_from_v6(tmp_path):
    """Un catálogo v6 migra por la cadena completa (v6 → … → v10)."""
    path = tmp_path / "catalog.sqlite"
    connection = sqlite3.connect(path)
    try:
        # DDL del v6 (historia): ``locations`` y ``files(location_id, …)``;
        # la tabla de asignaciones es ``photo_tags`` con ``photo_hash``.
        connection.executescript(
            SCHEMA_V6_LOCATIONS
            + SCHEMA_V6_FILES
            + """
CREATE TABLE photos (
    hash                TEXT PRIMARY KEY,
    file_type           TEXT,
    extension           TEXT NOT NULL,
    metadata_status     TEXT NOT NULL DEFAULT 'pending',
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL
);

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
"""
        )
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
            "INSERT INTO files (location_id, rel_path, photo_hash, size, "
            "mtime_ns, status, first_seen_at, last_indexed_at) "
            "VALUES (1, '2024/una.jpg', ?, 5, 1, 'present', ?, ?)",
            (HASH_A, NOW, NOW),
        )
        # Sugerida con región y rechazada: viajan por la cadena completa.
        connection.execute(
            "INSERT INTO photo_tags (photo_hash, tag_id, source, status, "
            "region_x, region_y, region_w, region_h, created_at, updated_at) "
            "VALUES (?, 1, 'ml', 'suggested', 0.2, 0.1, 0.3, 0.4, ?, ?)",
            (HASH_A, NOW, NOW),
        )
        connection.execute(
            "INSERT INTO photo_tags (photo_hash, tag_id, source, status, "
            "created_at, updated_at) "
            "SELECT ?, id, 'import', 'rejected', ?, ? FROM tags "
            "WHERE kind = 'system'",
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
        rows = catalog._conn.execute(
            "SELECT pt.media_hash, pt.status, pt.source, pt.region_x "
            "FROM media_tags pt ORDER BY pt.id"
        ).fetchall()
        assert [
            (str(row["media_hash"]), str(row["status"]), str(row["source"]),
             row["region_x"])
            for row in rows
        ] == [
            (HASH_A, "suggested", "ml", 0.2),
            (HASH_A, "rejected", "import", None),
        ]
        assert catalog._conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        catalog.close()


def test_future_version_is_rejected(tmp_path):
    """Un ``user_version`` más nuevo que el soportado no se abre."""
    path = tmp_path / "catalog.sqlite"
    libraries = [
        {"name": "ssd", "path": "/Volumes/Ssd", "tier": "fast", "created_at": NOW},
    ]
    _build_v9_catalog(path, libraries, [])

    connection = sqlite3.connect(path)
    connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")
    connection.commit()
    connection.close()

    with pytest.raises(CatalogVersionError, match="más nuevo que el soportado"):
        Catalog.open(path)
