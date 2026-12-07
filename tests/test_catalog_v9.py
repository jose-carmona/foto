"""Esquema v9 del catálogo: migración, recuentos y claves foráneas (ADR 0002).

Cubre la migración v8 → v9 in situ (tabla de ítems renombrada a ``media``,
columna de identidad a ``media_hash`` en ``files`` **y** en ``photo_tags``, e
índices recreados con nombre nuevo): los recuentos antes y después, las
marcas de tiempo conservadas, las asignaciones intactas y ``PRAGMA
foreign_key_check`` vacío. También la cadena completa desde v6 y el rechazo
de un ``user_version`` más nuevo que el soportado. Sin Qt. Al abrir, el
catálogo queda en el esquema vigente (v10: la tabla de asignaciones es
``media_tags``).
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
LATER = "2026-12-05T11:00:00+00:00"
HASH_A = "sha256:" + "a" * 64
HASH_B = "sha256:" + "b" * 64
UUID = "UUID-DE-PRUEBA"

# Esquema v8 mínimo (historia: ADR 0010): lo que exige la migración a v9.
# La tabla de raíces es ``media_libraries`` y la columna de aparición,
# ``files.media_library_id``; la identidad de ``photo_tags`` sigue siendo
# ``photo_hash`` hasta la v10.
_PHOTOS_V8 = """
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

_MEDIA_LIBRARIES_V8 = """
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

_FILES_V8 = """
CREATE TABLE files (
    media_library_id INTEGER NOT NULL REFERENCES media_libraries(id),
    rel_path         TEXT NOT NULL,
    photo_hash       TEXT NOT NULL REFERENCES photos(hash) ON DELETE RESTRICT,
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
"""

SCHEMA_V8_MINIMAL = (
    _PHOTOS_V8
    + _MEDIA_LIBRARIES_V8
    + _FILES_V8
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
    confidence  REAL CHECK (confidence IS NULL
                        OR (confidence >= 0.0 AND confidence <= 1.0)),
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


def _build_v8_catalog(
    path: Path,
    libraries: Sequence[dict[str, object]],
    files: Sequence[tuple[str, str, str, str, str | None]],
    *,
    assignments: Sequence[tuple[str, int, str, str | None]] = (),
) -> dict[str, object]:
    """Fabrica un catálogo v8 real y devuelve su estado para comparar.

    ``libraries``: dicts con ``name``, ``path``, ``tier`` y ``created_at``.
    ``files``: tuplas ``(media_library_name, rel_path, photo_hash, status,
    missing_since)``. ``assignments``: ``(media_hash, tag_id, status,
    region_x)`` sobre el hash indicado (las etiquetas son la ``fav`` del
    sembrado y, si ``tag_id`` es 2, una segunda etiqueta creada al vuelo).
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    expected: dict[str, object] = {"libraries": {}, "files": {}}
    try:
        connection.executescript(SCHEMA_V8_MINIMAL)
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
                "INSERT INTO files (media_library_id, rel_path, photo_hash, "
                "size, mtime_ns, status, first_seen_at, last_indexed_at, "
                "missing_since) VALUES (?, ?, ?, 5, 1, ?, ?, ?, ?)",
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
                "missing_since": missing_since,
            }
        for media_hash, tag_id, status, region_x in assignments:
            connection.execute(
                "INSERT INTO photo_tags (photo_hash, tag_id, source, status, "
                "region_x, region_y, region_w, region_h, created_at, "
                "updated_at) VALUES (?, ?, 'manual', ?, ?, ?, ?, ?, ?, ?)",
                (
                    media_hash,
                    tag_id,
                    status,
                    region_x,
                    0.1 if region_x is not None else None,
                    0.3 if region_x is not None else None,
                    0.4 if region_x is not None else None,
                    NOW,
                    NOW,
                ),
            )
        connection.execute("PRAGMA user_version = 8")
        connection.commit()
    finally:
        connection.close()
    return expected


