"""Etiquetas y favoritos en el visor (ADR 0006, paso 2).

Cubre el lado UI del ADR: ``f`` escribe en el catálogo (y revierte si la
escritura falla), ``:filter`` filtra en SQL y compone con la búsqueda ``/``,
el panel muestra la sección «Etiquetas» y las reglas puras
de ``ui/presentation.py`` cuentan ``confirmed`` + ``suggested`` —jamás
``rejected``— con taxonomía plana.
"""

from __future__ import annotations

import os
import sqlite3
import threading
import time
from dataclasses import replace

import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent, QPixmap
from PySide6.QtWidgets import QApplication

from foto.core.filter_query import And, FilterSyntaxError, Or, parse_filter
from foto.storage.catalog import Catalog
from foto.storage.config import AppConfig, MediaLibrary
from foto.storage.tags import (
    assign_tag,
    connect_read_write,
    find_tag_by_name,
    normalize_tag_name,
    toggle_favorite,
)
from foto.ui import app as app_module
from foto.ui.app import MainWindow, load_tags
from foto.ui.canvas import MediaCanvas
from foto.ui.chips import PANEL_CHIP_H, TagChipFlow
from foto.ui.grid import FAVORITE_ROLE
from foto.ui.models import MediaItem, MediaTag
from foto.ui.presentation import (
    find_tag_in_catalog,
    photo_matches_tag_name,
    photo_search_text,
    sorted_photos,
    tag_chips,
    with_favorite_tag,
)
from foto.ui.prototype import make_media_items
from foto.ui.theme import CHIP_FAVORITE_COLOR
from foto.ui.window import MediaWindow
from tests.conftest import write_image
from tests.test_ui_load_photos import load_photos

NOW = "2026-11-11T10:00:00+00:00"
HASH_A = "sha256:" + "a" * 64
HASH_B = "sha256:" + "b" * 64


# ----------------------------------------------------------------------
# Utilidades
# ----------------------------------------------------------------------
def _pure_photo(tags: tuple[MediaTag, ...]) -> MediaItem:
    """MediaItem mínima para las reglas puras, sin catálogo ni ficheros."""
    return MediaItem(
        name="a.jpg",
        taken="2024-05-01 12:34",
        camera="Nikon Z 6",
        lens="Nikkor 35mm",
        focal="35 mm",
        aperture="f/1,8",
        shutter="1/250 s",
        iso="200",
        folder="2024",
        fmt="JPEG",
        dimensions="6000 × 4000",
        size="2 MB",
        location="",
        media_hash=HASH_A,
        tags=tags,
    )


def _fav(status: str = "confirmed") -> MediaTag:
    return MediaTag(name="fav", kind="system", status=status, source="manual")


@pytest.fixture()
def media_library(tmp_path):
    """Biblioteca con dos fotos; a.jpg lleva fav, playa, montaña y ciudad."""
    root = tmp_path / "biblioteca"
    write_image(root / "2024" / "a.jpg", b"one")
    write_image(root / "2024" / "b.jpg", b"two")
    (root / ".foto").mkdir()

    declared = (MediaLibrary("default", root, "fast"),)
    catalog = Catalog.open(
        root / ".foto" / "catalog.sqlite", declared_media_libraries=declared
    )
    try:
        media_library_id = catalog.insert_named_media_library(
            name="default", path=root, tier="fast", now=NOW
        )
        for media_hash, rel_path in ((HASH_A, "2024/a.jpg"), (HASH_B, "2024/b.jpg")):
            catalog.insert_photo(media_hash, ".jpg", "JPEG", NOW)
            catalog.insert_file(
                media_library_id=media_library_id,
                rel_path=rel_path,
                media_hash=media_hash,
                size=4,
                mtime_ns=1,
                inode=1,
                device=1,
                now=NOW,
            )
        catalog.commit()
    finally:
        catalog.close()

    connection = connect_read_write(root / ".foto" / "catalog.sqlite")
    try:
        # Vocabulario libre (el visor no crea etiquetas; los tests sí).
        connection.executemany(
            "INSERT INTO tags (name, name_normalized, kind, created_at, "
            "updated_at) VALUES (?, ?, 'free', ?, ?)",
            [
                (name, normalize_tag_name(name), NOW, NOW)
                for name in ("Playa", "Montaña", "Ciudad")
            ],
        )
        connection.commit()
        # fav sembrado por la migración v4: el conmutado crea la asignación.
        toggle_favorite(connection, HASH_A, now=NOW)
        for name in ("Playa", "Montaña", "Ciudad"):
            assign_tag(
                connection, HASH_A, find_tag_by_name(connection, name), now=NOW
            )
        montana = find_tag_by_name(connection, "montaña")
        ciudad = find_tag_by_name(connection, "ciudad")
        connection.execute(
            "UPDATE media_tags SET status = 'suggested', source = 'ml' "
            "WHERE tag_id = ?",
            (montana.id,),
        )
        connection.execute(
            "UPDATE media_tags SET status = 'rejected' WHERE tag_id = ?",
            (ciudad.id,),
        )
        connection.commit()
    finally:
        connection.close()
    return root


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    yield app


