"""Arranque progresivo de la UI (paso 2 del prompt de 25k; ADR 0011).

Ciclo completo sin pantalla: ventana con estado de carga → carga del
catálogo en el worker → populate de la rejilla por lotes → búsqueda y
cierre a mitad sin errores. Incluye la regresión de la salida por
``Ctrl+q``/``:q`` (``aboutToQuit``), que no pasa por el ``closeEvent``.
"""

from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QSize, Qt, QThread, QTimer
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication, QListWidgetItem

from foto.core.errors import CatalogError
from foto.core.filter_query import parse_filter
from foto.core.media_library import MediaLibraryLoadCancelled
from foto.storage.catalog import CATALOG_FILE_NAME, Catalog
from foto.storage.config import AppConfig, MediaLibrary
from foto.storage.tags import connect_read_write
from foto.ui import app as app_module
from foto.ui import window as window_module
from foto.ui.activity import ActivityTracker
from foto.ui.canvas import ImageLoadTask
from foto.ui.grid import GROUP_ROLE, HEADER_ROLE, PHOTO_ROLE, THUMB_H, THUMB_W
from foto.ui.models import MediaItem, MediaLibraryStatus, MediaTag
from foto.ui.presentation import photo_group, prepare_photos
from foto.ui.thumbnails import ThumbnailService, ThumbnailTask
from foto.ui.window import MediaWindow
from tests.ui_factories import make_media_item

NOW = "2026-11-19T09:00:00+00:00"


FIVE_PHOTOS = [
    make_media_item(f"{letra}.jpg", f"2024-05-0{indice} 08:00")
    for indice, letra in enumerate("abcde", start=1)
]


@pytest.fixture(scope="module")
def qapp():
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture()
def progresivo(qapp, monkeypatch):
    """Ventana con el umbral del populate por lotes reducido para probarlo.

    Con bibliotecas pequeñas el populate es el síncrono de siempre; el
    umbral se baja a 2 ítems y el lote a 2 para ejercitar el camino
    progresivo de forma determinista.
    """
    monkeypatch.setattr(window_module, "POPULATE_SYNC_LIMIT", 2)
    monkeypatch.setattr(window_module, "POPULATE_BATCH_SIZE", 2)
    return qapp


def _apply_sql_filter(window, photos: list[MediaItem]) -> None:
    """Aplica en la ventana base el conjunto de claves que entregó el SQL."""
    window._filter_expr = parse_filter("#fav")
    window._filter_keys = frozenset(photo.key for photo in photos)
    window._filter_input = "#fav"
    window._note_filter_change()
    window._apply_filter(window._filter_text)


def _ventana(qapp, photos: list[MediaItem]) -> MediaWindow:
    window = MediaWindow(
        photos,
        thumbnails={},
        placeholder_icon=None,
        thumbnail_loader=None,
        title="test",
        initial_panel_visible=False,
        grid_row=True,
    )
    return window


def _bombear(qapp, condicion, intentos: int = 4000) -> bool:
    """Procesa eventos hasta que se cumpla la condición (sin esperas fijas)."""
    for _ in range(intentos):
        qapp.processEvents()
        if condicion():
            return True
        time.sleep(0.002)
    return condicion()


def _fase_inicial(
    photos=None, tags=None, media_libraries=None, *, total: int = 1, has_more: bool = False
):
    """``MediaLibraryFirstPhase`` con datos puros para los tests del worker (A.3)."""
    return app_module.MediaLibraryFirstPhase(
        photos=[FIVE_PHOTOS[0]] if photos is None else photos,
        tags=["etiqueta"] if tags is None else tags,
        media_libraries=("ubicación",) if media_libraries is None else media_libraries,
        total=total,
        has_more=has_more,
        prepared=None,
    )


def _fases_vacias():
    """Resultado sin fase 2: la fase 1 ya era la biblioteca completa."""
    first = _fase_inicial(photos=[], total=0)
    return app_module.MediaLibraryLoadPhases(first=first, remaining=[])


# ----------------------------------------------------------------------
# T2.4 — populate síncrono y por lotes
# ----------------------------------------------------------------------
def test_small_library_populates_synchronously(qapp):
    """Bajo el umbral, el populate es el monolítico de siempre."""
    window = _ventana(qapp, FIVE_PHOTOS)
    assert window._populate_active is False
    assert len(window._grid_items) == 5
    assert window._visible_count() == 5
    window.close()


def test_constructor_populates_the_grid_once(qapp, monkeypatch):
    """El constructor popula la rejilla una sola vez (R1).

    Regresión del doble populate: la llamada que ignoraba el resultado y
    ocurría antes de conectar las señales ya no existe; queda la segunda,
    que contempla el camino síncrono y el diferido.
    """
    llamadas: list[list[MediaItem]] = []
    original = MediaWindow._populate_grid

    def espia(self, photos):
        llamadas.append(list(photos))
        return original(self, photos)

    monkeypatch.setattr(MediaWindow, "_populate_grid", espia)

    window = _ventana(qapp, FIVE_PHOTOS)
    try:
        assert len(llamadas) == 1
        assert llamadas[0] == FIVE_PHOTOS
        assert len(window._grid_items) == 5
        assert window._visible_count() == 5
        assert window.grid.currentItem() is not None
    finally:
        window.close()


def test_progressive_populate_inserts_in_batches(qapp, progresivo):
    """Por encima del umbral, la rejilla entra lote a lote y termina completa.

    Tras el primer lote la rejilla ya tiene ítems y la caché de visibles
    es coherente; al terminar, ``_grid_items`` y los recuentos cubren
    toda la biblioteca.
    """
    window = _ventana(qapp, FIVE_PHOTOS)
    try:
        assert window._populate_active is True
        assert len(window._grid_items) == 0

        assert _bombear(qapp, lambda: len(window._grid_items) >= 2)
        assert window._populate_active is True
        assert len(window._grid_items) == 2
        assert window._visible_count() == 2
        assert len(window.grid._visible_rows) == 2

        assert _bombear(qapp, lambda: not window._populate_active)
        assert len(window._grid_items) == 5
        assert window._visible_count() == 5
        assert len(window.grid._visible_rows) == 5
        # La primera selección quedó puesta al terminar (T2.4).
        assert window.grid.currentItem() is not None
    finally:
        window.close()


def test_progressive_populate_defers_the_callers_post_work(qapp, progresivo):
    """``set_photos`` con lotes restaura la selección solo al terminar."""
    window = _ventana(qapp, [])
    try:
        window.photos = {photo.key: photo for photo in FIVE_PHOTOS}
        assert window._populate_active is False
        window._populate_grid(FIVE_PHOTOS)
        assert window._populate_active is True
        assert window.status._idle_right == "0 de 0"

        assert _bombear(qapp, lambda: len(window._grid_items) >= 2)
        assert window.status._idle_right.startswith("2 de 5")

        assert _bombear(qapp, lambda: not window._populate_active)
        assert window._visible_count() == 5
        assert window.status._idle_right.startswith("5 de 5")
    finally:
        window.close()