def _v8_fixture() -> tuple[
    list[dict[str, object]],
    list[tuple[str, str, str, str, str | None]],
    list[tuple[str, int, str, str | None]],
    str,
]:
    """Dos bibliotecas, ficheros presentes y ausentes, asignaciones y Apple."""
    libraries = [
        {"name": "ssd", "path": "/Volumes/Ssd", "tier": "fast", "created_at": NOW},
        {"name": "usb", "path": "/Volumes/FotoVault", "tier": "archive",
         "created_at": NOW},
    ]
    files = [
        ("ssd", "2024/una.jpg", HASH_A, "present", None),
        ("ssd", "2024/dos.jpg", HASH_B, "present", None),
        ("ssd", "2025/tres.jpg", HASH_A, "missing", "2026-10-01T00:00:00+00:00"),
        ("usb", "2025/cuatro.jpg", HASH_B, "present", None),
    ]
    # Asignaciones: favorito completo, sugerida con región y rechazada.
    assignments = [
        (HASH_A, 1, "confirmed", None),
        (HASH_B, 1, "suggested", "0.2"),
        (HASH_B, 1, "rejected", None),
    ]
    return libraries, files, assignments, HASH_A


def test_fresh_catalog_creates_the_v9_schema():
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
        assert "photos" not in tables
        columns_files = [
            str(row[1])
            for row in catalog._conn.execute("PRAGMA table_info(files)")
        ]
        assert "media_hash" in columns_files and "photo_hash" not in columns_files
        columns_tags = [
            str(row[1])
            for row in catalog._conn.execute("PRAGMA table_info(media_tags)")
        ]
        assert "media_hash" in columns_tags and "photo_hash" not in columns_tags
        indexes = {
            str(row[0])
            for row in catalog._conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'index'"
            )
        }
        assert {"files_media_hash_idx", "media_apple_uuid_idx"} <= indexes
        assert "files_photo_hash_idx" not in indexes
        assert "photos_apple_uuid_idx" not in indexes
    finally:
        catalog.close()


def test_v8_migrates_to_v9_preserving_counts_and_timestamps(tmp_path):
    """Renombre in situ: recuentos, estados, asignaciones y tiempo intactos."""
    path = tmp_path / "catalog.sqlite"
    libraries, files, assignments, _favorite = _v8_fixture()
    expected = _build_v8_catalog(path, libraries, files, assignments=assignments)

    connection = sqlite3.connect(path)
    connection.execute(
        "INSERT INTO photos (hash, extension, created_at, updated_at, "
        "apple_uuid) VALUES (?, '.jpg', ?, ?, ?)",
        (UUID, NOW, NOW, UUID),
    )
    connection.execute("PRAGMA user_version = 8")
    connection.commit()
    connection.close()

    catalog = Catalog.open(path)
    try:
        assert catalog.user_version() == SCHEMA_VERSION
        conn = catalog._conn

        # Recuentos antes/después: mismas filas de bibliotecas y de ficheros,
        # por biblioteca y por estado.
        files_after = conn.execute(
            "SELECT * FROM files ORDER BY rel_path"
        ).fetchall()
        assert len(files_after) == len(expected["files"])
        per_status: dict[str, int] = {}
        per_media_library: dict[int, int] = {}
        for row in files_after:
            before = expected["files"][str(row["rel_path"])]
            assert str(row["status"]) == before["status"]
            assert str(row["media_hash"]) == before["media_hash"]
            assert int(row["media_library_id"]) == (
                1 if before["media_library"] == "ssd" else 2
            )
            assert str(row["first_seen_at"]) == NOW
            assert str(row["last_indexed_at"]) == NOW
            if before["missing_since"] is not None:
                assert str(row["missing_since"]) == before["missing_since"]
            per_status[str(row["status"])] = per_status.get(str(row["status"]), 0) + 1
            per_media_library[int(row["media_library_id"])] = (
                per_media_library.get(int(row["media_library_id"]), 0) + 1
            )
        assert per_status == {"present": 3, "missing": 1}
        assert per_media_library == {1: 3, 2: 1}
        assert conn.execute("SELECT COUNT(*) FROM media").fetchone()[0] == 3

        # Marcas de tiempo del ítem conservadas.
        row = conn.execute(
            "SELECT created_at, updated_at FROM media WHERE hash = ?",
            (HASH_A,),
        ).fetchone()
        assert (str(row["created_at"]), str(row["updated_at"])) == (NOW, NOW)

        # Asignaciones intactas, incluida la rechazada y la con región.
        tags_after = conn.execute(
            "SELECT pt.media_hash, pt.tag_id, pt.status, pt.region_x "
            "FROM media_tags pt ORDER BY pt.id"
        ).fetchall()
        assert [(str(r["media_hash"]), int(r["tag_id"]), str(r["status"]),
                 r["region_x"]) for r in tags_after] == [
            (HASH_A, 1, "confirmed", None),
            (HASH_B, 1, "suggested", 0.2),
            (HASH_B, 1, "rejected", None),
        ]

        # La columna de Apple viaja con el renombre y su índice único sigue.
        row = conn.execute(
            "SELECT apple_uuid FROM media WHERE hash = ?", (UUID,)
        ).fetchone()
        assert row is not None and str(row["apple_uuid"]) == UUID
        indexes = {
            str(row[0])
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'index'"
            )
        }
        assert "media_apple_uuid_idx" in indexes
        assert "photos_apple_uuid_idx" not in indexes
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "UPDATE media SET apple_uuid = ? WHERE hash = ?", (UUID, HASH_A)
            )

        # Claves foráneas: las referencias apuntan a ``media(hash)`` y no hay
        # filas rotas (riesgo del plan, § 7).
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        catalog.close()