def _window(qapp, root) -> MediaWindow:
    """Ventana real: catálogo v4, conexión RW y vocabulario cargado."""
    photos = load_photos(root)
    return MediaWindow(
        photos,
        tag_connection=connect_read_write(root / ".foto" / "catalog.sqlite"),
        tag_catalog=load_tags(root),
    )


def _bombear(qapp, condicion, intentos: int = 4000) -> bool:
    """Procesa eventos hasta que la condición se cumple (sin esperas fijas)."""
    for _ in range(intentos):
        qapp.processEvents()
        if condicion():
            return True
        time.sleep(0.001)
    return condicion()


def _main_window(qapp, root) -> MainWindow:
    """Ventana de la app real con el catálogo sembrado y ya cargada.

    El arranque es en dos fases (ADR 0011): la fase 1 trae solo las favoritas
    (``a.jpg``) y mantiene el token ``catalog`` abierto hasta que la fase 2
    añade el resto (``b.jpg``). Esperar solo a ``window.photos`` devuelve la
    ventana a mitad de arranque, con el token aún activo: las aserciones de
    ``transition_count`` y las que buscan ``b.jpg`` fallan según cómo repartan
    los hilos. Se espera al fin real: worker parado, sin populate en curso y
    sin tokens de actividad.
    """
    config = AppConfig(
        config_path=root / "config.toml",
        media_libraries=(MediaLibrary("default", root, "fast"),),
        version=3,
    )
    window = MainWindow(root, config, root / ".foto")
    window.show()
    assert _bombear(
        qapp,
        lambda: (
            not window._populate_active
            and not window._loader_thread.isRunning()
            and not window.activity.active
        ),
    ), "el arranque en dos fases no terminó"
    return window


def _filter(qapp, window: MainWindow, argument: str) -> None:
    """Ejecuta `:filter` por la vía real y espera a que termine la consulta."""
    inicio = window._filter_generation
    window._run_command(f"filter {argument}")
    if window._filter_generation == inicio:
        return  # rechazada en validación: no llegó a lanzarse la consulta
    assert _bombear(qapp, lambda: not window._filter_pending), "la consulta no terminó"


def _select(window: MediaWindow, index: int) -> None:
    window._select_key(window._visible_keys_cache[index])


def _photo_by_name(window: MediaWindow, name: str) -> MediaItem:
    for photo in window.photos.values():
        if photo.name == name:
            return photo
    raise AssertionError(name)


def _key(key: int) -> QKeyEvent:
    return QKeyEvent(QEvent.KeyPress, key, Qt.KeyboardModifier.NoModifier)


# ----------------------------------------------------------------------
# Reglas puras (sin Qt)
# ----------------------------------------------------------------------
def test_favorite_counts_confirmed_and_suggested_but_not_rejected():
    assert _pure_photo(tags=(_fav("confirmed"),)).favorite is True
    assert _pure_photo(tags=(_fav("suggested"),)).favorite is True
    assert _pure_photo(tags=(_fav("rejected"),)).favorite is False
    assert _pure_photo(tags=()).favorite is False


def test_with_favorite_tag_keeps_the_other_tags():
    playa = MediaTag(name="playa", kind="free", status="confirmed", source="manual")
    photo = _pure_photo(tags=(playa,))

    tagged = with_favorite_tag(photo, True)

    assert tagged.favorite is True
    assert [tag.name for tag in tagged.tags] == ["playa", "fav"]
    fav = tagged.tags[-1]
    assert (fav.kind, fav.status, fav.source) == ("system", "confirmed", "manual")

    untagged = with_favorite_tag(tagged, False)

    assert untagged.favorite is False
    assert [tag.name for tag in untagged.tags] == ["playa"]