def test_search_works_mid_populate(qapp, progresivo):
    """Búsqueda a medio populate: coherente con lo insertado, y al final total.

    Cada ítem nace ya oculto o visible según el filtro vigente, y la
    caché de visibles se mantiene lote a lote: la decisión del prompt
    (funcionar a medio populate) queda fijada.
    """
    window = _ventana(qapp, FIVE_PHOTOS)
    try:
        assert _bombear(qapp, lambda: len(window._grid_items) >= 2)
        insertadas = set(window._grid_items)

        window.search_text = "a.jpg"
        window._apply_filter("a.jpg")

        visibles = set(window._visible_keys_cache)
        assert visibles <= insertadas
        assert all(
            "a.jpg" in window._search_index[key] for key in visibles
        )

        assert _bombear(qapp, lambda: not window._populate_active)
        assert window._visible_count() == 1
        assert set(window._visible_keys_cache) == {"a.jpg"}
    finally:
        window.close()


def test_live_search_survives_populate(qapp, progresivo):
    """La búsqueda viva escrita entre lotes no se pierde al terminar (A3)."""
    window = _ventana(qapp, FIVE_PHOTOS)
    try:
        assert _bombear(qapp, lambda: len(window._grid_items) >= 2)

        # Solo el filtro vivo: ``search_text`` sigue siendo la consulta
        # confirmada (vacía).
        window._apply_filter("a.jpg")
        assert window.search_text == ""

        assert _bombear(qapp, lambda: not window._populate_active)
        assert window._filter_text == "a.jpg"
        assert window.search_text == ""
        assert window._visible_keys_cache == [FIVE_PHOTOS[0].key]
    finally:
        window.close()


def test_cancel_search_restores_committed_filter(qapp):
    """Cancelar con Esc vuelve al texto confirmado, no al vivo (A3)."""
    window = _ventana(qapp, FIVE_PHOTOS)
    try:
        window._commit_search("a.jpg")
        assert window._visible_keys_cache == [FIVE_PHOTOS[0].key]

        window._apply_filter("b.jpg")
        assert window._visible_keys_cache == [FIVE_PHOTOS[1].key]

        window._cancel_prompt("search")

        assert window._filter_text == "a.jpg"
        assert window.search_text == "a.jpg"
        assert window._visible_keys_cache == [FIVE_PHOTOS[0].key]
    finally:
        window.close()


def test_sort_mid_populate_keeps_live_filter(qapp, progresivo):
    """``:sort`` a medio populate conserva la consulta viva (A3)."""
    window = _ventana(qapp, FIVE_PHOTOS)
    try:
        assert _bombear(qapp, lambda: len(window._grid_items) >= 2)
        window._apply_filter("a.jpg")

        window._sort_grid("camera")

        assert _bombear(qapp, lambda: not window._populate_active)
        assert window._filter_text == "a.jpg"
        assert window._visible_keys_cache == [FIVE_PHOTOS[0].key]
    finally:
        window.close()


def test_sql_filter_mid_populate_keeps_live_filter(qapp, progresivo):
    """El filtro SQL a medio populate compone con la consulta viva (A3)."""
    fav = MediaTag(name="fav", kind="system", status="confirmed", source="manual")
    photos = [
        make_media_item("a.jpg", "2024-05-01 08:00", tags=(fav,)),
        make_media_item("b.jpg", "2024-05-02 08:00", tags=(fav,)),
        make_media_item("c.jpg", "2024-05-03 08:00"),
    ]
    window = _ventana(qapp, photos)
    try:
        assert _bombear(qapp, lambda: len(window._grid_items) >= 2)
        window._apply_filter("a.jpg")

        _apply_sql_filter(window, photos[:2])

        assert _bombear(qapp, lambda: not window._populate_active)
        assert window._filter_text == "a.jpg"
        assert window._filter_expr == parse_filter("#fav")
        assert window._visible_keys_cache == [photos[0].key]
    finally:
        window.close()


def _verificar_recuentos_y_navegacion(window, claves: list[str]) -> None:
    """Recuentos, posiciones y ``0``/``$`` sobre las claves visibles dadas."""
    assert window._visible_keys_cache == claves
    assert window._visible_positions_by_key == {
        key: indice for indice, key in enumerate(claves)
    }
    assert len(window.grid._visible_rows) == len(claves)
    assert window.status._idle_right.startswith(f"{len(claves)} de ")
    if not claves:
        return
    window._dispatch("group_first")
    assert window._current_photo().key == claves[0]
    window._dispatch("group_last")
    assert window._current_photo().key == claves[-1]


def test_finish_populate_skips_filter_pass_when_filter_did_not_change(qapp, progresivo):
    """B.4: sin cambio de filtro, la pasada final de ``_apply_filter`` se omite."""
    window = _ventana(qapp, FIVE_PHOTOS)
    llamadas: list[str] = []
    original = window._apply_filter

    def contada(texto: str) -> None:
        llamadas.append(texto)
        original(texto)

    window._apply_filter = contada
    try:
        assert window._populate_active
        assert _bombear(qapp, lambda: not window._populate_active)
        # Los lotes ya dejaron todo coherente: ninguna pasada al terminar.
        assert llamadas == []
        claves = [foto.key for foto in reversed(FIVE_PHOTOS)]
        assert window._visible_keys_cache == claves
        assert window._current_photo().key == claves[0]
        _verificar_recuentos_y_navegacion(window, claves)
    finally:
        window.close()


@pytest.mark.parametrize("accion", ["search", "tag"])
def test_finish_populate_reapplies_filter_when_it_changed_between_batches(
    qapp, progresivo, accion
):
    """B.4: si el filtro cambia entre lotes, la pasada final sí se ejecuta."""
    if accion == "tag":
        fav = MediaTag(name="fav", kind="system", status="confirmed", source="manual")
        fotos = [
            make_media_item(
                f"{letra}.jpg",
                f"2024-05-0{indice} 08:00",
                tags=(fav,) if indice == 1 else (),
            )
            for indice, letra in enumerate("abcde", start=1)
        ]
    else:
        fotos = FIVE_PHOTOS
    window = _ventana(qapp, fotos)
    llamadas: list[str] = []
    original = window._apply_filter

    def contada(texto: str) -> None:
        llamadas.append(texto)
        original(texto)

    window._apply_filter = contada
    try:
        assert _bombear(qapp, lambda: len(window._grid_items) >= 2)
        if accion == "search":
            window._apply_filter("a.jpg")
        else:
            _apply_sql_filter(window, [foto for foto in fotos if foto.favorite])
        assert llamadas
        assert _bombear(qapp, lambda: not window._populate_active)
        # La pasada final se ejecutó de nuevo con el filtro vigente.
        assert len(llamadas) >= 2
        assert llamadas[-1] == ("a.jpg" if accion == "search" else "")
        esperadas = [fotos[0].key]
        # El resultado coincide con un recálculo completo de la visibilidad.
        assert window._visible_keys_cache == esperadas
        assert all(
            key in window._search_index
            and (
                "a.jpg" in window._search_index[key]
                if accion == "search"
                else key == esperadas[0]
            )
            for key in window._visible_keys_cache
        )
        _verificar_recuentos_y_navegacion(window, esperadas)
    finally:
        window.close()