def test_full_chain_from_v6(tmp_path):
    """Un catálogo v6 migra por la cadena completa (v6 → … → v9)."""
    path = tmp_path / "catalog.sqlite"
    connection = sqlite3.connect(path)
    try:
        # DDL del v6 (historia): ``locations`` y ``files(location_id, …)``.
        # El nombre del esquema antiguo vive en el DDL histórico de
        # ``storage/catalog.py`` (H7).
        v6_ddl = SCHEMA_V8_MINIMAL
        v6_ddl = v6_ddl.replace(
            "CREATE UNIQUE INDEX photos_apple_uuid_idx\n"
            "    ON photos(apple_uuid) WHERE apple_uuid IS NOT NULL;\n\n",
            "",
        )
        v6_ddl = v6_ddl.replace(",\n    apple_uuid          TEXT", "")
        v6_ddl = v6_ddl.replace(_MEDIA_LIBRARIES_V8 + _FILES_V8,
                                SCHEMA_V6_LOCATIONS + SCHEMA_V6_FILES)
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
            "INSERT INTO files (location_id, rel_path, photo_hash, size, "
            "mtime_ns, status, first_seen_at, last_indexed_at) "
            "VALUES (1, '2024/una.jpg', ?, 5, 1, 'present', ?, ?)",
            (HASH_A, NOW, NOW),
        )
        connection.execute(
            "INSERT INTO photo_tags (photo_hash, tag_id, source, status, "
            "created_at, updated_at) "
            "SELECT ?, id, 'manual', 'confirmed', ?, ? FROM tags "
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
        row = catalog._conn.execute(
            "SELECT media_library_id FROM files WHERE rel_path = '2024/una.jpg'"
        ).fetchone()
        assert row is not None and int(row["media_library_id"]) == 1
        fav = catalog._conn.execute(
            "SELECT pt.media_hash FROM media_tags pt "
            "JOIN tags t ON t.id = pt.tag_id WHERE t.kind = 'system'"
        ).fetchone()
        assert fav is not None and str(fav["media_hash"]) == HASH_A
        assert catalog._conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        catalog.close()


def test_future_version_is_rejected(tmp_path):
    """Un ``user_version`` más nuevo que el soportado no se abre."""
    path = tmp_path / "catalog.sqlite"
    libraries, files, assignments, _favorite = _v8_fixture()
    _build_v8_catalog(path, libraries, files, assignments=assignments)

    connection = sqlite3.connect(path)
    connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")
    connection.commit()
    connection.close()

    with pytest.raises(CatalogVersionError, match="más nuevo que el soportado"):
        Catalog.open(path)