def test_photo_search_text_includes_visible_tag_names_only():
    tags = (
        _fav(),
        MediaTag(name="Playa", kind="free", status="confirmed", source="manual"),
        MediaTag(name="secreto", kind="free", status="rejected", source="manual"),
    )

    text = photo_search_text(_pure_photo(tags=tags))

    assert "fav" in text
    assert "playa" in text
    assert "secreto" not in text


def test_photo_matches_tag_name_normalizes_and_ignores_rejected():
    tags = (
        _fav(),
        MediaTag(name="Año 2024", kind="free", status="confirmed", source="manual"),
        MediaTag(name="secreto", kind="free", status="rejected", source="manual"),
    )
    photo = _pure_photo(tags=tags)

    assert photo_matches_tag_name(photo, "año 2024") is True
    assert photo_matches_tag_name(photo, "AÑO  2024") is True
    assert photo_matches_tag_name(photo, "fav") is True
    # «rejected» jamás filtra, aunque el nombre coincida.
    assert photo_matches_tag_name(photo, "secreto") is False
    assert photo_matches_tag_name(photo, "otra") is False


def test_find_tag_in_catalog_resolves_by_normalized_name():
    catalog = (
        MediaTag(name="fav", kind="system", status="confirmed", source="manual"),
        MediaTag(name="Año 2024", kind="free", status="confirmed", source="manual"),
    )

    assert find_tag_in_catalog("año 2024", catalog) is not None
    assert find_tag_in_catalog("AÑO 2024", catalog) is not None
    assert find_tag_in_catalog("inexistente", catalog) is None


def test_tag_chips_carry_name_tooltip_and_favorite_flag():
    tags = (
        _fav(),
        MediaTag(name="playa", kind="free", status="confirmed", source="manual"),
        MediaTag(name="montaña", kind="free", status="suggested", source="ml"),
        MediaTag(name="secreto", kind="free", status="rejected", source="manual"),
    )

    chips = tag_chips(_pure_photo(tags=tags))

    assert chips == (
        ("", "favorita", True),
        ("playa", "playa", False),
        ("montaña", "montaña · sugerida · machine learning", False),
    )


def test_tag_chips_without_favorite_have_no_heart_chip():
    chips = tag_chips(
        _pure_photo(
            tags=(
                MediaTag(name="playa", kind="free", status="confirmed", source="manual"),
            )
        )
    )

    assert chips == (("playa", "playa", False),)


def test_prototype_photos_still_carry_the_favorite_tag():
    photos = make_media_items()

    favorites = [photo for photo in photos if photo.favorite]
    assert len(favorites) == 6
    assert all(
        any(tag.kind == "system" for tag in photo.tags) for photo in favorites
    )
    assert any(any(tag.name == "playa" for tag in photo.tags) for photo in photos)


# ----------------------------------------------------------------------
# Carga: asignaciones del catálogo → modelo de UI
# ----------------------------------------------------------------------
def test_load_photos_maps_the_assignments(media_library):
    by_name = {photo.name: photo for photo in load_photos(media_library)}

    a = by_name["a.jpg"]
    assert {tag.name for tag in a.tags} == {"fav", "Playa", "Montaña", "Ciudad"}
    fav = next(tag for tag in a.tags if tag.kind == "system")
    assert (fav.status, fav.source) == ("confirmed", "manual")
    assert a.favorite is True

    assert by_name["b.jpg"].tags == ()
    assert by_name["b.jpg"].favorite is False


def test_load_tags_returns_the_whole_vocabulary(media_library):
    tags = load_tags(media_library)

    assert [tag.name for tag in tags] == ["fav", "Playa", "Montaña", "Ciudad"]


# ----------------------------------------------------------------------
# `f`: escritura en el catálogo con la conexión RW del visor
# ----------------------------------------------------------------------
def test_favorite_toggle_persists_in_the_catalog(qapp, media_library):
    window = _window(qapp, media_library)
    _select(window, 0)  # a.jpg, favorita de partida
    assert window._current_photo().favorite is True

    # `f` por la vía real de teclado: la rejilla emite «favorite» al dispatcher.
    window.grid.keyPressEvent(_key(Qt.Key_F))
    assert window._current_photo().favorite is False
    assert window.status.message_label.text() == "sin favorito"

    reloaded = {photo.name: photo for photo in load_photos(media_library)}
    assert reloaded["a.jpg"].favorite is False

    window._toggle_favorite()
    reloaded = {photo.name: photo for photo in load_photos(media_library)}
    assert reloaded["a.jpg"].favorite is True

    window.close()
    # La ventana cierra su conexión RW en closeEvent.
    assert window.tag_connection is None