def test_sort_mid_populate_does_not_lose_the_cursor(qapp, progresivo):
    """``:sort`` durante un populate cancela la sesión vieja y no pierde nada."""
    window = _ventana(qapp, FIVE_PHOTOS)
    try:
        assert _bombear(qapp, lambda: len(window._grid_items) >= 2)
        assert window._populate_active is True

        window._sort_grid("camera")
        # La sesión anterior quedó cancelada y la nueva manda.
        assert window._populate_active is True
        assert _bombear(qapp, lambda: not window._populate_active)
        assert len(window._grid_items) == 5
        assert window._visible_count() == 5
        assert window.grid.currentItem() is not None
    finally:
        window.close()


# ----------------------------------------------------------------------
# R9 — los grupos se calculan dentro del lote, no antes del primer lote
# ----------------------------------------------------------------------
def test_no_upfront_group_materialization(qapp, progresivo, monkeypatch):
    """Nada se materializa de grupos antes del primer lote (R9).

    El contador de ``photo_group`` sigue a cero cuando ``_populate_grid``
    vuelve (el primer ``QTimer`` aún no disparó) y al terminar el
    populate suma una llamada por foto.
    """
    llamadas: list[MediaItem] = []
    original = window_module.photo_group

    def contada(photo, key):
        llamadas.append(photo)
        return original(photo, key)

    monkeypatch.setattr(window_module, "photo_group", contada)
    window = _ventana(qapp, FIVE_PHOTOS)
    try:
        assert window._populate_active is True
        assert llamadas == []

        assert _bombear(qapp, lambda: not window._populate_active)
        assert len(llamadas) == len(FIVE_PHOTOS)
    finally:
        window.close()


def test_groups_and_headers_survive_mid_populate(qapp, progresivo):
    """Cabeceras, grupos y visibles coherentes a mitad de populate (R9).

    Biblioteca con varios grupos por fecha (dos meses) y por lugar
    (cuatro países más una foto sin lugar): a mitad del populate por
    fecha y al terminar el repoblado por ``:sort location`` cada foto
    insertada lleva el grupo que dicta ``photo_group``, su cabecera está
    desocultada si tiene fotos visibles y la caché de visibles coincide
    con la rejilla.
    """
    photos = [
        make_media_item(
            "paris.jpg", "2024-05-01 08:00", place_country="Francia", place_city="París"
        ),
        make_media_item(
            "madrid.jpg",
            "2024-05-02 08:00",
            place_country="España",
            place_city="Madrid",
        ),
        make_media_item("roma.jpg", "2024-06-01 08:00", place_country="Italia", place_city="Roma"),
        make_media_item(
            "sevilla.jpg",
            "2024-06-02 08:00",
            place_country="España",
            place_city="Sevilla",
        ),
        make_media_item("sin-lugar.jpg", "2024-05-03 08:00"),
    ]

    def comprobar(window) -> None:
        cabeceras: list[str] = []
        cabecera_por_grupo: dict[str, QListWidgetItem] = {}
        grupos: list[tuple[str, str]] = []
        visibles: list[str] = []
        for row in range(window.grid.count()):
            item = window.grid.item(row)
            if item.data(HEADER_ROLE):
                cabeceras.append(item.text())
                cabecera_por_grupo.setdefault(item.data(GROUP_ROLE), item)
            else:
                clave = item.data(PHOTO_ROLE)
                grupo = photo_group(window.photos[clave], window._sort_key)
                assert item.data(GROUP_ROLE) == grupo[0]
                grupos.append(grupo)
                if not item.isHidden():
                    visibles.append(clave)
        # Las cabeceras parten la rejilla en bloques consecutivos: hay
        # una por grupo distinto, en el mismo orden y con la etiqueta
        # que dicta ``photo_group``.
        por_grupo: dict[str, str] = {}
        for clave_grupo, etiqueta in grupos:
            por_grupo.setdefault(clave_grupo, etiqueta)
        assert cabeceras == list(por_grupo.values())
        # Sin filtro activo, todo grupo con fotos tiene su cabecera a la vista.
        for clave_grupo in por_grupo:
            assert not cabecera_por_grupo[clave_grupo].isHidden()
        # La caché de visibles coincide con lo visible en la rejilla.
        assert window._visible_keys_cache == visibles

    window = _ventana(qapp, photos)
    try:
        assert _bombear(qapp, lambda: len(window._grid_items) >= 2)
        assert window._populate_active is True
        comprobar(window)

        window._sort_grid("location")
        assert _bombear(qapp, lambda: not window._populate_active)
        comprobar(window)
        assert len(window._grid_items) == len(photos)
        assert window._visible_count() == len(photos)
    finally:
        window.close()


# ----------------------------------------------------------------------
# T2.5 — miniaturas durante el populate
# ----------------------------------------------------------------------
def test_visible_thumbnail_requests_ignore_uninserted_items(qapp, progresivo):
    """Las peticiones de miniatura solo tocan ítems ya insertados (T2.5).

    ``_visible_photo_keys`` recorre la rejilla real, así que una foto aún
    no insertada jamás entra en la cola; a medio populate la lista de
    claves visibles es subconjunto de las insertadas.
    """
    window = _ventana(qapp, FIVE_PHOTOS)
    try:
        assert _bombear(qapp, lambda: len(window._grid_items) >= 2)
        insertadas = set(window._grid_items)

        claves = window._visible_photo_keys()

        assert set(claves) <= insertadas
        assert set(claves) == set(window._visible_keys_cache)
    finally:
        window.close()


# ----------------------------------------------------------------------
# T2.6 — cancelación y cierre limpio
# ----------------------------------------------------------------------
def test_close_mid_populate_leaves_no_live_timers(qapp, progresivo):
    """Cerrar a medio populate: sin timers, sin sesión y sin traceback."""
    window = _ventana(qapp, FIVE_PHOTOS)
    assert _bombear(qapp, lambda: len(window._grid_items) >= 2)
    assert window._populate_active is True

    window.close()

    assert window._populate_active is False
    assert window._populate_state is None
    assert not window._populate_timer.isActive()
    assert not window._visible_timer.isActive()
    assert not window._g_timer.isActive()
    qapp.processEvents()  # nada más entra por el bucle: sin errores


def test_shutdown_is_idempotent(qapp):
    """El apagado puede repetirse (``closeEvent`` + ``aboutToQuit``)."""
    window = _ventana(qapp, FIVE_PHOTOS)
    try:
        window._visible_timer.start()
        window._g_timer.start()

        window.shutdown_background_work()
        window.shutdown_background_work()

        assert window._closing is True
        assert not window._visible_timer.isActive()
        assert not window._g_timer.isActive()
    finally:
        window.close()


def test_late_populate_batch_after_shutdown_is_ignored(qapp, progresivo):
    """El trabajo que llega tras el apagado no toca rejilla ni timers (A5)."""
    pedidas: list = []
    window = MediaWindow(
        FIVE_PHOTOS,
        thumbnails={},
        placeholder_icon=None,
        thumbnail_loader=lambda requests: pedidas.append(requests),
        title="test",
        initial_panel_visible=False,
        grid_row=True,
    )
    try:
        assert _bombear(qapp, lambda: len(window._grid_items) >= 2)
        window.shutdown_background_work()
        items = len(window._grid_items)
        filas = list(window.grid._visible_rows)
        pedidas.clear()

        window._populate_next_batch()
        window._schedule_visible_thumbnails()
        window._request_visible_thumbnails()
        window._clear_g_pending()
        qapp.processEvents()

        assert len(window._grid_items) == items
        assert window.grid._visible_rows == filas
        assert pedidas == []
        assert not window._populate_timer.isActive()
        assert not window._visible_timer.isActive()
        assert not window._g_timer.isActive()
        assert window._populate_state is None
    finally:
        window.close()


