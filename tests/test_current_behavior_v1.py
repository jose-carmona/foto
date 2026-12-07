"""Caracterización del estado actual: la cadena v1 de raíz única.

Antes de la biblioteca distribuida (ADR 0010), fija el comportamiento
observable de la cadena v1 —resolución, bootstrap, escaneo incremental,
prune y carga en la UI—. La resolución se actualizó en el paso 2 (T2.2: la
config es la única fuente y ``FOTO_LIBRARY`` es error) y el bootstrap pasó
al catálogo en el paso 3 (T3.7: ``library.toml`` desaparece); el resto
queda como caracterización: si alguno de estos tests falla al implementar
el paso 4, hay una rotura no prevista.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from foto.core.indexing import Indexer, IndexingOptions
from foto.storage.catalog import Catalog
from foto.storage.config import (
    DEFAULT_MEDIA_LIBRARY_NAME,
    DEFAULT_MEDIA_LIBRARY_TIER,
    MediaLibrary,
)
from foto.storage.resolver import resolve_media_libraries
from foto.ui.app import load_photos

from .conftest import default_media_library, write_image

# ----------------------------------------------------------------------
# Resolución v1: la config es la única fuente (ADR 0010, T2.2)
# ----------------------------------------------------------------------


def test_v1_config_declares_the_default_location(tmp_path, monkeypatch):
    """``[library].path`` equivale a una única ubicación ``default`` fast."""
    from_config = tmp_path / "cfg"
    config = tmp_path / "config.toml"
    config.write_text(f'version = 1\n[library]\npath = "{from_config}"\n')
    monkeypatch.delenv("FOTO_MEDIA_LIBRARY", raising=False)
    monkeypatch.delenv("FOTO_LIBRARY", raising=False)

    resolution = resolve_media_libraries(config_path=config)

    assert resolution.media_libraries == (
        MediaLibrary(
            name=DEFAULT_MEDIA_LIBRARY_NAME,
            path=from_config.resolve(),
            tier=DEFAULT_MEDIA_LIBRARY_TIER,
        ),
    )
    # Aviso único de formato antiguo (ADR 0001): el lector lo rellena al
    # convertir la declaración heredada.
    from foto.storage.config import load_config

    loaded = load_config(config)
    assert loaded.legacy_warning == (
        "La configuración usa el formato antiguo (version = 1). Se ha leído "
        "y se reescribirá a 'version = 3' ('[[media_library]]') en el "
        "próximo guardado."
    )


def test_resolution_without_declaration_returns_empty(tmp_path, monkeypatch):
    """Sin ninguna fuente, el resolvedor no declara bibliotecas (diálogo aparte)."""
    monkeypatch.delenv("FOTO_MEDIA_LIBRARY", raising=False)
    monkeypatch.delenv("FOTO_LIBRARY", raising=False)
    resolution = resolve_media_libraries(config_path=tmp_path / "ausente.toml")
    assert resolution.media_libraries == ()


def test_foto_library_environment_is_read_with_a_warning(tmp_path, monkeypatch):
    """``FOTO_LIBRARY`` se lee con aviso y la biblioteca se añade (ADR 0008)."""
    env_root = tmp_path / "env"
    env_root.mkdir()
    config = tmp_path / "config.toml"
    config.write_text(f'version = 1\n[library]\npath = "{tmp_path / "cfg"}"\n')

    resolution = resolve_media_libraries(config_path=config, environment={
        "FOTO_LIBRARY": str(env_root)
    })

    assert resolution.warning is not None
    assert "FOTO_LIBRARY" in resolution.warning
    assert [media_library.name for media_library in resolution.media_libraries] == ["default", "env"]


# ----------------------------------------------------------------------
# Bootstrap v1: catálogo directo en la metainformación (T3.7, Decisión C)
# ----------------------------------------------------------------------


def test_indexer_creates_the_catalog_directly(tmp_path):
    """Con el descriptor retirado, el catálogo se crea y abre directamente."""
    root = tmp_path / "biblioteca"
    root.mkdir()
    write_image(root / "una.jpg", b"bootstrap")
    (root / ".foto").mkdir()

    catalog = Catalog.open(
        root / ".foto" / "catalog.sqlite",
        declared_media_libraries=(default_media_library(root),),
    )
    try:
        summary = Indexer(
            catalog,
            (default_media_library(root),),
            options=IndexingOptions(skip=frozenset({"geocode"})),
        ).run()
        assert summary.status == "ok"
        assert (root / ".foto" / "catalog.sqlite").is_file()
        # El descriptor ya no existe; si hubiera uno huérfano, se ignora.
        assert not (root / ".foto" / "library.toml").exists()
        named = catalog.list_named_media_libraries()
        assert [row.name for row in named] == [DEFAULT_MEDIA_LIBRARY_NAME]
    finally:
        catalog.close()


def test_second_run_is_idempotent_for_the_declaration(tmp_path):
    """Dos pasadas seguidas con la misma config no cambian la declaración."""
    root = tmp_path / "biblioteca"
    root.mkdir()
    write_image(root / "una.jpg", b"bootstrap")
    (root / ".foto").mkdir()
    declared = (default_media_library(root),)

    catalog = Catalog.open(
        root / ".foto" / "catalog.sqlite", declared_media_libraries=declared
    )
    try:
        Indexer(catalog, declared, options=IndexingOptions(
            skip=frozenset({"geocode"})
        )).run()
        before = [
            (row.name, row.path, row.tier, row.state)
            for row in catalog.list_named_media_libraries()
        ]
        summary = Indexer(
            catalog, declared, options=IndexingOptions(skip=frozenset({"geocode"}))
        ).run()
        after = [
            (row.name, row.path, row.tier, row.state)
            for row in catalog.list_named_media_libraries()
        ]
        assert before == after
        assert summary.media_libraries_sync.changed is False
    finally:
        catalog.close()


# ----------------------------------------------------------------------
# Escaneo y prune v1: una raíz, filas rel_path + reconciliación
# ----------------------------------------------------------------------


@pytest.fixture()
def indexed_media_library(tmp_path):
    """Biblioteca v1 con dos imágenes indexadas y su catálogo abierto."""
    root = tmp_path / "biblioteca"
    root.mkdir()
    write_image(root / "2024" / "una.jpg", b"contenido-uno")
    write_image(root / "2025" / "dos.jpg", b"contenido-dos")
    (root / ".foto").mkdir()

    catalog = Catalog.open(
        root / ".foto" / "catalog.sqlite",
        declared_media_libraries=(default_media_library(root),),
    )
    indexer = Indexer(
        catalog,
        (default_media_library(root),),
        options=IndexingOptions(skip=frozenset({"geocode"})),
    )
    summary = indexer.run()
    return root, catalog, summary


def test_single_root_scan_records_relative_paths(indexed_media_library):
    """La primera pasada da de alta una fila por fichero con ``rel_path``."""
    _root, catalog, summary = indexed_media_library
    try:
        assert summary.status == "ok"
        assert summary.added == 2
        counts = catalog.counts()
        assert counts.media == 2
        assert counts.media_libraries_total == 2

        present = catalog.list_present_files()
        rel_paths = sorted(row["rel_path"] for row in present)
        assert rel_paths == ["2024/una.jpg", "2025/dos.jpg"]
        # Las rutas en el catálogo son relativas POSIX a la única raíz.
        for row in present:
            assert not Path(row["rel_path"]).is_absolute()
    finally:
        catalog.close()


def test_single_root_rescan_marks_missing_without_touching_others(
    indexed_media_library,
):
    """Quitar un fichero marca su fila ``missing``; la otra queda intacta."""
    root, catalog, _ = indexed_media_library
    (root / "2024" / "una.jpg").unlink()

    indexer = Indexer(
        catalog,
        (default_media_library(root),),
        options=IndexingOptions(skip=frozenset({"geocode"})),
    )
    summary = indexer.run()
    try:
        assert summary.missing == 1
        assert summary.added == 0
        counts = catalog.counts()
        assert counts.media == 2  # la foto no se borra: queda sin ubicación
        assert counts.media_libraries_total == 2
    finally:
        catalog.close()


def test_single_root_prune_removes_old_missing_rows_and_orphans(
    indexed_media_library,
):
    """``--prune-after 0`` limpia filas ausentes y la foto huérfana."""
    root, catalog, _ = indexed_media_library
    (root / "2024" / "una.jpg").unlink()

    indexer = Indexer(
        catalog,
        (default_media_library(root),),
        options=IndexingOptions(
            skip=frozenset({"geocode"}), prune=True, prune_after_days=0
        ),
    )
    indexer.run()
    try:
        counts = catalog.counts()
        assert counts.media_libraries_total == 1
        assert counts.media == 1
    finally:
        catalog.close()


def test_prune_never_touches_present_rows(indexed_media_library):
    """``--prune`` no borra filas ni fotos con ubicaciones presentes."""
    root, catalog, _ = indexed_media_library

    indexer = Indexer(
        catalog,
        (default_media_library(root),),
        options=IndexingOptions(
            skip=frozenset({"geocode"}), prune=True, prune_after_days=0
        ),
    )
    indexer.run()
    try:
        counts = catalog.counts()
        assert counts.media_libraries_total == 2
        assert counts.media == 2
    finally:
        catalog.close()


# ----------------------------------------------------------------------
# UI v1: rutas absolutas desde la BD (T3.6)
# ----------------------------------------------------------------------


def test_ui_loads_from_catalog_with_absolute_paths_from_single_root(
    indexed_media_library,
):
    """``load_photos`` deriva las rutas absolutas del catálogo (join media_libraries)."""
    root, catalog, _ = indexed_media_library
    catalog.close()

    photos = load_photos(root)

    assert len(photos) == 2
    by_rel = {photo.canonical_rel_path: photo for photo in photos}
    assert by_rel["2024/una.jpg"].path == root / "2024" / "una.jpg"
    assert by_rel["2025/dos.jpg"].path == root / "2025" / "dos.jpg"
    # La foto sin metadatos (sin exiftool) queda pendiente, no ausente.
    assert all(photo.media_hash.startswith("sha256:") for photo in photos)


def test_ui_requires_the_catalog(tmp_path):
    """Sin catálogo, la UI falla con mensaje claro (guard del catálogo, T3.7)."""
    root = tmp_path / "vacia"
    root.mkdir()

    with pytest.raises(FileNotFoundError, match="foto-index"):
        load_photos(root)


def test_run_summary_counts_survive_json_round_trip(indexed_media_library):
    """El resumen de la pasada v1 es serializable (``--json``)."""
    _, _, summary = indexed_media_library
    payload = summary.to_dict()
    assert payload["totals"]["media"] == 2
    assert payload["totals"]["media_libraries"] == 2
    assert payload["phases"]["scan"]["added"] == 2
    assert payload["phases"]["scan"]["status"] == "ok"
    assert payload["media_libraries"]["scanned"] == [DEFAULT_MEDIA_LIBRARY_NAME]
    now = datetime.now(UTC).isoformat()
    assert summary.mode == "incremental" and now  # modo por defecto intacto