def test_favorite_write_failure_reverts_and_reports(qapp, media_library):
    window = _window(qapp, media_library)
    _select(window, 0)
    window._commit_search("fav")
    assert window._current_photo().favorite is True
    assert window._visible_keys_cache == [_photo_by_name(window, "a.jpg").key]

    # Bloqueo de escritura externo (otro proceso mantiene el lock); con
    # busy_timeout 0 el DELETE falla al instante.
    window.tag_connection.execute("PRAGMA busy_timeout = 0")
    blocker = sqlite3.connect(
        media_library / ".foto" / "catalog.sqlite", isolation_level=None
    )
    try:
        blocker.execute("BEGIN EXCLUSIVE")
        window._toggle_favorite()
    finally:
        blocker.execute("ROLLBACK")
        blocker.close()

    # Revertido en memoria y error persistente en la barra.
    photo = _photo_by_name(window, "a.jpg")
    assert photo.favorite is True
    assert "fav" in window._search_index[photo.key]
    assert bool(window.grid.currentItem().data(FAVORITE_ROLE)) is True
    assert window.status.error_text
    assert "error:" in window.status.message_label.text()
    assert window.status.right_label.text() == "Esc descartar"

    # El rollback también restauró las proyecciones derivadas: el panel y
    # el conjunto visible vuelven a mostrar la favorita.
    flow = window.panel.findChildren(TagChipFlow)[0]
    assert flow._chips[0] == ("", "favorita", True)
    assert window._visible_keys_cache == [photo.key]

    # Y el catálogo queda como estaba.
    reloaded = {p.name: p for p in load_photos(media_library)}
    assert reloaded["a.jpg"].favorite is True

    window.close()


def test_favorite_updates_all_projections(qapp, media_library):
    """El conmutado pasa por una sola ruta y actualiza todas las vistas."""
    window = _window(qapp, media_library)
    try:
        window.show()
        _select(window, 0)
        a = _photo_by_name(window, "a.jpg")
        b = _photo_by_name(window, "b.jpg")
        window._open_viewer()
        assert window._viewer_visible

        window._toggle_favorite()

        a = _photo_by_name(window, "a.jpg")
        assert a.favorite is False
        assert "fav" not in window._search_index[a.key]
        assert bool(window.grid.currentItem().data(FAVORITE_ROLE)) is False
        assert window.viewer.canvas._favorite is False
        flow = window.panel.findChildren(TagChipFlow)[0]
        assert all(chip[0] != "" for chip in flow._chips)
        assert set(window._visible_keys_cache) == {a.key, b.key}

        # Y de vuelta: el chip de favorito reaparece en el panel.
        window._toggle_favorite()
        a = _photo_by_name(window, "a.jpg")
        assert a.favorite is True
        assert "fav" in window._search_index[a.key]
        flow = window.panel.findChildren(TagChipFlow)[0]
        assert flow._chips[0] == ("", "favorita", True)

        # Con un filtro que depende de la etiqueta, el conjunto visible se
        # recalcula en el mismo paso que el resto de proyecciones.
        window._commit_search("fav")
        assert window._visible_keys_cache == [a.key]
        window._toggle_favorite()
        assert window._visible_keys_cache == []
        assert _photo_by_name(window, "a.jpg").favorite is False
    finally:
        window.close()


def test_favorite_follows_persisted_state(qapp, media_library):
    """Si la BD y la UI divergen, gana el estado que devuelve el catálogo."""
    window = _window(qapp, media_library)
    try:
        _select(window, 0)
        assert window._current_photo().favorite is True

        # Otro escritor borra la asignación por fuera de la UI.
        window.tag_connection.execute(
            "DELETE FROM media_tags WHERE media_hash = ? AND tag_id = "
            "(SELECT id FROM tags WHERE kind = 'system' AND name = 'fav')",
            (HASH_A,),
        )
        window.tag_connection.commit()

        window._toggle_favorite()

        photo = _photo_by_name(window, "a.jpg")
        assert photo.favorite is True  # toggle_favorite devolvió True
        assert "fav" in window._search_index[photo.key]
        assert bool(window.grid.currentItem().data(FAVORITE_ROLE)) is True
        assert window.status.message_label.text() == "favorito"
        flow = window.panel.findChildren(TagChipFlow)[0]
        assert flow._chips[0] == ("", "favorita", True)
    finally:
        window.close()