# ----------------------------------------------------------------------
# T2.3 — el worker de carga
# ----------------------------------------------------------------------
def test_worker_emits_loaded_with_pure_data(qapp, tmp_path, monkeypatch):
    """La fase 1 entrega ``(fotos, tags, ubicaciones, total, has_more)`` puro."""

    def fake_load_media_library_phases(
        path, meta, *, should_continue=None, on_first_phase=None
    ):
        assert should_continue is not None
        assert should_continue() is True
        first = _fase_inicial(total=1)
        on_first_phase(first)
        return app_module.MediaLibraryLoadPhases(first=first, remaining=[])

    monkeypatch.setattr(app_module, "load_media_library_phases", fake_load_media_library_phases)
    worker = app_module.MediaLibraryLoadWorker(tmp_path, tmp_path)
    results: list = []
    completed: list = []
    worker.loaded.connect(
        lambda p, t, l, total, more, prep: results.append(
            (p, t, l, total, more, prep)
        )
    )
    worker.media_library_complete.connect(lambda rest, prep: completed.append((rest, prep)))
    worker.failed.connect(lambda m: results.append(("failed", m)))

    worker.load()

    assert results == [
        ([FIVE_PHOTOS[0]], ["etiqueta"], ("ubicación",), 1, False, None)
    ]
    assert completed == [([], None)]


def test_worker_cancel_discards_the_result(qapp, tmp_path, monkeypatch):
    """Cancelado antes de cargar: la guardia corta y no se emite nada."""

    def fake_load_media_library_phases(
        path, meta, *, should_continue=None, on_first_phase=None
    ):
        assert should_continue() is False
        raise MediaLibraryLoadCancelled

    monkeypatch.setattr(app_module, "load_media_library_phases", fake_load_media_library_phases)
    worker = app_module.MediaLibraryLoadWorker(tmp_path, tmp_path)
    results: list = []
    completed: list = []
    worker.loaded.connect(lambda *a: results.append("loaded"))
    worker.media_library_complete.connect(lambda rest, prep: completed.append((rest, prep)))
    worker.failed.connect(lambda *a: results.append("failed"))

    worker.cancel()
    worker.load()

    assert results == []
    # Una sola emisión final también en cancelación (criterio 6).
    assert completed == [([], None)]


def test_worker_reports_load_failures(qapp, tmp_path, monkeypatch):
    """El fallo de la carga llega por ``failed`` con el mensaje del guard."""

    def fake_load_media_library_phases(
        path, meta, *, should_continue=None, on_first_phase=None
    ):
        raise RuntimeError("No se pudo abrir el catálogo: boom")

    monkeypatch.setattr(app_module, "load_media_library_phases", fake_load_media_library_phases)
    worker = app_module.MediaLibraryLoadWorker(tmp_path, tmp_path)
    results: list = []
    worker.loaded.connect(lambda *a: results.append("loaded"))
    worker.failed.connect(lambda m: results.append(m))

    worker.load()

    assert results == ["No se pudo abrir el catálogo: boom"]


def test_worker_reports_sqlite_errors(qapp, tmp_path, monkeypatch):
    """Un ``sqlite3.Error`` del catálogo llega por ``failed`` (A2)."""

    def fake_load_media_library_phases(
        path, meta, *, should_continue=None, on_first_phase=None
    ):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(app_module, "load_media_library_phases", fake_load_media_library_phases)
    worker = app_module.MediaLibraryLoadWorker(tmp_path, tmp_path)
    results: list = []
    worker.loaded.connect(lambda *a: results.append("loaded"))
    worker.failed.connect(lambda m: results.append(m))

    worker.load()

    assert results == ["database is locked"]


def test_worker_reports_unexpected_errors(qapp, tmp_path, monkeypatch):
    """Ninguna excepción escapa del worker: también llega por ``failed``."""

    def fake_load_media_library_phases(
        path, meta, *, should_continue=None, on_first_phase=None
    ):
        raise ValueError("boom")

    monkeypatch.setattr(app_module, "load_media_library_phases", fake_load_media_library_phases)
    worker = app_module.MediaLibraryLoadWorker(tmp_path, tmp_path)
    results: list = []
    worker.loaded.connect(lambda *a: results.append("loaded"))
    worker.failed.connect(lambda m: results.append(m))

    worker.load()

    assert results
    assert results[0].startswith("Fallo inesperado al cargar el catálogo:")
    assert "boom" in results[0]


def test_worker_emits_two_phases_in_order(qapp, tmp_path, monkeypatch):
    """A.3: ``loaded`` (fase 1) antes que ``media_library_complete`` (fase 2).

    El worker se bloquea a propósito entre ambas entregas para comprobar
    que el hilo sigue vivo al recibir la fase 1 y que solo se detiene al
    terminar, cuando llega la única emisión final.
    """
    liberar = threading.Event()
    resto = [FIVE_PHOTOS[1]]

    def fake_load_media_library_phases(
        path, meta, *, should_continue=None, on_first_phase=None
    ):
        first = _fase_inicial(photos=FIVE_PHOTOS[:4], total=29_567, has_more=True)
        on_first_phase(first)
        liberar.wait(2.0)  # el hilo sigue vivo mientras la UI recibe la fase 1
        return app_module.MediaLibraryLoadPhases(first=first, remaining=resto)

    monkeypatch.setattr(app_module, "load_media_library_phases", fake_load_media_library_phases)
    worker = app_module.MediaLibraryLoadWorker(tmp_path, tmp_path)
    thread = QThread(qapp)
    worker.moveToThread(thread)
    senales: list = []
    worker.loaded.connect(
        lambda p, t, l, total, more, prep: (
            senales.append(("loaded", len(p), len(t), total, more)),
            senales.append(("vivo", thread.isRunning())),
            liberar.set(),
        )
    )
    worker.media_library_complete.connect(
        lambda rest, prep: senales.append(("complete", rest))
    )
    thread.started.connect(worker.load)
    worker.media_library_complete.connect(thread.quit)
    thread.start()
    assert _bombear(qapp, lambda: not thread.isRunning()), "el hilo no se detuvo"
    qapp.processEvents()

    assert senales[:2] == [
        ("loaded", 4, 1, 29_567, True),
        ("vivo", True),
    ]
    assert senales[2:] == [("complete", resto)]
    thread.wait(1000)


