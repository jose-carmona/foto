"""Tolerancia en la ventana (T4.2, T4.3, T4.4; ADR 0010, Decisión 6 y 7).

Banner de bibliotecas no disponibles, panel ``:libraries``, visor bloqueado
para las fotos fantasma y favoritos/etiquetas offline. El nivel de carga
(sin Qt) está en ``tests/test_ui_tolerancia.py``.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from PySide6.QtWidgets import QToolButton

from foto.core.filter_query import parse_filter
from foto.core.hashing import hash_bytes
from foto.storage.catalog import Catalog
from foto.storage.config import AppConfig, MediaLibrary
from foto.storage.tags import connect_read_write, toggle_favorite
from foto.ui import app as app_module
from foto.ui.app import load_libraries, load_photos, load_tags
from foto.ui.window import MediaWindow
from tests.conftest import write_image

NOW = "2026-11-18T09:00:00+00:00"
SSD_DATA = b"ssd-una"
USB_DATA = b"usb-tres"


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


@pytest.fixture()
def media_library(tmp_path) -> Path:
    """Dos discos (SSD + USB «desmontado») con metainformación externa.

    Devuelve la raíz del SSD; el directorio de metainformación vive en
    ``tmp_path/foto-meta`` y el USB ya está fuera (renombrado).
    """
    ssd = tmp_path / "ssd"
    usb = tmp_path / "usb"
    write_image(ssd / "2024" / "una.jpg", SSD_DATA)
    write_image(usb / "archivos" / "tres.jpg", USB_DATA)
    metadata = tmp_path / "foto-meta"
    metadata.mkdir()
    declared = (
        MediaLibrary("ssd", ssd, "fast"),
        MediaLibrary("usb", usb, "archive"),
    )
    catalog = Catalog.open(metadata / "catalog.sqlite", declared_media_libraries=declared)
    try:
        ids = {
            media_library.name: catalog.insert_named_media_library(
                name=media_library.name,
                path=media_library.path,
                tier=media_library.tier,
                now=NOW,
            )
            for media_library in declared
        }
        for media_library_name, rel_path, data in (
            ("ssd", "2024/una.jpg", SSD_DATA),
            ("usb", "archivos/tres.jpg", USB_DATA),
        ):
            media_hash = f"sha256:{hash_bytes(data)}"
            catalog.insert_photo(media_hash, ".jpg", "JPEG", NOW)
            catalog.insert_file(
                media_library_id=ids[media_library_name],
                rel_path=rel_path,
                media_hash=media_hash,
                size=len(data),
                mtime_ns=1,
                inode=1,
                device=1,
                now=NOW,
            )
        catalog.commit()
    finally:
        catalog.close()
    connection = connect_read_write(metadata / "catalog.sqlite")
    try:
        toggle_favorite(connection, f"sha256:{hash_bytes(USB_DATA)}", now=NOW)
    finally:
        connection.close()
    usb.rename(usb.with_name("desmontado"))
    return tmp_path


def _window(qapp, media_library) -> MediaWindow:
    ssd = media_library / "ssd"
    metadata = media_library / "foto-meta"
    return MediaWindow(
        load_photos(ssd, metadata),
        tag_connection=connect_read_write(metadata / "catalog.sqlite"),
        tag_catalog=load_tags(ssd, metadata),
        media_libraries=load_libraries(metadata),
    )


def _photo_by_name(window: MediaWindow, name: str):
    for photo in window.photos.values():
        if photo.name == name:
            return photo
    raise AssertionError(name)


def _select(window: MediaWindow, name: str) -> None:
    window._select_key(_photo_by_name(window, name).key)


# ----------------------------------------------------------------------
# T4.2 — banner de estado y panel de bibliotecas
# ----------------------------------------------------------------------
def test_banner_lists_the_unavailable_library_and_opens_the_panel(qapp, media_library):
    window = _window(qapp, media_library)
    window.show()

    assert window.banner.isVisible()
    text = window.banner.text()
    assert "Biblioteca «usb» no disponible" in text
    assert "1 medio no visible" in text

    # El banner abre el panel (clic); el comando ``:libraries`` es la vía de
    # teclado y se comprueba en el test siguiente.
    window.banner.opened.emit()
    assert window.libraries_overlay.isVisible()

    window._dispatch("escape")
    assert not window.libraries_overlay.isVisible()
    window.close()


def test_banner_is_hidden_when_every_library_is_available(qapp, media_library):
    ssd = media_library / "ssd"
    metadata = media_library / "foto-meta"
    # Vuelve a montar el USB: las dos ubicaciones quedan disponibles.
    (media_library / "desmontado").rename(media_library / "usb")
    media_libraries = load_libraries(metadata)
    assert all(media_library.available for media_library in media_libraries)

    window = MediaWindow(
        load_photos(ssd, metadata),
        media_libraries=media_libraries,
    )
    window.show()

    assert not window.banner.isVisible()
    window.close()


def test_banner_has_no_mouse_only_actions_and_keeps_the_adr_text(qapp, media_library):
    window = _window(qapp, media_library)
    window.show()

    # La app es teclado primero: sin botones que exijan el ratón para
    # revisar o cerrar; ``:libraries`` abre el panel y Esc cierra el aviso.
    buttons = [
        button
        for button in window.banner.findChildren(QToolButton)
        if button.isVisible()
    ]
    assert [button.text() for button in buttons] == ["✕"]    # El texto completo del ADR queda disponible (tooltip, accesibilidad,
    # pruebas) aunque la tarjeta muestre el titular y el detalle por partes.
    text = window.banner.text()
    assert "Biblioteca «usb» no disponible" in text
    assert "1 medio no visible" in text
    assert window.banner.accessibleDescription() == text
    window.close()


def test_escape_dismisses_the_banner(qapp, media_library):
    window = _window(qapp, media_library)
    window.show()

    assert window.banner.isVisible()
    window._dispatch("escape")
    assert window.banner.is_dismissed()
    assert not window.banner.isVisible()
    window.close()


def test_banner_auto_hides_after_30_seconds(qapp, media_library):
    window = _window(qapp, media_library)
    window.show()

    # El autocierre usa el temporizador interno: lo disparamos directamente
    # (30 s reales no caben en una prueba).
    window.banner._autohide.timeout.emit()
    assert window.banner.is_dismissed()
    assert not window.banner.isVisible()
    window.close()


def test_close_button_dismisses_the_banner(qapp, media_library):
    window = _window(qapp, media_library)
    window.show()

    window.banner.close_button.clicked.emit()
    assert window.banner.is_dismissed()
    assert not window.banner.isVisible()
    window.close()


def test_dismissed_banner_does_not_reappear_after_a_filter_reload(
    qapp, media_library, monkeypatch
):
    """Un `:filter` no resucita el aviso ya cerrado (ni lo deja colgado)."""
    ssd = media_library / "ssd"
    metadata = media_library / "foto-meta"
    # Sin worker de arranque: entregamos los datos como lo haría la señal.
    monkeypatch.setattr(
        app_module.MainWindow, "_start_media_library_load", lambda *args, **kwargs: None
    )
    window = app_module.MainWindow(
        ssd,
        AppConfig(
            config_path=media_library / "config.toml",
            media_libraries=(MediaLibrary("default", ssd, "fast"),),
            version=3,
        ),
        metadata,
    )
    try:
        window.show()
        photos = load_photos(ssd, metadata)
        tags = load_tags(ssd, metadata)
        media_libraries = load_libraries(metadata)
        app_module.MainWindow._on_media_library_loaded(
            window, photos, tags, media_libraries, len(photos), False
        )
        assert window.banner.isVisible()
        assert "usb" in window._banner_text

        window._dispatch("escape")
        assert window.banner.is_dismissed()
        assert not window.banner.isVisible()

        # La recarga por filtro entrega de nuevo las ubicaciones ausentes al
        # mismo recorrido del banner; el aviso debe seguir cerrado.
        window._filter_pending = True
        window._filter_generation = window._filter_expected_generation = 1
        window._filter_pending_expr = parse_filter("#fav")
        window._filter_pending_input = "#fav"
        app_module.MainWindow._on_filter_loaded(
            window, photos, tags, media_libraries, len(photos), False
        )

        assert window._banner_text and "usb" in window._banner_text
        assert window.banner.is_dismissed()
        assert not window.banner.isVisible()
        assert not window.banner._autohide.isActive()
        # El estado sigue consultable por teclado.
        window._toggle_libraries()
        assert window.libraries_overlay.isVisible()
        assert "usb" in window.libraries_overlay.body.toPlainText()
    finally:
        window.close()


def test_ghost_cells_carry_the_unavailable_role(qapp, media_library):
    from PySide6.QtCore import Qt

    from foto.ui.grid import UNAVAILABLE_ROLE

    window = _window(qapp, media_library)
    window.show()

    ghosts = [photo for photo in window.photos.values() if not photo.available]
    available = [photo for photo in window.photos.values() if photo.available]
    assert ghosts and available
    for photo in ghosts:
        item = window._grid_items[photo.key]
        assert item.data(UNAVAILABLE_ROLE) is True
        assert "no disponible" in str(item.data(Qt.AccessibleTextRole))
    for photo in available:
        item = window._grid_items[photo.key]
        assert item.data(UNAVAILABLE_ROLE) is False
    window.close()


def test_libraries_command_toggles_the_panel(qapp, media_library):
    window = _window(qapp, media_library)
    window.show()

    window._run_command("libraries")
    assert window.libraries_overlay.isVisible()
    html = window.libraries_overlay.body.toHtml()
    assert "ssd" in html and "usb" in html
    assert "no disponible" in html

    window._dispatch("escape")
    assert not window.libraries_overlay.isVisible()
    window.close()


def test_help_opens_over_libraries(qapp, media_library):
    """Con ubicaciones abierto, ``?`` lo cierra y abre la ayuda (A4)."""
    window = _window(qapp, media_library)
    window.show()
    try:
        window._run_command("libraries")
        assert window.libraries_overlay.isVisible()

        window._dispatch("help")

        assert window.help_overlay.isVisible()
        assert not window.libraries_overlay.isVisible()
    finally:
        window.close()


def test_escape_closes_libraries_without_opening_help(qapp, media_library):
    """Esc solo cierra bibliotecas: no abre la ayuda por accidente (A4)."""
    window = _window(qapp, media_library)
    window.show()
    try:
        window._run_command("libraries")
        assert window.libraries_overlay.isVisible()

        window._dispatch("escape")

        assert not window.libraries_overlay.isVisible()
        assert not window.help_overlay.isVisible()
    finally:
        window.close()


# ----------------------------------------------------------------------
# T4.3 — placeholders fantasma: visor desactivado con mensaje claro
# ----------------------------------------------------------------------
def test_ghost_photo_cannot_open_the_viewer(qapp, media_library):
    window = _window(qapp, media_library)
    window.show()
    _select(window, "tres.jpg")
    assert window._current_photo().available is False

    window._open_viewer()

    assert not window._viewer_visible
    assert "no está disponible" in window.status.message_label.text()
    assert "usb" in window.status.message_label.text()

    # Y en la ficha del panel: la fila «Disponibilidad» del catálogo.
    from PySide6.QtWidgets import QLabel

    texts = [label.text() for label in window.panel.findChildren(QLabel)]
    assert any("no disponible" in text for text in texts)
    window.close()


def test_moving_the_cursor_to_a_ghost_closes_the_viewer(qapp, media_library):
    window = _window(qapp, media_library)
    window.show()
    _select(window, "una.jpg")
    window._open_viewer()
    assert window._viewer_visible

    _select(window, "tres.jpg")

    assert not window._viewer_visible
    assert "no está disponible" in window.status.message_label.text()
    window.close()


# ----------------------------------------------------------------------
# T4.4 — favoritas y etiquetas offline (todo son metadatos, ADR 0006)
# ----------------------------------------------------------------------
def test_favorite_persists_while_the_volume_is_unmounted(qapp, media_library):
    window = _window(qapp, media_library)
    window.show()
    _select(window, "tres.jpg")
    assert window._current_photo().favorite is True

    # `f` por la vía real del dispatcher: la rejilla emite «favorite».
    window._dispatch("favorite")
    assert window._current_photo().favorite is False

    reloaded = {
        photo.name: photo
        for photo in load_photos(media_library / "ssd", media_library / "foto-meta")
    }
    assert reloaded["tres.jpg"].favorite is False

    window._dispatch("favorite")
    reloaded = {
        photo.name: photo
        for photo in load_photos(media_library / "ssd", media_library / "foto-meta")
    }
    assert reloaded["tres.jpg"].favorite is True
    window.close()


def test_sql_filter_includes_ghost_photos(qapp, media_library):
    """El resultado SQL incluye fotos fantasma: el filtro no depende del disco."""
    window = _window(qapp, media_library)
    window.show()
    favorita = next(photo for photo in window.photos.values() if photo.favorite)

    window.set_photos(
        list(window.photos.values()),
        filter_expr=parse_filter("#fav"),
        filter_keys=frozenset({favorita.key}),
        filter_input="#fav",
    )

    visible = {window.photos[key].name for key in window._visible_keys_cache}
    assert visible == {"tres.jpg"}
    window.close()