def test_favorite_with_hidden_panel_refreshes_on_open(qapp, media_library):
    """El panel oculto se rellena al abrirlo, no al cambiar la foto."""
    window = MediaWindow(
        load_photos(media_library),
        tag_connection=connect_read_write(media_library / ".foto" / "catalog.sqlite"),
        tag_catalog=load_tags(media_library),
        initial_panel_visible=False,
    )
    try:
        _select(window, 0)
        window._toggle_favorite()
        assert _photo_by_name(window, "a.jpg").favorite is False
        assert window.panel_visible is False

        window.toggle_panel()

        assert window.panel_visible is True
        flow = window.panel.findChildren(TagChipFlow)[0]
        assert all(chip[0] != "" for chip in flow._chips)
    finally:
        window.close()


def test_favorite_toggle_without_connection_stays_in_memory(qapp, media_library):
    window = MediaWindow(load_photos(media_library))
    _select(window, 0)
    assert window._current_photo().favorite is True

    window._toggle_favorite()

    assert window._current_photo().favorite is False
    # Sin conexión no hay escritura: el catálogo no cambia.
    reloaded = {p.name: p for p in load_photos(media_library)}
    assert reloaded["a.jpg"].favorite is True


# ----------------------------------------------------------------------
# `:filter`: consulta en SQL, validación y sustitución sin apilamiento
# ----------------------------------------------------------------------
def test_filter_command_filters_by_tag(qapp, media_library):
    window = _main_window(qapp, media_library)
    try:
        _filter(qapp, window, "#playa")

        clave = _photo_by_name(window, "a.jpg").key
        assert list(window.photos) == [clave]
        assert window._visible_keys_cache == [clave]
        assert "playa" in window._search_index[clave]
        assert window.status._pinned == "filtro: #playa"
        assert window.status.message_label.text() == "filtro: #playa"
    finally:
        window.close()


def test_filter_command_counts_suggested_and_ignores_rejected(qapp, media_library):
    window = _main_window(qapp, media_library)
    try:
        _filter(qapp, window, "#montaña")
        assert [photo.name for photo in window.photos.values()] == ["a.jpg"]

        _filter(qapp, window, "#ciudad")
        assert window.photos == {}
        assert window._visible_keys_cache == []
    finally:
        window.close()


def test_filter_command_normalizes_case_and_substitutes(qapp, media_library):
    window = _main_window(qapp, media_library)
    try:
        _filter(qapp, window, "#PLAYA")
        assert window._filter_expr == parse_filter("#playa")

        # Un nuevo filtro sustituye al anterior: no se apila ni se alterna.
        _filter(qapp, window, "#fav")
        assert window._filter_expr == parse_filter("#fav")
        assert window._filter_input == "#fav"

        _filter(qapp, window, "")
        assert window._filter_expr is None
        assert window._filter_input == ""
        assert window.status._pinned == ""
        assert len(window.photos) == 2
    finally:
        window.close()


def test_filter_command_without_argument_restores_everything(qapp, media_library):
    window = _main_window(qapp, media_library)
    try:
        window._run_command("filter")
        assert _bombear(qapp, lambda: not window._filter_pending)
        assert window._filter_expr is None
        assert window.status.error_text is None
        assert len(window.photos) == 2
        assert len(window._visible_keys_cache) == 2
    finally:
        window.close()


def test_filter_command_rejects_unknown_names_without_changes(qapp, media_library):
    window = _main_window(qapp, media_library)
    try:
        anterior = window._filter_expr
        _filter(qapp, window, "#rio")

        assert window.status.error_text == "etiqueta desconocida: rio"
        assert window._filter_expr == anterior
        assert window.status._pinned == "filtro: #fav"
        assert window._visible_keys_cache == [_photo_by_name(window, "a.jpg").key]
    finally:
        window.close()


def test_filter_command_rejects_unknown_tag_in_compound_expression(qapp, media_library):
    window = _main_window(qapp, media_library)
    try:
        vocabulario = [tag.name for tag in window.tag_catalog]
        _filter(qapp, window, "#playa, #rio")

        assert window.status.error_text == "etiqueta desconocida: rio"
        assert window._filter_expr == parse_filter("#fav")
        assert [tag.name for tag in window.tag_catalog] == vocabulario
        assert window._visible_keys_cache == [_photo_by_name(window, "a.jpg").key]
    finally:
        window.close()