def test_worker_emits_prepared_data_in_order(qapp, tmp_path, monkeypatch):
    """Fase B: ambas entregas traen índice y orden calculados en el worker."""
    first_prepared = prepare_photos(FIVE_PHOTOS[:4])
    remaining = [FIVE_PHOTOS[4]]
    remaining_prepared = prepare_photos(remaining)

    def fake_load_media_library_phases(
        path, meta, *, should_continue=None, on_first_phase=None
    ):
        first = app_module.MediaLibraryFirstPhase(
            photos=FIVE_PHOTOS[:4],
            tags=[],
            media_libraries=(),
            total=5,
            has_more=True,
            prepared=first_prepared,
        )
        on_first_phase(first)
        return app_module.MediaLibraryLoadPhases(
            first=first,
            remaining=remaining,
            remaining_prepared=remaining_prepared,
        )

    monkeypatch.setattr(app_module, "load_media_library_phases", fake_load_media_library_phases)
    worker = app_module.MediaLibraryLoadWorker(tmp_path, tmp_path)
    first_seen: list = []
    complete_seen: list = []
    worker.loaded.connect(
        lambda photos, tags, media_libraries, total, has_more, prepared: first_seen.append(
            (photos, prepared)
        )
    )
    worker.media_library_complete.connect(
        lambda rest, prepared: complete_seen.append((rest, prepared))
    )

    worker.load()

    assert first_seen == [(FIVE_PHOTOS[:4], first_prepared)]
    assert complete_seen == [(remaining, remaining_prepared)]
    assert first_seen[0][1].search_index
    assert complete_seen[0][1].ordered == remaining


# ----------------------------------------------------------------------
# T2.2/T2.3 — MainWindow: ventana inmediata, carga por señal
# ----------------------------------------------------------------------
def _seed_catalog(root: Path, media_hash: str, *extra_hashes: str) -> Path:
    (root / ".foto").mkdir(parents=True, exist_ok=True)
    declared = (MediaLibrary("default", root, "fast"),)
    catalog = Catalog.open(root / ".foto" / CATALOG_FILE_NAME, declared_media_libraries=declared)
    try:
        media_library_id = catalog.insert_named_media_library(
            name="default", path=root, tier="fast", now=NOW
        )
        for indice, a_hash in enumerate((media_hash, *extra_hashes)):
            rel_path = "2024/una.jpg" if indice == 0 else f"2024/extra{indice}.jpg"
            catalog.insert_photo(a_hash, ".jpg", "JPEG", NOW)
            catalog.insert_file(
                media_library_id=media_library_id,
                rel_path=rel_path,
                media_hash=a_hash,
                size=5,
                mtime_ns=1,
                inode=1,
                device=1,
                now=NOW,
            )
        catalog.commit()
    finally:
        catalog.close()
    return root / ".foto"


def _config(root: Path) -> AppConfig:
    return AppConfig(
        config_path=root / "config.toml",
        media_libraries=(MediaLibrary("default", root, "fast"),),
        version=3,
    )


def test_macos_activation_does_not_block(qapp, monkeypatch):
    """``_activate_window`` lanza ``osascript`` una sola vez y sin esperar (R6)."""
    import os

    llamadas: list = []

    class FalsoQProcess:
        @staticmethod
        def startDetached(programa, argumentos):
            llamadas.append((programa, list(argumentos)))

    monkeypatch.setattr(app_module, "QProcess", FalsoQProcess)
    window = _ventana(qapp, FIVE_PHOTOS)
    try:
        window.show()
        app_module._activate_window(window, macos=True)

        assert len(llamadas) == 1
        programa, argumentos = llamadas[0]
        assert programa == "osascript"
        assert any(str(os.getpid()) in argumento for argumento in argumentos)
        assert window.isVisible()
    finally:
        window.close()


def test_activation_skips_osascript_off_macos(qapp, monkeypatch):
    """Fuera de macOS no se lanza ``osascript`` (R6)."""
    llamadas: list = []

    class FalsoQProcess:
        @staticmethod
        def startDetached(*argumentos):
            llamadas.append(argumentos)

    monkeypatch.setattr(app_module, "QProcess", FalsoQProcess)
    window = _ventana(qapp, FIVE_PHOTOS)
    try:
        window.show()
        tocados: list = []
        monkeypatch.setattr(window, "raise_", lambda: tocados.append("raise"))
        monkeypatch.setattr(
            window, "activateWindow", lambda: tocados.append("activate")
        )

        app_module._activate_window(window, macos=False)

        assert tocados == ["raise", "activate"]
        assert llamadas == []
    finally:
        window.close()


def test_main_window_shows_a_loading_state_and_then_the_library(qapp, tmp_path):
    """Ciclo completo: ventana vacía → señal → biblioteca con un solo catálogo.

    La ventana nace sin datos y con el estado de carga (T2.2); la
    biblioteca entra por señal del worker (T2.3) y el populate termina
    con la ventana poblada, banner sin aviso y carga terminada.
    """
    from tests.conftest import write_image

    root = tmp_path / "biblioteca"
    write_image(root / "2024" / "una.jpg", b"visibles")
    metadata = _seed_catalog(root, "sha256:" + "d" * 64)

    window = app_module.MainWindow(root, _config(root), metadata)
    try:
        assert window.photos == {}
        assert window._media_library_loading is True
        assert window._populate_active is False
        window.show()
        qapp.processEvents()
        assert window.isVisible()
        assert window.empty_label.text() == "Cargando el catálogo…"
        assert window.status._pinned == "cargando el catálogo…"

        cargada = lambda: len(window.photos) == 1 and not window._populate_active
        assert _bombear(qapp, cargada), "la carga no terminó"
        assert len(window.photos) == 1
        assert len(window.tag_catalog) == 1  # ``fav`` sembrada
        assert len(window._media_libraries) == 1
        assert window._media_library_loading is False
        assert window.empty_label.isHidden()
        assert window.status._pinned == ""
    finally:
        window.close()


def test_main_window_opens_with_the_fav_filter(qapp, tmp_path, monkeypatch):
    """Historia de usuario: la app abre con `#fav` ya aplicado.

    A.3 añade un estado intermedio: la fase 1 entrega solo la favorita con
    el aviso «cargando el resto…» y un solo ítem en la rejilla; al llegar la
    fase 2 el indicador pasa a «etiqueta: fav» sin perder el filtro.
    """
    from foto.storage.tags import toggle_favorite
    from tests.conftest import write_image

    root = tmp_path / "biblioteca"
    write_image(root / "2024" / "fav.jpg", b"favorita")
    write_image(root / "2024" / "extra1.jpg", b"normal")
    metadata = _seed_catalog(root, "sha256:" + "d" * 64, "sha256:" + "e" * 64)

    connection = connect_read_write(metadata / CATALOG_FILE_NAME)
    try:
        toggle_favorite(connection, "sha256:" + "d" * 64, now=NOW)
    finally:
        connection.close()

    compuerta = threading.Event()
    real = app_module.load_media_library_phases

    def pausada(*args, **kwargs):
        callback = kwargs.get("on_first_phase")

        def on_first(first):
            callback(first)
            compuerta.wait(2.0)

        kwargs["on_first_phase"] = on_first
        return real(*args, **kwargs)

    monkeypatch.setattr(app_module, "load_media_library_phases", pausada)
    window = app_module.MainWindow(root, _config(root), metadata)
    try:
        window.show()
        assert _bombear(
            qapp, lambda: window._has_more and len(window.photos) == 1
        ), "no llegó la fase 1"
        # Estado intermedio: una sola favorita y un solo ítem creado.
        assert len(window._grid_items) == 1
        assert "cargando el resto" in window.status._pinned
        assert window._media_library_loading is True

        compuerta.set()
        cargada = lambda: len(window.photos) == 2 and not window._populate_active
        assert _bombear(qapp, cargada), "la carga no terminó"
        assert window._filter_expr == parse_filter("#fav")
        assert window.status._pinned == "filtro: #fav"
        favorita = next(p for p in window.photos.values() if p.favorite)
        assert window._visible_keys_cache == [favorita.key]
        assert len(window._grid_items) == 2
    finally:
        compuerta.set()
        window.close()


