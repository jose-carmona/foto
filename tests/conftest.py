"""Utilidades compartidas por la suite del indexador."""

from __future__ import annotations

import ast
import logging
import sqlite3
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from foto.core.geocoding import Place, PlaceRecord, cell_for
from foto.core.hashing import hash_bytes
from foto.core.indexing import Indexer, IndexingOptions, IndexingSummary
from foto.core.metadata import ExtractionOutcome, PhotoMetadata
from foto.storage.catalog import Catalog
from foto.storage.config import (
    DEFAULT_MEDIA_LIBRARY_NAME,
    DEFAULT_MEDIA_LIBRARY_TIER,
    MediaLibrary,
)
from foto.storage.media_library import FOTO_DIR_NAME

_SLOW_NODEID = (
    "tests/test_media_library_terminology.py::"
    "test_retired_identifiers_are_absent_from_source_and_tests"
)
_QUARANTINE_PREFIX = "tests/test_ui_tags.py::"


def _imports_pyside6(path: Path) -> bool:
    """Detecta ``from PySide6 …`` en un módulo de tests leyendo su AST."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return False
    return any(
        isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module.startswith("PySide6")
        for node in ast.walk(tree)
    )


def pytest_collection_modifyitems(config, items: list[pytest.Item]) -> None:
    """Marca la UI por AST, el guardrail lento y la cuarentena por nodeid.

    Solo añade markers a los items ya recolectados: no edita ningún módulo de
    tests ni cambia el conjunto de tests seleccionados.
    """
    ui_by_path: dict[Path, bool] = {}
    for item in items:
        path = getattr(item, "path", None)
        if path is not None:
            if path not in ui_by_path:
                ui_by_path[path] = _imports_pyside6(path)
            if ui_by_path[path]:
                item.add_marker(pytest.mark.ui)
        if item.nodeid == _SLOW_NODEID:
            item.add_marker(pytest.mark.slow)
        if item.nodeid.startswith(_QUARANTINE_PREFIX):
            item.add_marker(pytest.mark.quarantine)


@pytest.fixture(autouse=True)
def _reset_logging():
    """Evita que un handler apunte a un stderr cerrado entre tests."""
    root = logging.getLogger()
    root.handlers.clear()
    yield
    root.handlers.clear()


@pytest.fixture(autouse=True)
def _disable_host_exiftool(monkeypatch):
    """Aísla la suite de un ``exiftool`` instalado en la máquina.

    Los tests que necesitan metadatos usan ``FakeExtractor``; los que prueban la
    CLI esperan el comportamiento sin extractor. Sin este parche, el resultado
    depende de lo que haya en el ``PATH`` del desarrollador.
    """
    monkeypatch.setattr("foto.storage.exiftool.shutil.which", lambda name: None)


def write_image(path: Path, data: bytes = b"foto-de-prueba") -> Path:
    """Crea un fichero pequeño con extensión de imagen."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


# Tipos de la fixture de Photos.sqlite (T3.1 del paso Apple, ADR 0009):
# ``FaceSpec`` es ``(persona_o_None, centro_x, centro_y, lado)``; persona
# ``None`` es una cara de persona sin nombre (se cuenta, no se importa).
FaceSpec = tuple[str | None, float, float, float]
AssetSpec = tuple[str, int, Sequence[FaceSpec]]