def test_filter_command_reports_syntax_error_verbatim(qapp, media_library):
    window = _main_window(qapp, media_library)
    try:
        with pytest.raises(FilterSyntaxError) as captured:
            parse_filter("#")
        anterior = window._filter_expr

        window._run_command("filter #")

        assert window.status.error_text == str(captured.value)
        assert window._filter_expr == anterior
        assert window._visible_keys_cache == [_photo_by_name(window, "a.jpg").key]
    finally:
        window.close()


def test_filter_command_respects_precedence(qapp, media_library):
    window = _main_window(qapp, media_library)
    try:
        _filter(qapp, window, "#playa, #ciudad #fav")

        expr = window._filter_expr
        assert isinstance(expr, Or)
        assert isinstance(expr.right, And)
        assert [photo.name for photo in window.photos.values()] == ["a.jpg"]
    finally:
        window.close()


def test_retired_tag_command_is_unknown(qapp, media_library):
    window = _window(qapp, media_library)

    window._run_command("tag playa")

    assert "comando desconocido: tag playa" in window.status.message_label.text()
    assert window._filter_expr is None
    assert not window._filter_pending


def test_filter_composes_with_search_in_and(qapp, media_library):
    window = _main_window(qapp, media_library)
    try:
        _filter(qapp, window, "#playa")

        window._commit_search("b")
        assert window._visible_keys_cache == []

        window._commit_search("a")
        assert window._visible_keys_cache == [_photo_by_name(window, "a.jpg").key]
    finally:
        window.close()


def test_set_photos_clears_the_filter(qapp, media_library):
    window = _window(qapp, media_library)
    a = _photo_by_name(window, "a.jpg")
    window.set_photos(
        load_photos(media_library),
        filter_expr=parse_filter("#fav"),
        filter_keys=frozenset({a.key}),
        filter_input="#fav",
    )
    assert window._filter_expr == parse_filter("#fav")

    window.set_photos(load_photos(media_library))

    assert window._filter_expr is None
    assert window.status._pinned == ""
    assert len(window._visible_keys_cache) == 2


def test_set_photos_can_start_with_a_sql_filter(qapp, media_library):
    """El resultado SQL rige el populate; no se comprueban etiquetas en la UI."""
    window = _window(qapp, media_library)
    a = _photo_by_name(window, "a.jpg")

    window.set_photos(
        load_photos(media_library),
        filter_expr=parse_filter("#fav"),
        filter_keys=frozenset({a.key}),
        filter_input="#fav",
    )

    assert window._filter_expr == parse_filter("#fav")
    assert window.status._pinned == "filtro: #fav"
    assert window._visible_keys_cache == [a.key]
    # El arranque en dos fases conserva las dos fotos en memoria; la que no
    # pasó el filtro queda oculta por su clave, no por nombre de etiqueta.
    assert len(window._grid_items) == 2


def test_empty_result_of_filter_explains_itself(qapp, media_library):
    window = _main_window(qapp, media_library)
    try:
        _filter(qapp, window, "#ciudad")

        assert "Sin coincidencias con el filtro" in window.empty_label.text()
        assert ":filter off" in window.empty_label.text()
    finally:
        window.close()


# ----------------------------------------------------------------------
# Búsqueda `/` por nombre de etiqueta (incluido fav)
# ----------------------------------------------------------------------
def test_search_finds_photos_by_tag_name(qapp, media_library):
    window = _window(qapp, media_library)

    window._commit_search("fav")
    assert window._visible_keys_cache == [_photo_by_name(window, "a.jpg").key]

    window._commit_search("playa")
    assert window._visible_keys_cache == [_photo_by_name(window, "a.jpg").key]


# ----------------------------------------------------------------------
# Panel de metadatos: sección «Etiquetas» con chips
# ----------------------------------------------------------------------
def test_metadata_panel_shows_the_tag_chips(qapp, media_library):
    window = _window(qapp, media_library)
    window.panel.set_photo(_photo_by_name(window, "a.jpg"))

    flows = window.panel.findChildren(TagChipFlow)

    assert len(flows) == 1
    flow = flows[0]
    assert flow.labels() == ("", "Montaña", "Playa")
    assert flow._chips[0] == ("", "favorita", True)
    assert flow._chips[1] == ("Montaña", "Montaña · sugerida · machine learning", False)


def test_metadata_panel_without_tags_has_no_tags_section(qapp, media_library):
    window = _window(qapp, media_library)
    window.panel.set_photo(_photo_by_name(window, "b.jpg"))

    assert window.panel.findChildren(TagChipFlow) == []