def test_main_window_reports_a_missing_catalog_after_the_show(
    qapp, tmp_path, monkeypatch
):
    """Sin catálogo: mismo guard y cierre con código 1, ahora tras el show."""
    root = tmp_path / "vacia"
    metadata = root / ".foto"
    metadata.mkdir(parents=True)

    avisos: list = []
    salidas: list = []
    monkeypatch.setattr(
        app_module.QMessageBox, "critical", lambda *a, **k: avisos.append(a)
    )
    monkeypatch.setattr(
        app_module.QApplication, "exit", lambda code=0: salidas.append(code)
    )

    window = app_module.MainWindow(root, _config(root), metadata)
    try:
        window.show()
        assert window.isVisible()  # el estado de carga llegó a verse
        qapp.processEvents()

        assert _bombear(qapp, lambda: bool(salidas)), "no llegó el fallo"
        assert len(avisos) == 1
        assert "foto-index" in avisos[0][2]
        assert salidas == [1]
        assert window._media_library_loading is False
    finally:
        window.close()


def test_worker_thread_stops_after_success(qapp, tmp_path):
    """El hilo de carga termina al entregar ``loaded`` (A2)."""
    from tests.conftest import write_image

    root = tmp_path / "biblioteca"
    write_image(root / "2024" / "una.jpg", b"visibles")
    metadata = _seed_catalog(root, "sha256:" + "d" * 64)

    window = app_module.MainWindow(root, _config(root), metadata)
    try:
        window.show()
        qapp.processEvents()
        assert _bombear(
            qapp,
            lambda: len(window.photos) == 1
            and not window._loader_thread.isRunning(),
        ), "el hilo de carga siguió vivo tras el éxito"
    finally:
        window.close()


def test_worker_thread_stops_after_failure(qapp, tmp_path, monkeypatch):
    """Y también termina cuando la carga falla (A2)."""
    root = tmp_path / "biblioteca"
    metadata = root / ".foto"
    metadata.mkdir(parents=True)

    def failing_load_media_library_phases(
        path, meta, *, should_continue=None, on_first_phase=None
    ):
        raise RuntimeError("boom")

    monkeypatch.setattr(
        app_module, "load_media_library_phases", failing_load_media_library_phases
    )
    avisos: list = []
    salidas: list = []
    monkeypatch.setattr(
        app_module.QMessageBox, "critical", lambda *a, **k: avisos.append(a)
    )
    monkeypatch.setattr(
        app_module.QApplication, "exit", lambda code=0: salidas.append(code)
    )

    window = app_module.MainWindow(root, _config(root), metadata)
    try:
        window.show()
        qapp.processEvents()
        assert _bombear(qapp, lambda: bool(salidas)), "no llegó el fallo"
        assert avisos
        assert not window._loader_thread.isRunning()
    finally:
        window.close()


def test_main_window_close_mid_load_cancels_cleanly(qapp, tmp_path, monkeypatch):
    """Cerrar la ventana durante la carga: worker parado y salida limpia."""
    from tests.conftest import write_image

    root = tmp_path / "biblioteca"
    write_image(root / "2024" / "una.jpg", b"visibles")
    metadata = _seed_catalog(root, "sha256:" + "d" * 64)

    def slow_load_media_library_phases(
        path, meta, *, should_continue=None, on_first_phase=None
    ):
        time.sleep(0.05)  # carga «en marcha» cuando la ventana se cierra
        if should_continue is not None and not should_continue():
            raise MediaLibraryLoadCancelled
        return _fases_vacias()

    monkeypatch.setattr(app_module, "load_media_library_phases", slow_load_media_library_phases)
    window = app_module.MainWindow(root, _config(root), metadata)
    window.show()
    qapp.processEvents()

    window.close()
    qapp.processEvents()

    assert window._load_cancelled is True
    assert window._loader._cancelled is True
    assert not window._loader_thread.isRunning()


def test_quit_mid_load_cancels_the_worker_about_to_quit(
    qapp, tmp_path, monkeypatch
):
    """Regresión Ctrl+q/``:q``: la salida por ``aboutToQuit`` para el worker.

    ``QApplication.quit()`` sale del ``exec()`` sin pasar por el
    ``closeEvent`` de la ventana; sin el gancho de ``aboutToQuit`` el
    ``QThread`` moría en plena carga («Destroyed while thread is still
    running»).
    """
    from tests.conftest import write_image

    root = tmp_path / "biblioteca"
    write_image(root / "2024" / "una.jpg", b"visibles")
    metadata = _seed_catalog(root, "sha256:" + "d" * 64)

    def slow_load_media_library_phases(
        path, meta, *, should_continue=None, on_first_phase=None
    ):
        time.sleep(0.2)  # sigue en carga cuando llegue el ``quit``
        if should_continue is not None and not should_continue():
            raise MediaLibraryLoadCancelled
        return _fases_vacias()

    monkeypatch.setattr(app_module, "load_media_library_phases", slow_load_media_library_phases)
    window = app_module.MainWindow(root, _config(root), metadata)
    window.show()
    qapp.processEvents()
    assert window._loader_thread.isRunning()

    QTimer.singleShot(50, qapp.quit)
    qapp.exec()

    assert window._load_cancelled is True
    assert not window._loader_thread.isRunning()


def test_quit_shuts_the_thumbnail_service_down_about_to_quit(
    qapp, tmp_path, monkeypatch
):
    """Regresión Ctrl+q con miniaturas en vuelo (T2.10).

    ``quit()`` salía del ``exec()`` sin pasar por el ``closeEvent``, que
    era el único sitio donde se apagaba el servicio de miniaturas: al
    salir mientras se generaban, las tareas en vuelo emitían hacia
    objetos ya destruidos («RuntimeError: Signal source has been
    deleted»). El apagado de fondo cubre ahora el servicio y espera a las
    tareas activas antes de que muera nada.
    """
    from tests.conftest import write_image

    root = tmp_path / "biblioteca"
    ruta = write_image(root / "2024" / "una.jpg", b"visibles")
    metadata = _seed_catalog(root, "sha256:" + "d" * 64)

    en_curso = threading.Event()

    def lenta(path, target, *, media_hash=None, cache=None):
        en_curso.set()
        time.sleep(0.1)  # la tarea sigue en vuelo cuando llegue el ``quit``
        return QImage(QSize(4, 4), QImage.Format.Format_RGB32)

    monkeypatch.setattr("foto.ui.thumbnails.load_thumbnail", lenta)
    window = app_module.MainWindow(root, _config(root), metadata)
    window.show()
    assert _bombear(
        qapp, lambda: len(window.photos) == 1 and not window._populate_active
    )
    photo = next(iter(window.photos.values()))
    servicio = window._thumbnail_service
    servicio.load_visible([(photo.key, ruta, photo.media_hash)])
    assert en_curso.wait(5)

    QTimer.singleShot(0, qapp.quit)
    qapp.exec()

    # El apagado pasó por ``aboutToQuit`` con la tarea en vuelo: generación
    # avanzada y pool drenado; nada queda emitiendo hacia objetos muertos.
    assert window._load_cancelled is True
    assert servicio._generation >= 1
    assert servicio._pool.activeThreadCount() == 0