def write_photos_sqlite(
    path: Path,
    *,
    assets: Sequence[AssetSpec] = (),
    album: str | None = None,
) -> Path:
    """Crea una ``Photos.sqlite`` sintética con el subconjunto del ADR 0009.

    Solo las tablas y columnas que la fase ``apple-import`` consume
    (``ZASSET``, ``ZPERSON``, ``ZDETECTEDFACE``) más el resto del modelo
    que la fase debe demostrar que ignora (``ZADDITIONALASSETATTRIBUTES``
    con títulos y descripciones, ``ZGENERICALBUM`` con álbumes). Nada de
    datos personales: los nombres y UUIDs son de prueba.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    connection = sqlite3.connect(path)
    try:
        connection.executescript(
            """
            CREATE TABLE ZASSET (
                Z_PK INTEGER PRIMARY KEY AUTOINCREMENT,
                ZUUID TEXT,
                ZFAVORITE INTEGER,
                ZFILENAME TEXT,
                ZDIRECTORY TEXT,
                ZKIND INTEGER
            );
            CREATE TABLE ZPERSON (
                Z_PK INTEGER PRIMARY KEY AUTOINCREMENT,
                ZFULLNAME TEXT,
                ZFACECOUNT INTEGER
            );
            CREATE TABLE ZDETECTEDFACE (
                Z_PK INTEGER PRIMARY KEY AUTOINCREMENT,
                ZCENTERX REAL,
                ZCENTERY REAL,
                ZSIZE REAL,
                ZASSETFORFACE INTEGER,
                ZPERSONFORFACE INTEGER
            );
            CREATE TABLE ZADDITIONALASSETATTRIBUTES (
                Z_PK INTEGER PRIMARY KEY AUTOINCREMENT,
                ZASSET INTEGER,
                ZTITLE TEXT,
                ZACCESSIBILITYDESCRIPTION TEXT,
                ZORIGINALFILENAME TEXT
            );
            CREATE TABLE ZGENERICALBUM (
                Z_PK INTEGER PRIMARY KEY AUTOINCREMENT,
                ZTITLE TEXT
            );
            """
        )
        person_pks: dict[str, int] = {}
        for uuid, favorite, faces in assets:
            cursor = connection.execute(
                "INSERT INTO ZASSET (ZUUID, ZFAVORITE, ZFILENAME, ZDIRECTORY, "
                "ZKIND) VALUES (?, ?, ?, ?, 0)",
                (uuid, favorite, f"{uuid}.jpeg", uuid[0]),
            )
            asset_pk = cursor.lastrowid
            for person_name, center_x, center_y, size in faces:
                if person_name is not None and person_name not in person_pks:
                    person_cursor = connection.execute(
                        "INSERT INTO ZPERSON (ZFULLNAME, ZFACECOUNT) "
                        "VALUES (?, 1)",
                        (person_name,),
                    )
                    person_pks[person_name] = int(person_cursor.lastrowid)
                connection.execute(
                    "INSERT INTO ZDETECTEDFACE (ZCENTERX, ZCENTERY, ZSIZE, "
                    "ZASSETFORFACE, ZPERSONFORFACE) VALUES (?, ?, ?, ?, ?)",
                    (
                        center_x,
                        center_y,
                        size,
                        asset_pk,
                        person_pks.get(person_name) if person_name else None,
                    ),
                )
            connection.execute(
                "INSERT INTO ZADDITIONALASSETATTRIBUTES (ZASSET, ZTITLE, "
                "ZACCESSIBILITYDESCRIPTION, ZORIGINALFILENAME) "
                "VALUES (?, ?, ?, ?)",
                (asset_pk, f"Título de {uuid}", f"Descripción de {uuid}",
                 f"IMG_{uuid}.jpeg"),
            )
        if album is not None:
            connection.execute(
                "INSERT INTO ZGENERICALBUM (ZTITLE) VALUES (?)", (album,)
            )
        connection.commit()
    finally:
        connection.close()
    return path


def write_v1_config(path: Path, media_library: Path) -> Path:
    """Escribe un ``config.toml`` v1 que declara ``media_library`` como biblioteca.

    Con el ADR 0010 la biblioteca se declara solo en la configuración (sin
    ``--library`` ni ``FOTO_LIBRARY``): los tests de CLI usan este helper y
    pasan ``--config``.
    """
    path.write_text(
        f'version = 1\n\n[library]\npath = "{media_library.as_posix()}"\n',
        encoding="utf-8",
    )
    return path


def write_v2_config(path: Path, media_libraries: Sequence[tuple[str, Path, str]]) -> Path:
    """Escribe un ``config.toml`` v2 con ``[[library.locations]]``.

    Generador del formato antiguo (v2): solo para los tests que ejercitan
    la lectura heredada (ADR 0001).
    """
    lines = ["version = 2", ""]
    for name, target, tier in media_libraries:
        lines.extend(
            [
                "[[library.locations]]",
                f'name = "{name}"',
                f'path = "{target.as_posix()}"',
                f'tier = "{tier}"',
                "",
            ]
        )
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def write_v3_config(path: Path, entries: Sequence[tuple[str, Path, str]]) -> Path:
    """Escribe un ``config.toml`` v3 con ``[[media_library]]`` (ADR 0001)."""
    lines = ["version = 3", ""]
    for name, target, tier in entries:
        lines.extend(
            [
                "[[media_library]]",
                f'name = "{name}"',
                f'path = "{target.as_posix()}"',
                f'tier = "{tier}"',
                "",
            ]
        )
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def default_media_library(
    root: Path, *, name: str = DEFAULT_MEDIA_LIBRARY_NAME
) -> MediaLibrary:
    """La biblioteca ``default`` de una biblioteca de raíz única (v1)."""
    return MediaLibrary(name=name, path=root, tier=DEFAULT_MEDIA_LIBRARY_TIER)


class CountingHasher:
    """Hasher real que registra cada fichero leído."""

    def __init__(self) -> None:
        self.calls: list[Path] = []

    def hash_file(self, path: Path) -> str:
        self.calls.append(Path(path))
        return hash_bytes(Path(path).read_bytes())

    def reset(self) -> None:
        self.calls.clear()


class FakeExtractor:
    """Extractor determinista que registra los lotes recibidos."""

    def __init__(
        self,
        *,
        metadata: PhotoMetadata | None = None,
        errors: Mapping[Path, str] | None = None,
        results: Mapping[Path, ExtractionOutcome] | None = None,
    ) -> None:
        self.metadata = metadata or PhotoMetadata(
            file_type="JPEG",
            width=640,
            height=480,
            captured_at="2024-05-01T12:34:56+02:00",
            camera_make="Fabricante",
            camera_model="Modelo",
            lens_model="Objetivo",
            iso=200,
            f_number=2.8,
            exposure_time=0.004,
            focal_length=35.0,
            gps_latitude=40.4168,
            gps_longitude=-3.7038,
            orientation=1,
        )
        self.errors = dict(errors or {})
        self.results = dict(results or {})
        self.calls: list[list[Path]] = []

    def extract_batch(self, paths: Sequence[Path]) -> dict[Path, ExtractionOutcome]:
        batch = [Path(path) for path in paths]
        self.calls.append(batch)
        outcomes: dict[Path, ExtractionOutcome] = {}
        for path in batch:
            if path in self.results:
                outcomes[path] = self.results[path]
            elif path in self.errors:
                outcomes[path] = ExtractionOutcome(error=self.errors[path])
            else:
                outcomes[path] = ExtractionOutcome(metadata=self.metadata)
        return outcomes

    def reset(self) -> None:
        self.calls.clear()


class FakeGeocoder:
    """Geocodificador determinista inyectable, sin red.

    ``reverse`` registra cada celda pedida y responde con:

    - ``results``: ``Place`` o ``PlaceRecord`` explícito por clave de celda
      (tupla lat/lon ya redondeada); incluye ``Place()`` parcialmente vacío.
    - ``default_place``: ``Place`` para las celdas que no están en ``results``.
    - ``errors``: cola de excepciones que se lanzan en orden antes de
      responder; permite simular rechazos (``GeocodingRejectedError``) y
      respuestas no interpretables (``GeocodingResponseError``).

    Un ``Place`` se envuelve en un ``PlaceRecord`` sin detalle; para
    simular el detalle completo, pasa directamente un ``PlaceRecord``.
    """

    def __init__(
        self,
        *,
        default_place: Place | None = None,
        results: Mapping[tuple[float, float], Place | PlaceRecord] | None = None,
        errors: Sequence[Exception] | None = None,
    ) -> None:
        self.default_place = default_place or Place(
            country="España",
            country_code="ES",
            state="Comunidad de Madrid",
            city="Madrid",
        )
        self.results = dict(results or {})
        self.errors = list(errors or [])
        self.calls: list[tuple[float, float]] = []

    def reset(self) -> None:
        self.calls.clear()
        self.errors.clear()

    @staticmethod
    def _as_record(value: Place | PlaceRecord) -> PlaceRecord:
        if isinstance(value, PlaceRecord):
            return value
        return PlaceRecord(place=value)

    def reverse(self, latitude: float, longitude: float) -> PlaceRecord:
        latitude = round(latitude, 6)
        longitude = round(longitude, 6)
        if self.errors:
            raise self.errors.pop(0)
        self.calls.append((latitude, longitude))
        value = self.results.get((latitude, longitude))
        if value is None:
            cell = cell_for(latitude, longitude)
            value = self.results.get((cell.latitude, cell.longitude))
        if value is None:
            value = self.default_place
        return self._as_record(value)


def run_index(
    root: Path,
    *,
    options: IndexingOptions | None = None,
    hasher: CountingHasher | None = None,
    extractor: FakeExtractor | None = None,
    geocoder: FakeGeocoder | None = None,
    catalog: Catalog | None = None,
    media_library_name: str = DEFAULT_MEDIA_LIBRARY_NAME,
) -> IndexingSummary:
    """Ejecuta el indexador sobre una biblioteca temporal de raíz única.

    La raíz se declara como una única biblioteca ``default`` (v1, ADR 0010);
    la sincronización config ↔ catálogo corre dentro de ``Indexer.run``.
    """
    metadata_dir = root / FOTO_DIR_NAME
    metadata_dir.mkdir(parents=True, exist_ok=True)
    declared = (default_media_library(root, name=media_library_name),)
    own_catalog = catalog is None
    active_catalog = catalog or Catalog.open(
        metadata_dir / "catalog.sqlite", declared_media_libraries=declared
    )
    try:
        return Indexer(
            active_catalog,
            declared,
            options=options or IndexingOptions(),
            hasher=hasher,
            extractor=extractor,
            geocoder=geocoder,
        ).run()
    finally:
        if own_catalog:
            active_catalog.close()


def read_media_libraries(root: Path) -> dict[str, dict[str, object]]:
    """Lee las apariciones de fichero del catálogo para las aserciones."""
    catalog = Catalog.open(root / ".foto" / "catalog.sqlite")
    try:
        rows = catalog._conn.execute(
            "SELECT media_library_id, rel_path, media_hash, status, missing_since, "
            "size, mtime_ns FROM files ORDER BY rel_path"
        ).fetchall()
        return {str(row["rel_path"]): dict(row) for row in rows}
    finally:
        catalog.close()


def read_named_media_libraries(root: Path) -> dict[str, dict[str, object]]:
    """Lee las bibliotecas con nombre del catálogo para las aserciones."""
    catalog = Catalog.open(root / ".foto" / "catalog.sqlite")
    try:
        rows = catalog._conn.execute(
            "SELECT * FROM media_libraries ORDER BY name"
        ).fetchall()
        return {str(row["name"]): dict(row) for row in rows}
    finally:
        catalog.close()


def read_photos(root: Path) -> dict[str, dict[str, object]]:
    """Lee las fotos del catálogo para las aserciones."""
    catalog = Catalog.open(root / ".foto" / "catalog.sqlite")
    try:
        rows = catalog._conn.execute("SELECT * FROM media ORDER BY hash").fetchall()
        return {str(row["hash"]): dict(row) for row in rows}
    finally:
        catalog.close()