# ----------------------------------------------------------------------
# Dibujo de los chips (rejilla, visor y panel)
# ----------------------------------------------------------------------
def test_chip_flow_wraps_into_rows_by_width(qapp):
    flow = TagChipFlow()
    flow.set_chips(
        (
            ("una", "una", False),
            ("dos", "dos", False),
            ("tres", "tres", False),
            ("cuatro", "cuatro", False),
        )
    )
    flow.resize(160, 40)

    assert flow.heightForWidth(160) > PANEL_CHIP_H  # dos filas como mínimo
    assert flow.heightForWidth(1200) == PANEL_CHIP_H  # todo en una fila


def test_chip_flow_paints_and_shows_the_tooltip(qapp):
    flow = TagChipFlow()
    flow.set_chips((("", "favorita", True), ("playa", "playa · playa", False)))
    flow.resize(300, PANEL_CHIP_H)
    pixmap = flow.grab()

    assert not pixmap.isNull()
    # El chip de favorito es carmesí: algún píxel de la zona izquierda.
    colors = {
        pixmap.toImage().pixelColor(x, PANEL_CHIP_H // 2).name()
        for x in range(40)
    }
    assert CHIP_FAVORITE_COLOR.name() in colors


def test_canvas_paints_the_favorite_chip(qapp):
    canvas = MediaCanvas()
    pixmap = QPixmap(200, 120)
    pixmap.fill(Qt.darkGray)
    canvas.resize(200, 120)
    canvas.set_image(pixmap)
    canvas.set_favorite(True)

    grabbed = canvas.grab().toImage()
    colors = {
        grabbed.pixelColor(x, y).name()
        for x in range(140, 200, 2)
        for y in range(16, 56, 2)
    }
    assert CHIP_FAVORITE_COLOR.name() in colors

    canvas.set_favorite(False)
    grabbed = canvas.grab().toImage()
    colors = {
        grabbed.pixelColor(x, y).name()
        for x in range(140, 200, 2)
        for y in range(16, 56, 2)
    }
    assert CHIP_FAVORITE_COLOR.name() not in colors


# ----------------------------------------------------------------------
# Fase C — recarga en segundo plano, feedback y `/` acotado
# ----------------------------------------------------------------------
def test_filter_replaces_the_in_memory_library_with_the_sql_result(qapp, media_library):
    window = _main_window(qapp, media_library)
    try:
        b = _photo_by_name(window, "b.jpg")

        _filter(qapp, window, "#fav")

        assert len(window.photos) == 1
        assert b.key not in window.photos
        assert b.key not in window._search_index
        assert b.key not in window._grid_items
        assert window._total_count == 2  # M = total del catálogo (D8)
        assert "1 de 2" in window.status._idle_right
    finally:
        window.close()


def test_pinned_and_indicator_during_and_after_the_query(qapp, media_library, monkeypatch):
    window = _main_window(qapp, media_library)
    compuerta = threading.Event()
    real = app_module.load_media_library_phases

    def pausada(*args, **kwargs):
        callback = kwargs.get("on_first_phase")

        def on_first(first):
            if callback is not None:
                callback(first)
            compuerta.wait(3.0)

        kwargs["on_first_phase"] = on_first
        return real(*args, **kwargs)

    try:
        inicial = window.activity.transition_count
        monkeypatch.setattr(app_module, "load_media_library_phases", pausada)
        window._run_command("filter #playa")
        assert _bombear(
            qapp,
            lambda: window._filter_pending
            and window.status._pinned == "estableciendo filtro…",
        ), "no apareció el fijado durante la consulta"
        assert "filter" in window.activity.active
        assert window.activity.transition_count == inicial + 1

        compuerta.set()
        assert _bombear(qapp, lambda: not window._filter_pending)
        assert window.status._pinned == "filtro: #playa"
        assert window.activity.active == frozenset()
        assert window.activity.transition_count == inicial + 2
        bajadas: list[bool] = []
        window.activity.busy_changed.connect(bajadas.append)
        window.status.set_pinned("filtro: #playa")
        assert bajadas == []
    finally:
        compuerta.set()
        window.close()


def test_filter_failure_reports_and_releases_the_indicator(qapp, media_library, monkeypatch):
    window = _main_window(qapp, media_library)

    def falla(*args, **kwargs):
        raise RuntimeError("consulta rota")

    try:
        inicial = window.activity.transition_count
        monkeypatch.setattr(app_module, "load_media_library_phases", falla)
        _filter(qapp, window, "#playa")

        assert window.status.error_text == "consulta rota"
        assert window.status._pinned == "filtro: #fav"
        assert window.activity.active == frozenset()
        assert window.activity.transition_count == inicial + 2
        assert window._filter_expr == parse_filter("#fav")
        assert [photo.name for photo in window.photos.values()] == ["a.jpg", "b.jpg"]
    finally:
        window.close()


def test_escape_cancels_the_query_without_partial_results(qapp, media_library, monkeypatch):
    window = _main_window(qapp, media_library)
    compuerta = threading.Event()
    real = app_module.load_media_library_phases

    def pausada(*args, **kwargs):
        callback = kwargs.get("on_first_phase")

        def on_first(first):
            if callback is not None:
                callback(first)
            compuerta.wait(3.0)

        kwargs["on_first_phase"] = on_first
        return real(*args, **kwargs)

    try:
        monkeypatch.setattr(app_module, "load_media_library_phases", pausada)
        window._run_command("filter #playa")
        assert _bombear(qapp, lambda: window._filter_pending)

        window.keyPressEvent(
            QKeyEvent(QEvent.Type.KeyPress, Qt.Key_Escape, Qt.KeyboardModifier.NoModifier)
        )
        assert window._filter_pending is False
        assert window.status._pinned == "filtro: #fav"
        assert "filter" not in window.activity.active
        assert window._filter_expr == parse_filter("#fav")

        compuerta.set()
        qapp.processEvents()
        assert window._filter_expr == parse_filter("#fav")  # señal tardía ignorada
        assert [photo.name for photo in window.photos.values()] == ["a.jpg", "b.jpg"]
    finally:
        compuerta.set()
        window.close()


def test_search_is_bounded_by_the_filter_and_escape_keeps_it(qapp, media_library):
    window = _main_window(qapp, media_library)
    try:
        a = _photo_by_name(window, "a.jpg")
        b = _photo_by_name(window, "b.jpg")
        # La foto de fuera del filtro lleva el mismo nombre que la favorita.
        b_renombrada = replace(b, name="a.jpg")
        window.photos[b.key] = b_renombrada
        window._search_index[b.key] = photo_search_text(b_renombrada)

        window._commit_search("a.jpg")
        assert window._visible_keys_cache == [a.key]  # nunca b, aunque coincida

        window._commit_search("b.jpg")
        assert window._visible_keys_cache == []  # el segundo `/` sustituye al primero

        window._commit_search("a.jpg")
        window.keyPressEvent(
            QKeyEvent(QEvent.Type.KeyPress, Qt.Key_Escape, Qt.KeyboardModifier.NoModifier)
        )
        assert window.search_text == ""
        assert window._filter_expr == parse_filter("#fav")
        assert window._visible_keys_cache == [a.key]
    finally:
        window.close()


def test_off_is_session_only_and_restores_canonical_order(qapp, media_library):
    window = _main_window(qapp, media_library)
    try:
        _filter(qapp, window, "off")

        assert window._filter_expr is None
        assert len(window.photos) == 2
        assert "2 de 2" in window.status._idle_right
        assert window._visible_keys_cache == [
            photo.key for photo in sorted_photos(list(window.photos.values()), "date")
        ]
    finally:
        window.close()

    # Un arranque nuevo vuelve a aplicar `#fav`: nada se persistió.
    otro = _main_window(qapp, media_library)
    try:
        assert otro._filter_expr == parse_filter("#fav")
        assert [photo.name for photo in otro.photos.values() if photo.favorite] == [
            "a.jpg"
        ]
        assert len(otro._filter_keys) == 1
        assert list(otro._filter_keys) == [otro._visible_keys_cache[0]]
    finally:
        otro.close()


def test_unfavorite_under_the_filter_reloads_immediately(qapp, media_library):
    window = _main_window(qapp, media_library)
    try:
        a = _photo_by_name(window, "a.jpg")
        window._select_key(a.key)
        generacion = window._filter_generation

        window._toggle_favorite()

        assert window._filter_generation == generacion + 1
        assert _bombear(qapp, lambda: not window._filter_pending)
        assert a.key not in window.photos
        assert a.key not in window._visible_keys_cache
    finally:
        window.close()


def test_favorite_outside_the_filter_does_not_reload(qapp, media_library):
    window = _main_window(qapp, media_library)
    try:
        _filter(qapp, window, "off")
        b = _photo_by_name(window, "b.jpg")
        window._select_key(b.key)
        generacion = window._filter_generation

        window._toggle_favorite()

        assert window._filter_generation == generacion
        assert b.key in window.photos
        assert window._current_photo().favorite is True
    finally:
        window.close()