# ----------------------------------------------------------------------
# T2.10 — emitir hacia un objeto de señales ya destruido no rompe
# ----------------------------------------------------------------------
def test_thumbnail_task_discards_the_result_when_the_source_is_gone(
    qapp, tmp_path
):
    """Una miniatura que supera la espera del apagado no lanza al emitir.

    El objeto de señales (sin padre) puede destruirse mientras la tarea
    sigue decodificando; el resultado es descartable y ``run()`` debe
    acabar sin excepción («Signal source has been deleted»).
    """
    imagen = QImage(QSize(8, 8), QImage.Format.Format_RGB32)
    imagen.fill(Qt.red)
    ruta = tmp_path / "una.jpg"
    assert imagen.save(str(ruta))

    task = ThumbnailTask(0, "clave", ruta, QSize(THUMB_W, THUMB_H))
    task.signals.deleteLater()
    qapp.processEvents()

    task.run()  # no debe lanzar


def test_image_task_discards_the_result_when_the_source_is_gone(qapp, tmp_path):
    """Lo mismo para la decodificación del original en el visor."""
    imagen = QImage(QSize(8, 8), QImage.Format.Format_RGB32)
    imagen.fill(Qt.blue)
    ruta = tmp_path / "una.png"
    assert imagen.save(str(ruta))

    task = ImageLoadTask("clave", ruta)
    task.signals.deleteLater()
    qapp.processEvents()

    task.run()  # no debe lanzar


# ----------------------------------------------------------------------
# T2.3 — el banner de bibliotecas se recompongo con ``set_media_library``
# ----------------------------------------------------------------------
def test_set_media_library_rebuilds_the_unavailable_libraries_banner(qapp):
    """Ubicación no disponible en la señal: banner y panel al entrar los datos."""
    window = _ventana(qapp, [])
    try:
        assert window._banner_text is None
        assert window.banner.isHidden()

        fantasma = make_media_item(
            "fantasma.jpg",
            "2024-05-01 08:00",
            canonical_library="usb",
            available=False,
        )
        status = MediaLibraryStatus(
            name="usb",
            tier="archive",
            path=Path("/Volumes/FotoVault"),
            state="active",
            available=False,
            photo_count=1,
        )
        window.set_media_library([fantasma], media_libraries=(status,))

        assert "usb" in window._banner_text
        assert "fantasma" not in window._banner_text
        assert "1 medio no visible" in window._banner_text
        assert not window.banner.isHidden()
        assert len(window._media_libraries) == 1
    finally:
        window.close()


def test_set_library_clears_the_banner_when_everything_is_available(qapp):
    """Todo a mano: sin banner (el estado de carga no dejaba ninguno)."""
    window = _ventana(qapp, [])
    try:
        status = MediaLibraryStatus(
            name="default",
            tier="fast",
            path=Path("/biblioteca"),
            state="active",
            available=True,
            photo_count=1,
        )
        window.set_media_library([FIVE_PHOTOS[0]], media_libraries=(status,))

        assert window._banner_text is None
        assert window.banner.isHidden()
        assert window._visible_count() == 1
    finally:
        window.close()


def test_set_library_applies_the_initial_sql_filter(qapp):
    """El filtro inicial rige el populate: las que no cumplen nacen ocultas.

    La app real abre con `#fav` (historia de usuario); la vía es la misma
    del filtro vivo a medio populate (A3), solo que entra antes del primer
    lote. El conjunto de claves viene del resultado de la consulta SQL.
    """
    fav = MediaTag(name="fav", kind="system", status="confirmed", source="manual")
    favorita = make_media_item("fav.jpg", "2024-05-01 08:00", tags=(fav,))
    window = _ventana(qapp, [])
    try:
        window.set_media_library(
            [favorita, *FIVE_PHOTOS],
            initial_filter=parse_filter("#fav"),
            filter_keys=frozenset({favorita.key}),
            filter_input="#fav",
        )

        assert window._filter_expr == parse_filter("#fav")
        assert window.status._pinned == "filtro: #fav"
        assert window._visible_keys_cache == [favorita.key]
        # La biblioteca completa está en la rejilla: las demás, ocultas.
        assert len(window._grid_items) == 6
    finally:
        window.close()


# ----------------------------------------------------------------------
# Guardas de la conexión RW del visor durante el arranque progresivo
# ----------------------------------------------------------------------
def test_main_window_keeps_its_own_rw_connection(qapp, tmp_path):
    """La conexión RW de favoritos sigue en el hilo de UI y la ventana la cierra."""
    from tests.conftest import write_image

    root = tmp_path / "biblioteca"
    write_image(root / "2024" / "una.jpg", b"visibles")
    metadata = _seed_catalog(root, "sha256:" + "d" * 64)

    window = app_module.MainWindow(root, _config(root), metadata)
    try:
        assert _bombear(qapp, lambda: len(window.photos) == 1)
        assert window.tag_connection is not None
    finally:
        window.close()
        assert window.tag_connection is None

    # La escritura de favoritos sigue funcionando tras la carga progresiva:
    # es la misma conexión del ADR 0006, abierta desde el arranque.
    connection = connect_read_write(metadata / CATALOG_FILE_NAME)
    try:
        from foto.storage.tags import toggle_favorite

        toggle_favorite(connection, "sha256:" + "d" * 64, now=NOW)
    except CatalogError as exc:  # pragma: no cover - solo ante esquema inesperado
        pytest.fail(f"la conexión RW dejó de funcionar: {exc}")
    finally:
        connection.close()


# ----------------------------------------------------------------------
# Fase C — ocupación real: token ``catalog`` y agregación D8
# ----------------------------------------------------------------------
def test_activity_starts_on_first_begin_and_stops_on_success(qapp, tmp_path, monkeypatch):
    """Nada más construirla la ventana tiene solo ``catalog``; el éxito lo cierra."""
    from tests.conftest import write_image

    root = tmp_path / "biblioteca"
    write_image(root / "2024" / "una.jpg", b"visibles")
    metadata = _seed_catalog(root, "sha256:" + "d" * 64)
    # Aísla el token del catálogo del temporizador de miniaturas.
    monkeypatch.setattr(
        app_module.MainWindow, "_schedule_visible_thumbnails", lambda self: None
    )

    window = app_module.MainWindow(root, _config(root), metadata)
    try:
        assert window.activity.active == frozenset({"catalog"})
        assert window.activity.transition_count == 1
        timer = window.status.activity.findChild(QTimer)
        assert timer is not None and timer.isActive()

        assert _bombear(qapp, lambda: not window.activity.active), "el token no se liberó"
        assert window.activity.active == frozenset()
        assert window.activity.transition_count == 2
        assert not timer.isActive()
    finally:
        window.close()


