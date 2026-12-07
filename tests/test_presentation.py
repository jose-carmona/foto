"""Suite de la capa de presentación pura de la UI.

Estas pruebas ejercitan ``foto.ui.presentation`` y ``foto.ui.models`` sin
importar PySide6 ni crear ``QApplication``: la lógica de presentación —orden,
grupos, documento de búsqueda, navegación vertical, teclas de grupo y la
aritmética del token ``fg.muted``— no depende de Qt. La tabla de teclas de la
UI, ``foto.ui.keybindings``, queda cubierta en detalle por
``tests/test_keybindings.py`` y también se protege aquí como módulo puro. El
suite incluye un test guardián que impide que los módulos puros vuelvan a
importar Qt o la ventana.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from foto.ui import presentation
from foto.ui.models import MediaItem, MediaLibraryStatus, MediaTag
from foto.ui.presentation import (
    DEFAULT_SORT,
    KEY_0,
    KEY_4,
    KEY_5,
    KEY_DOLLAR,
    SORT_KEYS,
    build_search_index,
    help_section_for_context,
    is_group_end,
    is_group_start,
    library_banner_parts,
    library_banner_text,
    library_rows,
    library_state_label,
    muted_rgb,
    photo_accessible_name,
    photo_group,
    photo_location_display,
    photo_place,
    photo_place_details,
    photo_search_text,
    photo_sort_value,
    prepare_photos,
    sorted_photos,
    unavailable_libraries,
    vertical_row_target,
)


def _photo(
    name: str,
    folder: str = "2024",
    *,
    taken: str = "2024-05-01 12:34",
    camera: str = "Nikon Z 6",
    tags: tuple[MediaTag, ...] = (),
    canonical_rel_path: str | None = None,
    canonical_library: str | None = None,
    available: bool = True,
    other_libraries: tuple[str, ...] = (),
    place_country: str | None = None,
    place_country_code: str | None = None,
    place_state: str | None = None,
    place_city: str | None = None,
    place_municipality: str | None = None,
    place_display_name: str | None = None,
    place_address_json: str | None = None,
) -> MediaItem:
    return MediaItem(
        name=name,
        taken=taken,
        camera=camera,
        lens="Nikkor 35mm",
        focal="35 mm",
        aperture="f/1,8",
        shutter="1/250 s",
        iso="200",
        folder=folder,
        fmt="JPEG",
        dimensions="6000 × 4000",
        size="2 MB",
        location="",
        tags=tags,
        canonical_rel_path=(
            canonical_rel_path if canonical_rel_path is not None else f"{folder}/{name}"
        ),
        canonical_library=canonical_library,
        available=available,
        other_libraries=other_libraries,
        media_hash=f"sha256:{abs(hash(name)) % 100000:08d}",
        place_country=place_country,
        place_country_code=place_country_code,
        place_state=place_state,
        place_city=place_city,
        place_municipality=place_municipality,
        place_display_name=place_display_name,
        place_address_json=place_address_json,
    )


# ----------------------------------------------------------------------
# Navegación vertical: regresión de las filas parciales
# ----------------------------------------------------------------------
# Regresión del bug de la agrupación por fecha o cámara: las cabeceras de
# grupo cortan el flujo en filas completas y la última fila de cada grupo es
# parcial, así que el paso fijo de ``columns`` elementos desalineaba el
# movimiento arriba/abajo. El objetivo vertical se deduce de la geometría
# renderizada (``vertical_row_target``).

# Cualquier altura de línea constante vale para la geometría del movimiento;
# 263 es la de la rejilla real (THUMB_H + GRID_GAP), constante de widget que
# vive en la ventana y no se importa en esta suite sin Qt.
ROW_H = 263  # THUMB_H + GRID_GAP

# Rejilla agrupada renderizada: cuatro fotos, cabecera (no aparece como línea
# con fotos), tres fotos y dos fotos. Cada línea es (top, centros_x).
# En un viewport con sitio para 4 columnas, el paso antiguo de 4 elementos
# saltaría líneas enteras desde las filas parciales.
GROUPED_ROWS: tuple[tuple[int, tuple[int, ...]], ...] = (
    (0, (200, 600, 1000, 1400)),
    (ROW_H, (200, 600, 1000)),
    (2 * ROW_H, (200, 600)),
)


def test_k_from_a_partial_row_lands_in_the_previous_line():
    # Antes: desde la primera foto de la tercera línea (posición 7) el paso de
    # 4 elementos llevaba a la posición 3, la última de la primera línea.
    target = vertical_row_target(
        "k", GROUPED_ROWS, row_index=2, step_top=2 * ROW_H
    )

    assert target == 1


def test_j_from_a_partial_row_lands_in_the_next_line():
    target = vertical_row_target(
        "j", GROUPED_ROWS, row_index=1, step_top=2 * ROW_H
    )

    assert target == 2


def test_vertical_movement_clamps_at_the_edges():
    down = vertical_row_target("j", GROUPED_ROWS, row_index=2, step_top=2 * ROW_H)
    up = vertical_row_target("k", GROUPED_ROWS, row_index=0, step_top=2 * ROW_H)

    assert down == 2
    assert up == 0


def test_pagedown_jumps_by_viewport_height_not_by_a_fixed_count():
    # Una página (2 líneas de alto): desde la primera línea, la primera línea
    # con top >= 2·ROW_H es la tercera.
    target = vertical_row_target(
        "pagedown", GROUPED_ROWS, row_index=0, step_top=2 * ROW_H
    )

    assert target == 2


def test_half_page_moves_one_line_when_each_line_is_one_item_high():
    # Media página (1 línea): primera línea con top >= ROW_H.
    target = vertical_row_target(
        "halfdown", GROUPED_ROWS, row_index=0, step_top=ROW_H
    )

    assert target == 1


def test_pageup_returns_to_the_top_when_nothing_is_above():
    target = vertical_row_target(
        "pageup", GROUPED_ROWS, row_index=1, step_top=2 * ROW_H
    )

    assert target == 0


def test_unknown_vertical_action_is_rejected():
    with pytest.raises(ValueError):
        vertical_row_target("h", GROUPED_ROWS, row_index=0, step_top=ROW_H)


# ----------------------------------------------------------------------
# Documento de búsqueda: entradas únicas que consolidan el índice
# ----------------------------------------------------------------------
def test_search_includes_canonical_and_replicas():
    photo = _photo(
        "playa.jpg",
        "2024/costa",
        canonical_rel_path="2024/costa/playa.jpg",
        other_libraries=("2025/copia.jpg",),
    )
    document = photo_search_text(photo)

    assert "2024/costa/playa.jpg" in document
    assert "2025/copia.jpg" in document


def test_search_document_is_lowercase_normalized():
    photo = _photo("Añoño.JPG", "2024", camera="Cámara Óptica")

    document = photo_search_text(photo)

    assert document == document.casefold()
    assert "cámara óptica" in document


def test_build_search_index_matches_the_per_photo_document():
    """El índice precalculado (T1.5) no cambia el documento: lo cachea.

    Cada entrada es idéntica carácter a carácter a ``photo_search_text``;
    el mecanismo cambia (dict consultado por ``_apply_filter``), el
    contenido no.
    """
    photos = [
        _photo("playa.jpg", "2024/costa", other_libraries=("2025/copia.jpg",)),
        _photo("Añoño.JPG", "2024", camera="Cámara Óptica"),
        _photo("montana.jpg"),
    ]

    index = build_search_index(photos)

    assert index == {photo.key: photo_search_text(photo) for photo in photos}


def test_prepare_photos_matches_the_index_and_order_computed_in_the_ui():
    """Fase B: el par entregado por el worker es idéntico al recalculado.

    Tanto el diccionario de búsqueda como la lista ordenada se comparan
    carácter a carácter y en el mismo orden, con la clave de orden por
    defecto y con otra distinta.
    """
    photos = [
        _photo("playa.jpg", "2024/costa", other_libraries=("2025/copia.jpg",)),
        _photo("Añoño.JPG", "2024", camera="Cámara Óptica"),
        _photo("montana.jpg"),
    ]

    prepared = prepare_photos(photos)

    assert prepared.search_index == build_search_index(photos)
    assert prepared.ordered == sorted_photos(photos, DEFAULT_SORT)
    assert [photo.key for photo in prepared.ordered] == [
        photo.key for photo in sorted_photos(photos, DEFAULT_SORT)
    ]
    # Una clave explícita se respeta: la preparación no fija la ordenación.
    by_camera = prepare_photos(photos, key="camera")
    assert by_camera.ordered == sorted_photos(photos, "camera")
    assert by_camera.search_index == prepared.search_index


# ----------------------------------------------------------------------
# Teclas de grupo: 0 y $ sin depender de Qt
# ----------------------------------------------------------------------
def test_key_0_is_the_group_start_and_not_a_reserved_digit():
    assert is_group_start(KEY_0, False)
    assert not is_group_start(KEY_5, False)
    assert not is_group_start(KEY_0, True)


def test_dollar_is_detected_on_every_layout_variant():
    # En algunas distribuciones el ``$`` es su propia tecla sin mayúsculas; en
    # otras vive en Shift+4 (español) o Shift+5 (inglés).
    assert is_group_end(KEY_DOLLAR, False)
    assert is_group_end(KEY_4, True)
    assert is_group_end(KEY_5, True)
    assert not is_group_end(KEY_4, False)


def test_group_key_constants_match_the_ascii_qt_key_codes():
    # KEY_0, KEY_DOLLAR, KEY_4 y KEY_5 son los enteros que devuelve
    # QKeyEvent.key() para Qt::Key_0, Qt::Key_Dollar, Qt::Key_4 y Qt::Key_5;
    # coinciden con sus caracteres ASCII.
    assert KEY_0 == ord("0")
    assert KEY_DOLLAR == ord("$")
    assert KEY_4 == ord("4")
    assert KEY_5 == ord("5")


# ----------------------------------------------------------------------
# Orden y grupos
# ----------------------------------------------------------------------
def test_sorted_photos_by_date_puts_the_newest_first():
    photos = [
        _photo("antigua.jpg", taken="2023-01-01 08:00"),
        _photo("reciente.jpg", taken="2025-12-31 23:59"),
        _photo("media.jpg", taken="2024-06-15 12:00"),
    ]

    assert [photo.name for photo in sorted_photos(photos, "date")] == [
        "reciente.jpg",
        "media.jpg",
        "antigua.jpg",
    ]


def test_sorted_photos_by_camera_sorts_by_camera_name():
    photos = [
        _photo("z.jpg", camera="Sony ILCE-7RM5"),
        _photo("a.jpg", camera="Canon EOS R5"),
        _photo("f.jpg", camera="Fujifilm X100V"),
    ]

    assert [photo.name for photo in sorted_photos(photos, "camera")] == [
        "a.jpg",
        "f.jpg",
        "z.jpg",
    ]


def test_sorted_photos_put_photos_without_date_at_the_end():
    photos = [
        _photo("sin-fecha.jpg", taken=""),
        _photo("con-fecha.jpg", taken="2024-05-01 12:34"),
    ]

    assert [photo.name for photo in sorted_photos(photos, "date")] == [
        "con-fecha.jpg",
        "sin-fecha.jpg",
    ]


def test_sorted_photos_put_photos_without_camera_at_the_end():
    photos = [
        _photo("sin-camara.jpg", camera=""),
        _photo("con-camara.jpg", camera="Nikon Z 6"),
    ]

    assert [photo.name for photo in sorted_photos(photos, "camera")] == [
        "con-camara.jpg",
        "sin-camara.jpg",
    ]


def test_sorted_photos_breaks_ties_by_name_with_casefold():
    photos = [
        _photo("Beta.jpg"),
        _photo("Zeta.jpg"),
        _photo("alfa.jpg"),
    ]

    # Misma fecha: desempata el nombre plegando mayúsculas, de modo que
    # ``alfa`` va antes que ``Beta`` y ``Zeta``.
    assert [photo.name for photo in sorted_photos(photos, "date")] == [
        "alfa.jpg",
        "Beta.jpg",
        "Zeta.jpg",
    ]


def test_sorted_photos_by_camera_orders_each_group_newest_first():
    # Canon agrupa primero (alfabético); dentro del grupo, de más nueva a
    # más antigua, con la sin fecha al final del grupo.
    photos = [
        _photo("a.jpg", taken="2024-06-01 08:00", camera="Canon EOS R5"),
        _photo("b.jpg", taken="2024-05-01 08:00", camera="Nikon Z 6"),
        _photo("c.jpg", taken="2024-06-10 08:00", camera="Canon EOS R5"),
        _photo("d.jpg", taken="", camera="Canon EOS R5"),
    ]

    assert [photo.name for photo in sorted_photos(photos, "camera")] == [
        "c.jpg",
        "a.jpg",
        "d.jpg",
        "b.jpg",
    ]


def test_sorted_photos_by_location_orders_each_group_newest_first():
    # Mismo municipio, tres fechas: la primera foto del grupo es la última
    # tomada; la sin fecha cierra el grupo.
    photos = [
        _photo("uno.jpg", taken="2024-06-01 08:00", **_ARCACHON),
        _photo("dos.jpg", taken="2024-06-10 08:00", **_ARCACHON),
        _photo("tres.jpg", taken="", **_ARCACHON),
        _photo("madrid.jpg", taken="2024-01-01 08:00", place_country="España",
               place_city="Madrid"),
    ]

    assert [photo.name for photo in sorted_photos(photos, "location")] == [
        "madrid.jpg",
        "dos.jpg",
        "uno.jpg",
        "tres.jpg",
    ]


def test_photo_sort_value_flags_the_date_to_keep_empties_last():
    with_date = _photo("a.jpg", taken="2024-05-01 12:34")
    without_date = _photo("b.jpg", taken="")

    # Con reverse=True (fecha), True ordena antes: los vacíos caen al final.
    assert photo_sort_value(with_date, "date") == (True, "2024-05-01 12:34")
    assert photo_sort_value(without_date, "date") == (False, "")


def test_photo_sort_value_flags_the_camera_to_keep_empties_last():
    with_camera = _photo("a.jpg", camera="Nikon Z 6")
    without_camera = _photo("b.jpg", camera="")

    # Sin reverse (cámara), False ordena antes: los vacíos caen al final.
    assert photo_sort_value(with_camera, "camera") == (False, "nikon z 6")
    assert photo_sort_value(without_camera, "camera") == (True, "")


def test_photo_group_labels_the_month_in_spanish():
    key, label = photo_group(_photo("a.jpg", taken="2024-05-10 08:00"), "date")

    assert key == "2024-05"
    assert label == "mayo de 2024"


def test_photo_group_uses_the_camera_as_its_own_label():
    key, label = photo_group(_photo("a.jpg", camera="Fujifilm X100V"), "camera")

    assert key == "fujifilm x100v"
    assert label == "Fujifilm X100V"


def test_photo_group_reports_missing_camera_and_date_as_empty_groups():
    assert photo_group(_photo("a.jpg", camera=""), "camera") == ("", "Sin cámara")
    assert photo_group(_photo("a.jpg", taken=""), "date") == ("", "Sin fecha")


def test_photo_group_falls_back_to_the_date_when_malformed():
    key, label = photo_group(_photo("a.jpg", taken="2024-xx-01 08:00"), "date")

    assert (key, label) == ("2024-xx-01", "2024-xx-01")


def test_photo_group_falls_back_to_the_date_when_month_is_out_of_range():
    key, label = photo_group(_photo("a.jpg", taken="2024-13-01 08:00"), "date")

    assert (key, label) == ("2024-13-01", "2024-13-01")


# ----------------------------------------------------------------------
# Lugar resuelto: búsqueda, orden y grupos por ubicación (Paso 2, ADR 0005)
# ----------------------------------------------------------------------
_BARCELONA = {
    "place_country": "España",
    "place_country_code": "ES",
    "place_state": "Cataluña",
    "place_city": "Barcelona",
}

_ARCACHON = {
    # Caso real de la revisión: foto en un cromo de Arcachón, con
    # municipality, town y jerarquía completa en el address.
    "place_country": "Francia",
    "place_country_code": "FR",
    "place_state": "Nueva Aquitania",
    "place_city": "Arcachón",
    "place_municipality": "Arcachón",
    "place_display_name": "Boulevard de la Mer, Arcachón, Gironda, Francia",
    "place_address_json": json.dumps(
        {
            "road": "Boulevard de la Mer",
            "hamlet": "Ancien Sanatorium Vincent de Paul",
            "town": "Arcachón",
            "municipality": "Arcachón",
            "county": "Gironda",
            "state": "Nueva Aquitania",
            "postcode": "33120",
            "country": "Francia",
            "country_code": "fr",
        },
        ensure_ascii=False,
        sort_keys=True,
    ),
}

_CATALUNYA_ONLY = {
    "place_country": "España",
    "place_country_code": "ES",
    "place_state": "Cataluña",
}


def test_photo_place_normalizes_the_resolved_fields():
    photo = _photo("a.jpg", **_BARCELONA)

    assert photo_place(photo).display() == "Barcelona, España"


def test_photo_place_treats_empty_strings_as_missing_parts():
    photo = _photo("a.jpg", place_country="España", place_city="")

    place = photo_place(photo)

    assert place.country == "España"
    assert place.city is None
    assert place.state is None


def test_photo_location_display_prefers_the_municipality():
    photo = _photo("a.jpg", **_ARCACHON)

    assert photo_location_display(photo) == "Arcachón, Francia"


def test_photo_location_display_shows_the_available_parts():
    full = _photo("a.jpg", **_BARCELONA)
    assert photo_location_display(full) == "Barcelona, España"

    without_country = _photo("b.jpg", place_city="Altafulla")
    assert photo_location_display(without_country) == "Altafulla"

    without_place = _photo("c.jpg")
    assert photo_location_display(without_place) == ""


def test_photo_place_details_extracts_the_curated_rows_and_display_name():
    photo = _photo("a.jpg", **_ARCACHON)

    assert photo_place_details(photo) == (
        ("Calle", "Boulevard de la Mer"),
        ("Comarca", "Gironda"),
        ("Código postal", "33120"),
        ("Dirección", "Boulevard de la Mer, Arcachón, Gironda, Francia"),
    )


def test_photo_place_details_without_stored_detail_is_empty():
    photo = _photo("a.jpg", **_BARCELONA)

    assert photo_place_details(photo) == ()


def test_photo_place_details_with_corrupt_json_does_not_raise():
    photo = _photo("a.jpg", place_address_json="{no-es-json", place_display_name="X")

    assert photo_place_details(photo) == (("Dirección", "X"),)


def test_search_document_includes_the_place_parts():
    photo = _photo("playa.jpg", **_ARCACHON)

    document = photo_search_text(photo)

    assert "arcachón" in document
    assert "nueva aquitania" in document
    assert "francia" in document


def test_search_document_without_place_stays_as_before():
    document = photo_search_text(_photo("montana.jpg"))

    assert "españa" not in document


def test_sort_keys_includes_location():
    assert SORT_KEYS == ("date", "camera", "location")


def test_sorted_photos_by_location_orders_country_then_municipality():
    photos = [
        _photo("francia.jpg", place_country="Francia", place_city="París"),
        _photo("madrid.jpg", place_country="España", place_city="Madrid"),
        _photo("granada.jpg", place_country="España", place_city="Granada"),
        _photo("arcachon.jpg", **_ARCACHON),
        # España sin municipio: "" ordena antes que «barcelona» y compañía.
        _photo("euskadi.jpg", place_country="España"),
    ]

    assert [photo.name for photo in sorted_photos(photos, "location")] == [
        "euskadi.jpg",
        "granada.jpg",
        "madrid.jpg",
        "arcachon.jpg",
        "francia.jpg",
    ]


def test_sorted_photos_put_photos_without_location_at_the_end():
    # Un lugar con todo vacío y una foto con solo el código de país: la que no
    # tiene nada que mostrar queda siempre al final.
    photos = [
        _photo("sin-lugar.jpg"),
        _photo("parís.jpg", place_country="Francia", place_city="París"),
    ]

    assert [photo.name for photo in sorted_photos(photos, "location")] == [
        "parís.jpg",
        "sin-lugar.jpg",
    ]


def test_photo_sort_value_flags_the_location_to_keep_empties_last():
    with_place = _photo("a.jpg", **_ARCACHON)
    without_place = _photo("b.jpg")

    assert photo_sort_value(with_place, "location") == (
        False,
        ("francia", "arcachón"),
    )
    # Sin reversa, True ordena después: la sin lugar cae al final.
    assert photo_sort_value(without_place, "location") == (True, ("", ""))


def test_photo_location_display_uses_the_country_code_as_last_resort():
    photo = _photo("a.jpg", place_country_code="ES")

    assert photo_place(photo).display() == "ES"


def test_photo_group_location_groups_by_country_and_municipality():
    # Revisión del ADR 0005: el grupo es «country» + «municipality», con la
    # etiqueta «Municipio, País»; si no hay municipality, cae a la localidad.
    photo = _photo("a.jpg", **_ARCACHON)

    key, label = photo_group(photo, "location")

    assert label == "Arcachón, Francia"
    assert key == "francia\u001farcachón"

    without_municipality = _photo("b.jpg", **_BARCELONA)
    assert photo_group(without_municipality, "location") == (
        "españa\u001fbarcelona",
        "Barcelona, España",
    )


def test_photo_group_location_uses_the_state_when_no_locality():
    photo = _photo("a.jpg", **_CATALUNYA_ONLY)

    key, label = photo_group(photo, "location")

    assert label == "Cataluña, España"
    assert key == "españa\u001fcataluña"


def test_photo_group_location_reports_missing_place_as_its_own_group():
    assert photo_group(_photo("a.jpg"), "location") == ("", "Sin ubicación")


def test_photo_group_location_keeps_same_named_municipalities_apart():
    # Dos «Zaragoza» de países distintos no comparten grupo aunque el
    # rótulo empiece igual.
    first = _photo("a.jpg", place_country="España", place_city="Zaragoza")
    other = _photo("b.jpg", place_country="Portugal", place_city="Zaragoza")

    first_group = photo_group(first, "location")
    other_group = photo_group(other, "location")

    assert first_group[0] != other_group[0]
    assert first_group[1] == "Zaragoza, España"
    assert other_group[1] == "Zaragoza, Portugal"


# ----------------------------------------------------------------------
# Nombre accesible
# ----------------------------------------------------------------------
def test_photo_accessible_name_lists_the_file_name():
    assert photo_accessible_name(_photo("duna.jpg")) == "duna.jpg"


def test_photo_accessible_name_appends_the_favorite_state():
    fav = MediaTag(name="fav", kind="system", status="confirmed", source="manual")
    assert photo_accessible_name(_photo("duna.jpg", tags=(fav,))) == (
        "duna.jpg, favorito"
    )


# ----------------------------------------------------------------------
# Color atenuado (token fg.muted), aritmética pura
# ----------------------------------------------------------------------
def test_muted_rgb_interpolates_each_channel_on_a_light_background():
    # Fondo claro ((250 + 150) / 2 = 200 > 128): ratio 0.62.
    assert muted_rgb((10, 20, 30), (250, 200, 150)) == (101, 88, 76)


def test_muted_rgb_interpolates_each_channel_on_a_dark_background():
    # Fondo oscuro ((40 + 20) / 2 = 30): ratio 0.72.
    assert muted_rgb((240, 230, 220), (20, 30, 40)) == (178, 174, 170)


def test_muted_rgb_is_symmetric_across_channels():
    # La interpolación es canal a canal: permutar los canales de la entrada
    # permuta igual el resultado.
    assert muted_rgb((30, 20, 10), (150, 200, 250)) == tuple(
        reversed(muted_rgb((10, 20, 30), (250, 200, 150)))
    )


def test_muted_rgb_treats_a_background_of_exactly_128_as_dark():
    # (156 + 100) / 2 = 128 exacto: no supera el umbral, ratio 0.72. Sin
    # redondear, 128 > 128 es falso, igual que el lightness() de Qt.
    assert muted_rgb((0, 0, 0), (156, 100, 100)) == (44, 28, 28)


def test_muted_rgb_treats_a_background_of_128_and_a_half_as_light():
    # (157 + 100) / 2 = 128,5: fondo claro, ratio 0.62. Qt redondea 128,5 a
    # 129 y también lo trata como claro; un round() de Python (banquero)
    # dejaría 128 y lo volvería oscuro, divergiendo del render.
    assert muted_rgb((0, 0, 0), (157, 100, 100)) == (60, 38, 38)


# ----------------------------------------------------------------------
# Guardián de pureza: nada de Qt ni de ventana en los módulos puros
# ----------------------------------------------------------------------
_PURE_SOURCES = (
    Path("src/foto/ui/models.py"),
    Path("src/foto/ui/presentation.py"),
    Path("src/foto/ui/keybindings.py"),
)
_FORBIDDEN_TOKENS = (
    "pyside",
    "qtcore",
    "qtgui",
    "qtwidgets",
    "foto.ui.window",
    "foto.ui.thumbnails",
    "foto.ui.app",
    "foto.ui.prototype",
)


def test_pure_modules_never_mention_qt_or_the_window():
    for source in _PURE_SOURCES:
        text = source.read_text(encoding="utf-8").casefold()
        for token in _FORBIDDEN_TOKENS:
            assert token not in text, (source, token)


def test_pure_modules_import_without_pyside6():
    # Importar la presentación en un intérprete limpio no debe arrastrar
    # PySide6; ``models`` queda cubierto por transitividad. No depende de
    # QT_QPA_PLATFORM: si alguien importase Qt aquí, el fallo sería el propio
    # módulo colado en sys.modules.
    code = (
        "import sys\n"
        "import foto.ui.presentation\n"
        "leaked = [name for name in sys.modules if name.startswith('PySide6')]\n"
        "sys.exit(1 if leaked else 0)\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr


# ----------------------------------------------------------------------
# Ayuda contextual: mapeo puro de la vista a la sección (T2.4, § 2.1)
# ----------------------------------------------------------------------
def test_help_section_for_context_prefers_the_viewer():
    assert (
        help_section_for_context(
            viewer_visible=True, panel_focused=True, grid_focused=True
        )
        == "Visor"
    )


def test_help_section_for_context_uses_the_panel_when_it_has_the_focus():
    assert (
        help_section_for_context(
            viewer_visible=False, panel_focused=True, grid_focused=True
        )
        == "Panel de metadatos"
    )


def test_help_section_for_context_uses_the_grid_when_it_has_the_focus():
    assert (
        help_section_for_context(
            viewer_visible=False, panel_focused=False, grid_focused=True
        )
        == "Rejilla"
    )


def test_help_section_for_context_without_context_opens_at_the_start():
    assert (
        help_section_for_context(
            viewer_visible=False, panel_focused=False, grid_focused=False
        )
        is None
    )


# ----------------------------------------------------------------------
# Ubicaciones: banner y panel (T4.2, T4.7; ADR 0010, Decisión 6 y 7)
# ----------------------------------------------------------------------
def _media_library_status(
    name: str,
    *,
    tier: str = "archive",
    state: str = "active",
    available: bool = True,
    count: int = 0,
    scanned: str | None = "2026-11-18T09:00:00+00:00",
) -> MediaLibraryStatus:
    return MediaLibraryStatus(
        name=name,
        tier=tier,
        path=Path("/Volumes") / name,
        state=state,
        available=available,
        photo_count=count,
        last_scanned_at=scanned,
    )


def _ghost(name: str, location: str) -> MediaItem:
    return _photo(name, canonical_library=location, available=False)


def test_banner_is_none_when_every_library_is_available():
    media_libraries = (_media_library_status("ssd", tier="fast"), _media_library_status("usb"))

    assert library_banner_text(media_libraries, []) is None


def test_banner_uses_the_adr_format_with_the_degraded_count():
    media_libraries = (_media_library_status("usb", available=False),)
    photos = (_ghost("a.jpg", "usb"), _ghost("b.jpg", "usb"))

    text = library_banner_text(media_libraries, photos)

    assert text == (
        "Biblioteca «usb» no disponible: /Volumes/usb. 2 medios no visibles"
    )


def test_banner_counts_in_singular_and_formats_thousands():
    media_libraries = (_media_library_status("usb", available=False),)
    photos = tuple(_ghost(f"{index}.jpg", "usb") for index in range(1234))

    text = library_banner_text(media_libraries, photos)

    assert text.endswith(". 1 234 medios no visibles")
    one = library_banner_text(media_libraries, (_ghost("a.jpg", "usb"),))
    assert one.endswith(". 1 medio no visible")


def test_banner_skips_deleted_libraries_and_zero_counts():
    media_libraries = (
        _media_library_status("usb", available=False),
        _media_library_status("vieja", state="deleted", available=False),
    )

    text = library_banner_text(media_libraries, [])

    assert text == "Biblioteca «usb» no disponible: /Volumes/usb"


def test_banner_joins_one_line_per_unavailable_library():
    media_libraries = (
        _media_library_status("usb", available=False),
        _media_library_status("nas", available=False),
    )

    text = library_banner_text(media_libraries, [])

    assert text.splitlines() == [
        "Biblioteca «usb» no disponible: /Volumes/usb",
        "Biblioteca «nas» no disponible: /Volumes/nas",
    ]


def test_unavailable_libraries_only_lists_active_missing_roots():
    media_libraries = (
        _media_library_status("ssd", tier="fast"),
        _media_library_status("usb", available=False),
        _media_library_status("vieja", state="deleted", available=False),
    )

    assert [row.name for row in unavailable_libraries(media_libraries)] == ["usb"]


def test_banner_parts_summarize_one_library_with_path_and_count():
    media_libraries = (_media_library_status("usb", available=False),)
    photos = (_ghost("a.jpg", "usb"), _ghost("b.jpg", "usb"))

    parts = library_banner_parts(media_libraries, photos)

    assert parts == (
        "Biblioteca «usb» no disponible",
        "/Volumes/usb · 2 medios no visibles",
    )


def test_banner_parts_omit_the_count_when_nothing_is_degraded():
    media_libraries = (_media_library_status("usb", available=False),)

    parts = library_banner_parts(media_libraries, [])

    assert parts == (
        "Biblioteca «usb» no disponible",
        "/Volumes/usb",
    )


def test_banner_parts_join_libraries_and_count_in_plural():
    media_libraries = (
        _media_library_status("usb", available=False),
        _media_library_status("nas", available=False),
    )
    photos = (_ghost("a.jpg", "usb"), _ghost("b.jpg", "nas"))

    parts = library_banner_parts(media_libraries, photos)

    assert parts == (
        "2 bibliotecas no disponibles: usb, nas",
        "2 medios no visibles",
    )


def test_banner_parts_are_none_when_every_library_is_available():
    media_libraries = (_media_library_status("ssd", tier="fast"),)

    assert library_banner_parts(media_libraries, []) is None


def test_banner_text_skips_ghost_counts_when_all_available(monkeypatch):
    """Todo disponible: el banner no existe y no recorre las fotos (R8)."""
    llamadas = {"n": 0}
    original = presentation._ghost_counts

    def contada(photos):
        llamadas["n"] += 1
        return original(photos)

    monkeypatch.setattr(presentation, "_ghost_counts", contada)
    media_libraries = (_media_library_status("ssd", tier="fast"), _media_library_status("usb"))

    assert library_banner_text(media_libraries, []) is None
    assert llamadas["n"] == 0


def test_banner_text_counts_ghosts_only_with_missing_library(monkeypatch):
    """Con una ubicación caída, el recuento sigue siendo el correcto (R8)."""
    llamadas = {"n": 0}
    original = presentation._ghost_counts

    def contada(photos):
        llamadas["n"] += 1
        return original(photos)

    monkeypatch.setattr(presentation, "_ghost_counts", contada)
    media_libraries = (_media_library_status("ssd", tier="fast"), _media_library_status("usb", available=False))
    photos = (_ghost("a.jpg", "usb"), _ghost("b.jpg", "usb"), _ghost("c.jpg", "ssd"))

    text = library_banner_text(media_libraries, photos)

    assert llamadas["n"] == 1
    assert text == (
        "Biblioteca «usb» no disponible: /Volumes/usb. 2 medios no visibles"
    )
    assert library_banner_parts(media_libraries, photos) == (
        "Biblioteca «usb» no disponible",
        "/Volumes/usb · 2 medios no visibles",
    )


def test_library_rows_orders_active_first_and_labels_states():
    media_libraries = (
        _media_library_status("vieja", state="deleted", available=False, count=3),
        _media_library_status("usb", available=False),
        _media_library_status(
            "nueva", available=True, scanned=None
        ),  # reactivada sin escaneo
        _media_library_status("ssd", tier="fast", count=2),
    )

    rows = library_rows(media_libraries)

    assert rows == (
        ("usb", "archive", "/Volumes/usb", "no disponible", 0),
        ("nueva", "archive", "/Volumes/nueva", "pendiente de escaneo", 0),
        ("ssd", "fast", "/Volumes/ssd", "disponible", 2),
        ("vieja", "archive", "/Volumes/vieja", "dada de baja", 3),
    )


def test_library_state_label_covers_the_four_states():
    assert library_state_label(_media_library_status("ssd")) == "disponible"
    assert library_state_label(_media_library_status("usb", available=False)) == (
        "no disponible"
    )
    assert library_state_label(_media_library_status("nueva", scanned=None)) == (
        "pendiente de escaneo"
    )
    assert library_state_label(_media_library_status("vieja", state="deleted")) == (
        "dada de baja"
    )
