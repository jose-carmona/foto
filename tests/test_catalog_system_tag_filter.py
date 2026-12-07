"""Filtro por etiqueta de sistema en SQL y antes de materializar (A.1 y A.2).

Paridad entre ``list_present_files(system_tag=...)`` y filtrar en Python por
``.favorite`` la carga completa (ADR 0006, Decisiones 4 y 6): ``fav`` se
resuelve por ``kind='system'``, cuentan ``confirmed`` y ``suggested``, nunca
``rejected``, y una etiqueta libre con otro nombre no entra. Sin Qt.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from foto.core.errors import TagError
from foto.core.filter_query import parse_filter
from foto.core.indexing import Indexer, IndexingOptions
from foto.core.media_library import MediaLibraryLoadCancelled, load_from_catalog
from foto.storage.catalog import Catalog
from foto.storage.config import MediaLibrary
from foto.storage.tags import FAVORITE_TAG, favorite_tag, normalize_tag_name, toggle_favorite
from foto.ui.models import MediaItem
from tests.conftest import write_image

NOW = "2026-11-26T12:00:00+00:00"


def _index(root: Path, catalog: Catalog, declared: tuple[MediaLibrary, ...]) -> None:
    """Indexa la raíz en el catálogo dado, sin geocodificación."""
    Indexer(
        catalog,
        declared,
        options=IndexingOptions(skip=frozenset({"geocode"})),
    ).run()


@pytest.fixture()
def three_photos(tmp_path):
    """Tres fotos indexadas en memoria, con sus hashes por contenido."""
    root = tmp_path / "fotos"
    for index in range(1, 4):
        write_image(root / f"foto{index}.jpg", f"contenido-{index}".encode())
    catalog = Catalog.open_in_memory()
    try:
        _index(root, catalog, (MediaLibrary("default", root, "fast"),))
        hashes = [
            str(row["hash"])
            for row in catalog._conn.execute("SELECT hash FROM media ORDER BY hash")
        ]
        assert len(hashes) == 3
        yield catalog, hashes
    finally:
        catalog.close()


def _set_status(catalog: Catalog, media_hash: str, status: str) -> None:
    """Cambia el estado de la asignación de ``fav`` de una foto con SQL."""
    fav = favorite_tag(catalog._conn)
    catalog._conn.execute(
        "UPDATE media_tags SET status = ?, updated_at = ? "
        "WHERE media_hash = ? AND tag_id = ?",
        (status, NOW, media_hash, fav.id),
    )
    catalog.commit()


def _add_suggested(catalog: Catalog, media_hash: str) -> None:
    """Añade una asignación ``suggested`` de ``fav`` (como haría el ML)."""
    fav = favorite_tag(catalog._conn)
    catalog._conn.execute(
        "INSERT INTO media_tags "
        "(media_hash, tag_id, source, status, created_at, updated_at) "
        "VALUES (?, ?, 'ml', 'suggested', ?, ?)",
        (media_hash, fav.id, NOW, NOW),
    )
    catalog.commit()


def test_list_present_files_filters_by_system_tag(three_photos):
    """Sin filtro devuelve tres filas; con ``fav`` solo la foto marcada."""
    catalog, hashes = three_photos
    all_rows = catalog.list_present_files()
    assert len(all_rows) == 3

    toggle_favorite(catalog._conn, hashes[0], now=NOW)
    filtered = catalog.list_present_files(system_tag=FAVORITE_TAG)
    assert [str(row["media_hash"]) for row in filtered] == [hashes[0]]

    unfiltered = next(row for row in all_rows if row["media_hash"] == hashes[0])
    assert filtered[0].keys() == unfiltered.keys()
    assert dict(filtered[0]) == dict(unfiltered)


def test_load_from_catalog_filters_before_materialization(three_photos):
    """La carga filtrada coincide con filtrar por ``.favorite`` la completa."""
    catalog, hashes = three_photos
    toggle_favorite(catalog._conn, hashes[0], now=NOW)

    filtered = load_from_catalog(catalog, system_tag=FAVORITE_TAG)
    expected = [photo for photo in load_from_catalog(catalog) if photo.favorite]
    assert [photo.media_hash for photo in filtered] == [hashes[0]]
    assert [photo.media_hash for photo in expected] == [hashes[0]]
    assert filtered[0] == expected[0]

    # ``models.py`` no importa Qt: la fábrica real de la UI también se respeta.
    ui_photos = load_from_catalog(
        catalog, factory=MediaItem.from_catalog, system_tag=FAVORITE_TAG
    )
    assert len(ui_photos) == 1
    assert ui_photos[0].favorite is True
    assert ui_photos[0].media_hash == hashes[0]


def test_rejected_system_tag_does_not_count(three_photos):
    """``rejected`` excluye la foto; ``suggested`` la incluye."""
    catalog, hashes = three_photos
    toggle_favorite(catalog._conn, hashes[0], now=NOW)
    _set_status(catalog, hashes[0], "rejected")

    assert catalog.list_present_files(system_tag=FAVORITE_TAG) == []
    assert load_from_catalog(catalog, system_tag=FAVORITE_TAG) == []
    assert catalog.has_system_tag(FAVORITE_TAG) is False

    _add_suggested(catalog, hashes[1])
    filtered = catalog.list_present_files(system_tag=FAVORITE_TAG)
    assert [str(row["media_hash"]) for row in filtered] == [hashes[1]]
    loaded = load_from_catalog(catalog, system_tag=FAVORITE_TAG)
    assert [photo.media_hash for photo in loaded] == [hashes[1]]
    assert catalog.has_system_tag(FAVORITE_TAG) is True


def test_free_tag_with_same_name_does_not_count(three_photos):
    """Una etiqueta libre no activa el filtro de sistema, aunque esté asignada."""
    catalog, hashes = three_photos
    catalog._conn.execute(
        "INSERT INTO tags (name, name_normalized, kind, created_at, updated_at) "
        "VALUES (?, ?, 'free', ?, ?)",
        ("favorito", "favorito", NOW, NOW),
    )
    free_id = int(catalog._conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    catalog._conn.execute(
        "INSERT INTO media_tags "
        "(media_hash, tag_id, source, status, created_at, updated_at) "
        "VALUES (?, ?, 'manual', 'confirmed', ?, ?)",
        (hashes[0], free_id, NOW, NOW),
    )
    catalog.commit()

    assert catalog.list_present_files(system_tag="favorito") == []
    assert load_from_catalog(catalog, system_tag="favorito") == []
    assert catalog.has_system_tag("favorito") is False


def test_no_assignments_returns_empty_and_has_system_tag_is_false(three_photos):
    """Sin favoritas: lista y carga vacías, sin excepción y ``has`` a ``False``."""
    catalog, _hashes = three_photos
    assert catalog.list_present_files(system_tag=FAVORITE_TAG) == []
    assert load_from_catalog(catalog, system_tag=FAVORITE_TAG) == []
    assert catalog.has_system_tag(FAVORITE_TAG) is False


def test_filter_keeps_canonical_choice_and_other_libraries(tmp_path):
    """Filtrar no altera la ruta canónica ni ``other_libraries`` (ADR 0010)."""
    ssd = tmp_path / "ssd"
    usb = tmp_path / "usb"
    write_image(ssd / "z" / "original.jpg", b"mismos-bytes")
    write_image(usb / "a" / "original.jpg", b"mismos-bytes")
    declared = (MediaLibrary("ssd", ssd, "fast"), MediaLibrary("usb", usb, "archive"))
    catalog = Catalog.open_in_memory()
    try:
        _index(ssd.parent, catalog, declared)
        media_hash = str(catalog._conn.execute("SELECT hash FROM media").fetchone()[0])
        toggle_favorite(catalog._conn, media_hash, now=NOW)

        complete = [
            photo for photo in load_from_catalog(catalog) if photo.media_hash == media_hash
        ]
        filtered = load_from_catalog(catalog, system_tag=FAVORITE_TAG)

        assert len(complete) == len(filtered) == 1
        assert filtered[0].path == complete[0].path == (ssd / "z" / "original.jpg").resolve()
        assert filtered[0].canonical_rel_path == complete[0].canonical_rel_path
        assert filtered[0].other_libraries == complete[0].other_libraries == (
            "usb:a/original.jpg",
        )
    finally:
        catalog.close()


def test_cancellation_still_checks_every_emitted_photo(three_photos):
    """La guardia se consulta una vez por foto emitida (solo las favoritas)."""
    catalog, hashes = three_photos
    toggle_favorite(catalog._conn, hashes[0], now=NOW)
    toggle_favorite(catalog._conn, hashes[2], now=NOW)

    with pytest.raises(MediaLibraryLoadCancelled):
        load_from_catalog(
            catalog,
            system_tag=FAVORITE_TAG,
            should_continue=lambda: False,
        )

    calls: list[bool] = []

    def cont() -> bool:
        calls.append(True)
        return True

    load_from_catalog(catalog, system_tag=FAVORITE_TAG, should_continue=cont)
    assert len(calls) == 2


def test_normalization_and_invalid_name(three_photos):
    """``FAV`` normaliza a ``fav``; un nombre vacío lanza ``TagError``."""
    catalog, hashes = three_photos
    toggle_favorite(catalog._conn, hashes[0], now=NOW)

    assert [str(row["media_hash"]) for row in catalog.list_present_files("FAV")] == [
        hashes[0]
    ]
    assert [photo.media_hash for photo in load_from_catalog(catalog, system_tag="FAV")] == [
        hashes[0]
    ]
    assert catalog.has_system_tag("FAV") is True

    with pytest.raises(TagError):
        catalog.list_present_files("   ")
    with pytest.raises(TagError):
        load_from_catalog(catalog, system_tag="   ")
    with pytest.raises(TagError):
        catalog.has_system_tag("   ")


def test_factory_is_respected_with_filter(three_photos):
    """El ``factory`` inyectado recibe los mismos kwargs que sin filtrar."""
    catalog, hashes = three_photos
    toggle_favorite(catalog._conn, hashes[0], now=NOW)

    def factory(**kwargs):
        return SimpleNamespace(**kwargs)

    filtered = load_from_catalog(
        catalog, factory=factory, system_tag=FAVORITE_TAG
    )
    complete = load_from_catalog(catalog, factory=factory)
    expected = next(
        vars(photo) for photo in complete if photo.media_hash == hashes[0]
    )

    assert len(filtered) == 1
    assert vars(filtered[0]) == expected
    assert vars(filtered[0])["tags"] == expected["tags"]


# ---------------------------------------------------------------------------
# Fase B: `filter_expr` en el catálogo (B.2, B.4 y B.5)
# ---------------------------------------------------------------------------
def _ensure_tag(catalog: Catalog, name: str, kind: str = "free") -> int:
    """Crea una etiqueta si no existe y devuelve su ``id`` (la UI no está aquí)."""
    normalized = normalize_tag_name(name)
    row = catalog._conn.execute(
        "SELECT id FROM tags WHERE name_normalized = ?", (normalized,)
    ).fetchone()
    if row is not None:
        return int(row["id"])
    catalog._conn.execute(
        "INSERT INTO tags (name, name_normalized, kind, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (name, normalized, kind, NOW, NOW),
    )
    return int(catalog._conn.execute("SELECT last_insert_rowid()").fetchone()[0])


def _assign(catalog: Catalog, media_hash: str, tag_id: int, status: str = "confirmed") -> None:
    """Asigna una etiqueta a una foto con el estado dado."""
    catalog._conn.execute(
        "INSERT OR IGNORE INTO media_tags "
        "(media_hash, tag_id, source, status, created_at, updated_at) "
        "VALUES (?, ?, 'manual', ?, ?, ?)",
        (media_hash, tag_id, status, NOW, NOW),
    )
    catalog.commit()


def _hashes_for(catalog: Catalog, expr) -> set[str]:
    """Hashes que devuelve la consulta filtrada (una foto puede tener 2 filas)."""
    return {str(row["media_hash"]) for row in catalog.list_present_files(filter_expr=expr)}


def test_filter_expr_with_free_tag_keeps_system_tag_semantics(three_photos):
    """`#favorito` filtra por etiqueta libre sin activar el filtro de sistema."""
    catalog, hashes = three_photos
    tag_id = _ensure_tag(catalog, "favorito")
    _assign(catalog, hashes[0], tag_id)

    expr = parse_filter("#favorito")
    assert _hashes_for(catalog, expr) == {hashes[0]}
    assert [photo.media_hash for photo in load_from_catalog(catalog, filter_expr=expr)] == [
        hashes[0]
    ]
    # La API antigua sigue resolviendo solo `kind='system'`.
    assert catalog.list_present_files(system_tag="favorito") == []


def test_filter_expr_and_or_over_tags(three_photos):
    """AND/OR del parser se respetan en SQL y `fav` compite con etiquetas libres."""
    catalog, hashes = three_photos
    david = _ensure_tag(catalog, "david")
    eva = _ensure_tag(catalog, "eva")
    _assign(catalog, hashes[0], david)
    _assign(catalog, hashes[1], eva)
    toggle_favorite(catalog._conn, hashes[1], now=NOW)

    assert _hashes_for(catalog, parse_filter("#david, #eva")) == {hashes[0], hashes[1]}
    assert _hashes_for(catalog, parse_filter("#david #eva")) == set()
    assert _hashes_for(catalog, parse_filter("#eva #fav")) == {hashes[1]}
    assert _hashes_for(catalog, parse_filter("#david, #eva #fav")) == {
        hashes[0],
        hashes[1],
    }


def test_filter_expr_location_with_accent_in_database(three_photos):
    """`%malaga` encuentra `Málaga` en `place_city` con cualquiera de las tres formas."""
    catalog, hashes = three_photos
    catalog._conn.execute(
        "UPDATE media SET place_city = ? WHERE hash = ?", ("Málaga", hashes[0])
    )
    catalog.commit()
    for query in ("%malaga", "%Málaga", "%MALAGA"):
        assert _hashes_for(catalog, parse_filter(query)) == {hashes[0]}
    assert catalog.count_present_photos(filter_expr=parse_filter("%malaga")) == 1


def test_filter_expr_text_searches_name_path_metadata_and_tag(three_photos):
    """/texto/ cubre ruta, metadatos y nombre de etiqueta visible."""
    catalog, hashes = three_photos
    rows = catalog.list_present_files()
    rel_by_hash = {str(row["media_hash"]): str(row["rel_path"]) for row in rows}
    target = next(media_hash for media_hash, rel in rel_by_hash.items() if "foto1" in rel)
    assert _hashes_for(catalog, parse_filter("/foto1/")) == {target}

    catalog._conn.execute(
        "UPDATE media SET camera_model = ? WHERE hash = ?", ("Memphis", hashes[1])
    )
    catalog.commit()
    assert _hashes_for(catalog, parse_filter("/memphis/")) == {hashes[1]}

    tag_id = _ensure_tag(catalog, "singular")
    _assign(catalog, hashes[2], tag_id)
    assert _hashes_for(catalog, parse_filter("/singular/")) == {hashes[2]}


def test_filter_expr_counts_one_photo_per_hash_and_keeps_replicas(tmp_path):
    """Dos apariciones de una foto siguen siendo una foto y una ruta canónica."""
    ssd = tmp_path / "ssd"
    usb = tmp_path / "usb"
    write_image(ssd / "z" / "original.jpg", b"mismos-bytes-filter")
    write_image(usb / "a" / "original.jpg", b"mismos-bytes-filter")
    declared = (MediaLibrary("ssd", ssd, "fast"), MediaLibrary("usb", usb, "archive"))
    catalog = Catalog.open_in_memory()
    try:
        _index(ssd.parent, catalog, declared)
        media_hash = str(catalog._conn.execute("SELECT hash FROM media").fetchone()[0])
        toggle_favorite(catalog._conn, media_hash, now=NOW)

        expr = parse_filter("#fav")
        rows = catalog.list_present_files(filter_expr=expr)
        assert len(rows) == 2
        assert {str(row["media_hash"]) for row in rows} == {media_hash}
        loaded = load_from_catalog(catalog, factory=MediaItem.from_catalog, filter_expr=expr)
        assert len(loaded) == 1
        assert loaded[0].path == (ssd / "z" / "original.jpg").resolve()
        assert loaded[0].other_libraries == ("usb:a/original.jpg",)
        assert catalog.count_present_photos(filter_expr=expr) == 1
    finally:
        catalog.close()


def test_filter_expr_excludes_rejected_and_creates_nothing(three_photos):
    """`rejected` no cuenta y un término desconocido no crea etiquetas (D3/D4)."""
    catalog, hashes = three_photos
    rejected = _ensure_tag(catalog, "rechazada")
    _assign(catalog, hashes[0], rejected, status="rejected")
    assert _hashes_for(catalog, parse_filter("#rechazada")) == set()

    before = len(catalog.tag_list())
    unknown = parse_filter("#inexistente")
    assert catalog.list_present_files(filter_expr=unknown) == []
    assert load_from_catalog(catalog, filter_expr=unknown) == []
    assert len(catalog.tag_list()) == before


def test_count_present_photos_with_filter_differs_from_total(three_photos):
    """Sin filtro cuenta M; con `#fav` cuenta N sobre el mismo conjunto (D8)."""
    catalog, hashes = three_photos
    toggle_favorite(catalog._conn, hashes[0], now=NOW)
    assert catalog.count_present_photos() == 3
    assert catalog.count_present_photos(filter_expr=parse_filter("#fav")) == 1


def test_load_from_catalog_with_filter_matches_list_present_files(three_photos):
    """La fábrica real de la UI produce exactamente los hashes de la consulta."""
    catalog, hashes = three_photos
    toggle_favorite(catalog._conn, hashes[0], now=NOW)
    expr = parse_filter("#fav")
    rows = catalog.list_present_files(filter_expr=expr)
    loaded = load_from_catalog(catalog, factory=MediaItem.from_catalog, filter_expr=expr)
    assert [photo.media_hash for photo in loaded] == [
        str(row["media_hash"]) for row in rows
    ] == [hashes[0]]


def test_system_tag_and_filter_expr_are_mutually_exclusive(three_photos):
    """Las dos APIs no se combinan: se rechaza con `ValueError` en español."""
    catalog, _hashes = three_photos
    with pytest.raises(ValueError, match="mutuamente excluyentes"):
        catalog.list_present_files(
            system_tag=FAVORITE_TAG, filter_expr=parse_filter("#fav")
        )
    with pytest.raises(ValueError, match="mutuamente excluyentes"):
        load_from_catalog(
            catalog, system_tag=FAVORITE_TAG, filter_expr=parse_filter("#fav")
        )