def test_activity_stops_on_failure(qapp, tmp_path, monkeypatch):
    """El fallo del worker añade exactamente una bajada, sin transición extra."""
    root = tmp_path / "biblioteca"
    metadata = root / ".foto"
    metadata.mkdir(parents=True)

    def falla(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(app_module, "load_media_library_phases", falla)
    monkeypatch.setattr(app_module.QMessageBox, "critical", lambda *a, **k: None)
    salidas: list[int] = []
    monkeypatch.setattr(
        app_module.QApplication, "exit", lambda code=0: salidas.append(code)
    )
    monkeypatch.setattr(
        app_module.MainWindow, "_schedule_visible_thumbnails", lambda self: None
    )

    window = app_module.MainWindow(root, _config(root), metadata)
    try:
        assert window.activity.active == frozenset({"catalog"})
        inicial = window.activity.transition_count
        assert _bombear(qapp, lambda: bool(salidas)), "no llegó el fallo"
        assert window.activity.active == frozenset()
        assert window.activity.transition_count == inicial + 1
    finally:
        window.close()


def test_activity_stops_on_cancel_and_shutdown(qapp, tmp_path, monkeypatch):
    """Cancelar y salir vacían el token sin duplicar bajadas (idempotencia)."""
    from tests.conftest import write_image

    root = tmp_path / "biblioteca"
    write_image(root / "2024" / "una.jpg", b"visibles")
    metadata = _seed_catalog(root, "sha256:" + "d" * 64)
    entrado = threading.Event()
    liberar = threading.Event()
    terminado = threading.Event()
    timeout = 5.0  # seguro de fallo del test, no sincronización ni espera fija

    def bloqueada(*args, **kwargs):
        entrado.set()
        liberar.wait(timeout)
        terminado.set()
        raise MediaLibraryLoadCancelled

    monkeypatch.setattr(app_module, "load_media_library_phases", bloqueada)
    monkeypatch.setattr(
        app_module.MainWindow, "_schedule_visible_thumbnails", lambda self: None
    )

    # No se emite ``aboutToQuit`` aquí: en la suite completa hay ventanas de
    # otros tests conectadas y la señal global toca objetos Qt ya destruidos
    # (T2.9, ver ``test_quit_and_close_cancel_both_phases``). La conexión real
    # está cubierta por ``test_quit_mid_load_cancels_the_worker_about_to_quit``.
    window = app_module.MainWindow(root, _config(root), metadata)
    try:
        assert entrado.wait(timeout), "el worker simulado no entró en 5 s"
        assert entrado.is_set()
        qapp.processEvents()
        assert window.activity.active == frozenset({"catalog"})
        inicial = window.activity.transition_count
        # Liberar antes del apagado: ``_shutdown_background_work`` espera al
        # hilo con ``wait(10_000)`` (Fase D) y aquí no debe bloquear.
        liberar.set()
        assert terminado.wait(timeout), "el worker simulado no salió en 5 s"
        # Mismo handler que invocan ``closeEvent`` y ``aboutToQuit``.
        window._shutdown_background_work()
        assert window.activity.active == frozenset()
        assert window.activity.transition_count == inicial + 1
        # Idempotencia: repetir el apagado no emite nada más.
        window._shutdown_background_work()
        assert window.activity.active == frozenset()
        assert window.activity.transition_count == inicial + 1
    finally:
        liberar.set()
        window.close()
        qapp.processEvents()


def test_populate_replacement_does_not_blink(qapp, progresivo):
    """Sustituir un populate por otro no intercala un ``False`` (end_token=False)."""
    tracker = ActivityTracker()
    window = MediaWindow(
        [],
        activity=tracker,
        title="test",
        initial_panel_visible=False,
        grid_row=True,
    )
    eventos: list[bool] = []
    tracker.busy_changed.connect(eventos.append)
    try:
        window.set_photos(FIVE_PHOTOS[:3])
        assert window._populate_active
        assert tracker.active == frozenset({"populate"})
        assert eventos == [True]
        antes = tracker.transition_count

        window.set_photos(FIVE_PHOTOS[2:])
        assert window._populate_active
        assert tracker.active == frozenset({"populate"})
        assert tracker.transition_count == antes
        assert eventos == [True], "apareció un apagado espurio al reemplazar"

        assert _bombear(qapp, lambda: not window._populate_active)
        assert tracker.active == frozenset()
        assert eventos == [True, False]
    finally:
        window.close()


def test_thumbnails_busy_is_aggregated_per_generation(qapp, tmp_path, monkeypatch):
    """Cientos de miniaturas producen ``[True, False]``, no una subida por tarea."""
    from tests.conftest import write_image

    ruta = write_image(tmp_path / "una.jpg", b"visibles")
    monkeypatch.setattr(
        "foto.ui.thumbnails.load_thumbnail",
        lambda path, target, **kwargs: QImage(QSize(2, 2), QImage.Format.Format_RGB32),
    )
    servicio = ThumbnailService(QSize(THUMB_W, THUMB_H))
    eventos: list[bool] = []
    servicio.busy.connect(eventos.append)
    items = [(f"clave-{indice}", ruta, None) for indice in range(300)]
    try:
        servicio.load_visible(items)
        assert eventos == [True]
        assert _bombear(qapp, lambda: eventos == [True, False]), (
            f"agregación rota: {eventos}"
        )
        assert len(eventos) == 2

        # Una generación cancelada emite a lo sumo un ``False`` más.
        servicio.load_visible(items)
        assert eventos == [True, False, True]
        servicio.cancel_all()
        assert eventos == [True, False, True, False]
    finally:
        servicio.shutdown()


def test_viewer_token_is_aggregated_and_ignores_cache(qapp, tmp_path, monkeypatch):
    """Dos decodificaciones en vuelo comparten ``viewer``; la caché no lo abre."""
    foto_a = make_media_item("a.jpg", "2024-05-01 08:00", path=tmp_path / "a.jpg")
    foto_b = make_media_item("b.jpg", "2024-05-02 08:00", path=tmp_path / "b.jpg")
    foto_c = make_media_item("c.jpg", "2024-05-03 08:00", path=tmp_path / "c.jpg")
    creadas: list = []
    original = window_module.ImageLoadTask

    def falsa(key, path):
        tarea = original(key, path)
        creadas.append(tarea)
        return tarea

    monkeypatch.setattr(window_module, "ImageLoadTask", falsa)
    monkeypatch.setattr(original, "run", lambda self: None)

    tracker = ActivityTracker()
    window = MediaWindow(
        [],
        activity=tracker,
        title="test",
        initial_panel_visible=False,
        grid_row=True,
    )
    eventos: list[bool] = []
    tracker.busy_changed.connect(eventos.append)
    window.photos = {foto.key: foto for foto in (foto_a, foto_b, foto_c)}
    imagen = QImage(QSize(2, 2), QImage.Format.Format_RGB32)
    try:
        window._ensure_image_loaded(foto_a)
        window._ensure_image_loaded(foto_b)
        assert tracker.active == frozenset({"viewer"})
        assert tracker.transition_count == 1

        creadas[0].signals.loaded.emit(foto_a.key, imagen)
        assert tracker.active == frozenset({"viewer"})
        assert tracker.transition_count == 1

        creadas[1].signals.loaded.emit(foto_b.key, imagen)
        assert tracker.active == frozenset()
        assert tracker.transition_count == 2
        assert eventos == [True, False]

        # Acierto de caché: no hay trabajo que informar.
        window._ensure_image_loaded(foto_a)
        assert tracker.active == frozenset()
        assert tracker.transition_count == 2

        # Una decodificación tardía tras el apagado no reabre el token.
        window.shutdown_background_work()
        window._ensure_image_loaded(foto_c)
        assert tracker.active == frozenset()
        assert tracker.transition_count == 2
    finally:
        window.close()
