"""Aplicación Qt de foto.

El diálogo de primera ejecución persiste la declaración de la biblioteca en
``version = 3`` (``[[media_library]]``, ADR 0001): la carga y la escritura
viven en ``storage/config.py``; la UI solo pide el cambio y muestra el
resultado, incluidos los avisos únicos en la barra de estado (el de formato
antiguo de config y el de la variable de entorno heredada, ADR 0008).
"""

from __future__ import annotations

import argparse
import logging
import os
import sqlite3
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QSize, Qt, QThread, QTimer, Signal, Slot
from PySide6.QtGui import QFont, QGuiApplication, QIcon, QImage, QPainter, QPalette, QPixmap
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from foto.core.errors import CatalogError, MediaLibraryError
from foto.core.filter_query import FilterExpr, parse_filter
from foto.core.media_library import MediaLibraryLoadCancelled, load_from_catalog
from foto.storage.availability import AVAILABLE, availability_state
from foto.storage.catalog import CATALOG_FILE_NAME, Catalog
from foto.storage.config import (
    DEFAULT_MEDIA_LIBRARY_NAME,
    DEFAULT_MEDIA_LIBRARY_TIER,
    AppConfig,
    ConfigError,
    MediaLibrary,
    load_config,
    save_config,
)
from foto.storage.media_library import foto_dir, thumbs_dir
from foto.storage.resolver import resolve_media_libraries, resolve_metadata_dir
from foto.storage.tags import FAVORITE_TAG, Tag, connect_read_write
from foto.ui.activity import ActivityTracker
from foto.ui.grid import THUMB_H, THUMB_W
from foto.ui.models import MediaItem, MediaLibraryStatus
from foto.ui.presentation import PreparedPhotos, find_tag_in_catalog, prepare_photos
from foto.ui.theme import apply_theme, ui_font
from foto.ui.thumbnails import ThumbnailService
from foto.ui.window import (
    MediaWindow,
)

logger = logging.getLogger(__name__)

_RAW_EXTENSIONS = {".arw", ".cr2", ".dng", ".nef", ".raf"}

# Mismas cadenas que los CLIs (ADR 0008 y ADR 0010): la UI comparte
# resolutores, y sus overrides de CLI no se persisten en config.toml.
UI_EPILOG = """\
bibliotecas (ADR 0010): cada raíz declarada es una biblioteca y se declara
  en config.toml, con [[media_library]] en version = 3 (los formatos
  antiguos [library].path, version = 1, y [[library.locations]], version = 2,
  se convierten al leer). FOTO_MEDIA_LIBRARY declara una biblioteca
  adicional (se añade a las de config); FOTO_LIBRARY se lee con aviso.
  No existe --library. Sin declaración, el diálogo de primera ejecución
  persiste una única entrada default en version = 3 (la UI nunca escribe
  [[media_library]] adicionales).
precedencia de la metainformación (.foto, ADR 0008):
  1. --metadata PATH
  2. FOTO_METADATA
  3. [metadata].path de config.toml
  4. <única biblioteca declarada>/.foto (por defecto; con varias
     bibliotecas hay que concretarla: --metadata, FOTO_METADATA o
     [metadata].path)
Para el fichero de configuración: --config PATH, FOTO_CONFIG o platformdirs.
"""


def _build_ui_parser() -> argparse.ArgumentParser:
    """Parser de ``foto``: se ejecuta antes de construir nada de Qt."""
    parser = argparse.ArgumentParser(
        prog="foto",
        description="Visor de la biblioteca local.",
        epilog=UI_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--config", metavar="PATH", type=Path, help="configuración global")
    parser.add_argument(
        "--metadata",
        metavar="PATH",
        type=Path,
        help="directorio de metainformación; por defecto: <única biblioteca "
        "declarada>/.foto",
    )
    return parser


def _resolve_before_dialog(
    args: argparse.Namespace,
) -> tuple[AppConfig, tuple[MediaLibrary, ...], str | None]:
    """Config, bibliotecas declaradas y aviso del entorno (ADR 0008/0010).

    El diálogo de primera ejecución queda como último nivel del llamador,
    nunca como paso del resolvedor. Los overrides de CLI no se persisten.
    El aviso es el del entorno heredado (``MediaLibraryResolution.warning``):
    la ventana lo muestra en la barra de estado, junto al de config.
    """
    config = load_config(args.config)
    resolution = resolve_media_libraries(config_path=args.config)
    return config, resolution.media_libraries, resolution.warning


def _resolve_metadata_dir(
    media_libraries: tuple[MediaLibrary, ...], args: argparse.Namespace
) -> Path:
    """Directorio de metainformación por la cadena del ADR 0008."""
    resolution = resolve_metadata_dir(
        media_libraries, args.metadata, config_path=args.config
    )
    assert resolution.metadata_dir is not None
    return resolution.metadata_dir


def _format_name(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in {".jpg", ".jpeg"}:
        return "JPEG"
    if suffix in {".tif", ".tiff"}:
        return "TIFF"
    if suffix in _RAW_EXTENSIONS:
        return f"RAW ({suffix[1:].upper()})"
    return suffix[1:].upper() or "—"


def _format_size(size: int) -> str:
    if size <= 0:
        return ""
    for unit, factor in (("GB", 1024**3), ("MB", 1024**2), ("KB", 1024)):
        if size >= factor:
            value = f"{size / factor:.1f}".rstrip("0").rstrip(".")
            return f"{value.replace('.', ',')} {unit}"
    return f"{size} B"


def _app_icon() -> QIcon:
    """Icono de la aplicación empaquetado con ella (``foto/resources``).

    Se carga en memoria (``read_bytes`` + ``QPixmap.loadFromData``) en vez
    de pasarse una ruta a ``QIcon``: el recurso viaja dentro del paquete y
    no hay que materializar un fichero temporal para que Qt lo lea.
    """
    from importlib import resources

    import foto

    data = (resources.files(foto) / "resources" / "icono.png").read_bytes()
    pixmap = QPixmap()
    if not pixmap.loadFromData(data):
        return QIcon()
    return QIcon(pixmap)


def _placeholder_icon(path: Path) -> QIcon:
    pixmap = QPixmap(THUMB_W, THUMB_H)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)

    app = QApplication.instance()
    palette = app.palette() if app is not None else QPalette()
    painter.fillRect(pixmap.rect(), palette.color(QPalette.AlternateBase))
    painter.setPen(palette.color(QPalette.Mid))
    painter.drawRect(pixmap.rect().adjusted(0, 0, -1, -1))

    painter.setPen(palette.color(QPalette.WindowText))
    painter.setFont(ui_font(15, QFont.DemiBold))
    painter.drawText(
        pixmap.rect().adjusted(24, 0, -24, -28),
        Qt.AlignCenter,
        "Sin vista previa",
    )
    painter.setPen(palette.color(QPalette.Mid))
    painter.setFont(ui_font(12))
    painter.drawText(
        pixmap.rect().adjusted(24, 28, -24, 0),
        Qt.AlignCenter,
        path.suffix.lstrip(".").upper() or "imagen",
    )
    painter.end()
    return QIcon(pixmap)


def _metadata_dir_for(media_library_path: Path, metadata_dir: Path | None) -> Path:
    """Directorio de metadatos efectivo (ADR 0008)."""
    return metadata_dir if metadata_dir is not None else foto_dir(media_library_path)


def load_photos(media_library_path: Path, metadata_dir: Path | None = None) -> list[MediaItem]:
    """Carga las fotos del catálogo de la biblioteca (fuente de verdad, ADR 0010).

    La UI no resuelve ubicaciones ni las lista: abre el catálogo por la
    cadena de metainformación y de la BD salen las rutas absolutas. Sin
    catálogo no hay sesión: error explícito pidiendo ``foto-index``, sin
    crear nada. Es la variante de una sola carga (abre y cierra su
    conexión); el arranque real usa ``load_media_library``, que comparte una
    única conexión solo-lectura (T1.3).
    """
    resolved_dir = _metadata_dir_for(media_library_path, metadata_dir)

    catalog_path = resolved_dir / CATALOG_FILE_NAME
    if not catalog_path.exists():
        raise FileNotFoundError(
            "No hay catálogo en la metainformación de la biblioteca. Ejecuta "
            "'foto-index' para crearlo."
        )

    try:
        catalog = Catalog.open_read_only(catalog_path)
    except CatalogError as exc:
        raise RuntimeError(f"No se pudo abrir el catálogo: {exc}") from exc

    try:
        return _photos_from(catalog)
    finally:
        catalog.close()


def _photos_from(
    catalog: Catalog,
    should_continue: Callable[[], bool] | None = None,
    *,
    system_tag: str | None = None,
    filter_expr: FilterExpr | None = None,
    tag_kind: str | None = None,
) -> list[MediaItem]:
    """Fotos desde un ``Catalog`` ya abierto (T1.3): sin abrir conexiones.

    Los objetos se materializan una sola vez (T1.4): la fábrica de
    ``load_from_catalog`` es ``MediaItem.from_catalog``, no hay copia campo a
    campo posterior. ``should_continue`` (T2.3) reenvía la guardia de
    cancelación del arranque progresivo (ADR 0011). ``system_tag`` (A.1/A.2)
    se reenvía al filtro en SQL para materializar solo las favoritas en la
    fase 1 del arranque en dos fases (A.3). ``filter_expr`` y ``tag_kind``
    (Fase B) son la vía generalizada; se reenvían sin cambiar el contrato.
    """
    return load_from_catalog(
        catalog,
        factory=MediaItem.from_catalog,
        should_continue=should_continue,
        system_tag=system_tag,
        filter_expr=filter_expr,
        tag_kind=tag_kind,
    )


def _tags_from(catalog: Catalog) -> list[Tag]:
    """Vocabulario de etiquetas desde un ``Catalog`` ya abierto (T1.3)."""
    return catalog.tag_list()


def _libraries_from(catalog: Catalog) -> tuple[MediaLibraryStatus, ...]:
    """Estado de las bibliotecas desde un ``Catalog`` ya abierto (T1.3).

    La disponibilidad se evalúa aquí, al cargar, con la función pura de
    ``storage/`` —nunca en cada acceso a fichero.
    """
    counts = catalog.present_counts_by_media_library()
    named = catalog.list_named_media_libraries()

    statuses = [
        MediaLibraryStatus(
            name=row.name,
            tier=row.tier,
            path=row.path,
            state=row.state,
            available=availability_state(row.path) == AVAILABLE,
            photo_count=counts.get(row.id, 0),
            last_scanned_at=row.last_scanned_at,
        )
        for row in named
    ]
    active = sorted(
        (status for status in statuses if status.state != "deleted"),
        key=lambda status: status.name,
    )
    deleted = sorted(
        (status for status in statuses if status.state == "deleted"),
        key=lambda status: status.name,
    )
    return (*active, *deleted)


def _media_library_snapshot(
    catalog: Catalog,
    should_continue: Callable[[], bool] | None = None,
    system_tag: str | None = None,
    filter_expr: FilterExpr | None = None,
    tag_kind: str | None = None,
) -> tuple[list[MediaItem], list[Tag], tuple[MediaLibraryStatus, ...]]:
    """Fotos, etiquetas y bibliotecas desde un catálogo ya abierto (A.3).

    Extraído de ``load_media_library`` para que esa función y el arranque en dos
    fases compartan exactamente la misma lectura. No abre ni cierra ninguna
    conexión: el llamador es dueño del catálogo. ``system_tag`` se reenvía a
    ``_photos_from`` para materializar solo las fotos con esa etiqueta de
    sistema; ``filter_expr`` (Fase B) es la vía generalizada. ``should_continue``
    se comprueba también entre fotos y antes de leer etiquetas y bibliotecas,
    igual que en ``load_media_library``.
    """
    photos = _photos_from(
        catalog,
        should_continue,
        system_tag=system_tag,
        filter_expr=filter_expr,
        tag_kind=tag_kind,
    )
    if should_continue is not None and not should_continue():
        raise MediaLibraryLoadCancelled
    return photos, _tags_from(catalog), _libraries_from(catalog)


def load_media_library(
    media_library_path: Path,
    metadata_dir: Path | None = None,
    *,
    should_continue: Callable[[], bool] | None = None,
) -> tuple[list[MediaItem], list[Tag], tuple[MediaLibraryStatus, ...]]:
    """Carga en una sola conexión solo-lectura fotos, tags y bibliotecas (T1.3).

    El arranque del visor abre el catálogo una única vez (``mode=ro``) y
    lee de él las tres cosas; antes eran tres aperturas secuenciales con
    el mismo contenido. La conexión de escritura de favoritos
    (``connect_read_write``) sigue aparte: es el escritor único del visor
    (ADR 0006, Decisión 10) y su semántica no cambia. El catálogo de
    entrada es el mismo fichero; no hay lock de escritor (modelo del
    visor, ADR 0003).

    ``should_continue`` (T2.3, ADR 0011): guardia de cancelación
    cooperativa del arranque progresivo. Se comprueba entre la fase de
    fotos y la de etiquetas y se reenvía a ``load_from_catalog``, que la
    comprueba por foto; al cortar se lanza ``MediaLibraryLoadCancelled`` y la
    conexión se cierra igualmente en el ``finally``.
    """
    resolved_dir = _metadata_dir_for(media_library_path, metadata_dir)

    catalog_path = resolved_dir / CATALOG_FILE_NAME
    if not catalog_path.exists():
        raise FileNotFoundError(
            "No hay catálogo en la metainformación de la biblioteca. Ejecuta "
            "'foto-index' para crearlo."
        )

    try:
        catalog = Catalog.open_read_only(catalog_path)
    except CatalogError as exc:
        raise RuntimeError(f"No se pudo abrir el catálogo: {exc}") from exc

    try:
        return _media_library_snapshot(catalog, should_continue)
    finally:
        catalog.close()


@dataclass(frozen=True)
class MediaLibraryFirstPhase:
    """Primera entrega del arranque en dos fases (A.3).

    Con favoritas, ``photos`` contiene solo ellas y ``has_more`` es ``True``:
    la ventana puede poblar la rejilla con esos ítems y dejar el resto para la
    fase 2. Sin favoritas, ``photos`` es ya la biblioteca completa y
    ``has_more`` es ``False``, así que no hay segunda entrega. ``total`` es el
    recuento de fotos presentes del catálogo, no el de ítems cargados, para
    que la barra muestre «4 de 29567» desde el primer momento.

    ``prepared`` (Fase B) es el índice y el orden de estas fotos ya calculados
    en el hilo del worker. La UI los consume sin recalcularlos; con ``None``
    (demo, tests y datos mínimos) recae en el camino de siempre.
    """

    photos: list[MediaItem]
    tags: list[Tag]
    media_libraries: tuple[MediaLibraryStatus, ...]
    total: int
    has_more: bool
    prepared: PreparedPhotos | None = None


@dataclass(frozen=True)
class MediaLibraryLoadPhases:
    """Resultado completo del arranque en dos fases (A.3).

    ``remaining`` contiene solo las fotos **no** incluidas en
    ``first.photos``: la unión de ambas listas es la biblioteca completa sin
    claves repetidas. ``remaining_prepared`` (Fase B) es el índice y el orden
    ya calculados de esas fotos; es ``None`` cuando no hay fase 2.
    """

    first: MediaLibraryFirstPhase
    remaining: list[MediaItem]
    remaining_prepared: PreparedPhotos | None = None


def load_media_library_phases(
    media_library_path: Path,
    metadata_dir: Path | None = None,
    *,
    should_continue: Callable[[], bool] | None = None,
    on_first_phase: Callable[[MediaLibraryFirstPhase], None] | None = None,
    filter_expr: FilterExpr | None = None,
    single_phase: bool = False,
) -> MediaLibraryLoadPhases:
    """Carga la biblioteca en dos fases sobre una única conexión solo-lectura.

    Convención del contrato de señales del worker (A.3): este función abre el
    catálogo una sola vez, lee primero etiquetas y bibliotecas —que hacen
    falta para el banner y para resolver el filtro inicial antes del primer lote— y
    calcula el total de fotos presentes. Después materializa la fase 1 (solo
    favoritas cuando las hay, completa cuando no) y llama a
    ``on_first_phase`` **antes** de empezar la fase 2; el worker aprovecha
    ese callback para emitir la primera fase por señal encolada hacia la UI.
    Por último materializa la biblioteca completa y entrega en ``remaining``
    solo las fotos que no estaban en la primera fase.

    Fase B: el índice de búsqueda y el orden de cada fase se precalculan aquí,
    dentro del hilo del worker, con ``prepare_photos``; la fase 1 se entrega
    ya preparada en el callback y la fase 2 en ``remaining_prepared``. El
    booleano ``use_fav`` se sustituye por ``parse_filter('#fav')`` con
    ``tag_kind='system'``, pero la decisión sigue siendo la misma; el
    ``total``, la única apertura de BD, el cierre en ``finally`` y la guardia
    ``should_continue`` no cambian.

    ``filter_expr`` (Fase C) convierte la sesión en una sola fase: materializa
    solo el resultado de la consulta SQL con ``tag_kind=None``, sin fase 2, y
    entrega el total sin filtrar. El camino de arranque sin el parámetro sigue
    byte a byte como antes (ADR 0011).

    ``should_continue`` se reenvía a ambas materializaciones y se comprueba
    también entre fases: al cortar se lanza ``MediaLibraryLoadCancelled`` y no se
    entregan resultados parciales. La conexión se cierra siempre en ``finally``.
    No se crea ningún objeto Qt, no se escribe nada y no se abre la BD dos
    veces (ADR 0011, Decisiones 3 y 4).
    """
    resolved_dir = _metadata_dir_for(media_library_path, metadata_dir)
    catalog_path = resolved_dir / CATALOG_FILE_NAME
    if not catalog_path.exists():
        raise FileNotFoundError(
            "No hay catálogo en la metainformación de la biblioteca. Ejecuta "
            "'foto-index' para crearlo."
        )

    try:
        catalog = Catalog.open_read_only(catalog_path)
    except CatalogError as exc:
        raise RuntimeError(f"No se pudo abrir el catálogo: {exc}") from exc

    try:
        # El banner y el filtro ``fav`` hacen falta antes del primer lote.
        tags = _tags_from(catalog)
        media_libraries = _libraries_from(catalog)
        total = catalog.count_present_photos()

        # Fase C: una consulta de filtro es una sola fase. La conexión sigue
        # siendo única y el ``total`` es el del catálogo sin filtrar (D8), para
        # que «N de M» conserve el contexto de la biblioteca. No se calcula
        # ``favorite_filter`` ni la fase 2: el resultado de la consulta es la
        # biblioteca completa de la sesión.
        if filter_expr is not None or single_phase:
            if should_continue is not None and not should_continue():
                raise MediaLibraryLoadCancelled
            photos = _media_library_snapshot(
                catalog, should_continue, filter_expr=filter_expr, tag_kind=None
            )[0]
            if should_continue is not None and not should_continue():
                raise MediaLibraryLoadCancelled
            first = MediaLibraryFirstPhase(
                photos=photos,
                tags=tags,
                media_libraries=media_libraries,
                total=total,
                has_more=False,
                prepared=prepare_photos(photos),
            )
            if on_first_phase is not None:
                on_first_phase(first)
            return MediaLibraryLoadPhases(
                first=first, remaining=[], remaining_prepared=None
            )

        # La comprobación barata (etiqueta en el vocabulario + asignaciones
        # vigentes) se conserva; cuando hay favoritas la fase 1 se expresa
        # como una consulta filtrada en SQL con la semántica de siempre.
        favorite_filter = (
            parse_filter("#fav")
            if find_tag_in_catalog(FAVORITE_TAG, tags) is not None
            and catalog.has_system_tag(FAVORITE_TAG)
            else None
        )
        if should_continue is not None and not should_continue():
            raise MediaLibraryLoadCancelled
        first_photos, _, _ = _media_library_snapshot(
            catalog,
            should_continue,
            filter_expr=favorite_filter,
            tag_kind="system" if favorite_filter is not None else None,
        )
        if should_continue is not None and not should_continue():
            raise MediaLibraryLoadCancelled

        # Fase B: el índice y el orden se calculan en este hilo, antes de
        # entregar la fase 1 al callback (el contrato A.3 no se mueve).
        first = MediaLibraryFirstPhase(
            photos=first_photos,
            tags=tags,
            media_libraries=media_libraries,
            total=total,
            has_more=favorite_filter is not None,
            prepared=prepare_photos(first_photos),
        )
        if on_first_phase is not None:
            on_first_phase(first)

        remaining: list[MediaItem] = []
        remaining_prepared: PreparedPhotos | None = None
        if first.has_more:
            if should_continue is not None and not should_continue():
                raise MediaLibraryLoadCancelled
            first_keys = {photo.key for photo in first.photos}
            remaining = [
                photo
                for photo in _media_library_snapshot(catalog, should_continue)[0]
                if photo.key not in first_keys
            ]
            remaining_prepared = prepare_photos(remaining)
        return MediaLibraryLoadPhases(
            first=first,
            remaining=remaining,
            remaining_prepared=remaining_prepared,
        )
    finally:
        catalog.close()


def load_libraries(metadata_dir: Path) -> tuple[MediaLibraryStatus, ...]:
    """Estado de las bibliotecas desde el catálogo (fuente de verdad, ADR 0010).

    La UI no lee la declaración de la config ni la lista: la tabla
    ``media_libraries`` de la BD da nombre, ``tier``, ruta y estado; el nº de
    medios sale de ``files`` y la disponibilidad la evalúa la función pura
    compartida de ``storage/`` al cargar —no en cada acceso a fichero.
    Activas primero, dadas de baja al final; alfabético dentro de cada grupo.
    Variante de una sola carga (T1.3): el arranque real usa ``load_media_library``.
    """
    catalog_path = metadata_dir / CATALOG_FILE_NAME
    if not catalog_path.exists():
        raise FileNotFoundError(
            "No hay catálogo en la metainformación de la biblioteca. Ejecuta "
            "'foto-index' para crearlo."
        )

    try:
        catalog = Catalog.open_read_only(catalog_path)
    except CatalogError as exc:
        raise RuntimeError(f"No se pudo abrir el catálogo: {exc}") from exc

    try:
        return _libraries_from(catalog)
    finally:
        catalog.close()


def load_tags(media_library_path: Path, metadata_dir: Path | None = None) -> list[Tag]:
    """Carga el vocabulario de etiquetas del catálogo (ADR 0006).

    Solo lectura, igual que ``load_photos``: el visor exige un catálogo ya
    creado y migrado por ``foto-index``. Variante de una sola carga (T1.3):
    el arranque real usa ``load_media_library``.
    """
    catalog_path = _metadata_dir_for(media_library_path, metadata_dir) / CATALOG_FILE_NAME
    if not catalog_path.exists():
        raise FileNotFoundError(
            "No se encontró el índice de la biblioteca. Ejecuta 'foto-index' "
            "para crear <biblioteca>/.foto/catalog.sqlite."
        )

    try:
        catalog = Catalog.open_read_only(catalog_path)
    except CatalogError as exc:
        raise RuntimeError(f"No se pudo abrir el catálogo: {exc}") from exc

    try:
        return _tags_from(catalog)
    finally:
        catalog.close()


class MediaLibraryLoadWorker(QObject):
    """Carga del catálogo fuera del hilo de UI (T2.3, ADR 0011).

    El worker vive en la capa de UI (``core/`` y ``storage/`` siguen sin
    Qt) y entrega el resultado por señales: solo datos puros cruzan el
    hilo (`MediaItem`, `Tag`, `MediaLibraryStatus`), nunca objetos Qt. La conexión
    solo-lectura del catálogo la abre y la cierra el propio worker dentro
    de su hilo (modelo del visor, ADR 0003); la RW de favoritos queda en
    el hilo de UI, como dueño la ventana (ADR 0006).

    Cancelación (T2.6): ``cancel()`` marca la carga como descartada; la
    guardia ``should_continue`` corta el recorrido con
    ``MediaLibraryLoadCancelled`` en la foto siguiente y el worker vuelve sin
    entregar fotos. Al ser **un único worker** el que abre la conexión y
    emite las dos fases (A.3), ``cancel()`` cubre ambas: cerrar la ventana a
    mitad no deja resultados parciales ni escrituras pendientes (la lectura
    es ``mode=ro``).

    Contrato de señales (A.3 + Fase B): el worker abre la BD una sola vez y
    entrega dos emisiones desde el mismo hilo. ``loaded`` llega con la fase 1,
    el total de fotos presentes y el índice y orden ya preparados;
    ``media_library_complete`` llega una sola vez al terminar, con las fotos
    restantes y su preparación (``([], None)`` si no hay fase 2 o si se
    canceló). Es esta última señal —y no ``loaded``— la que detiene el hilo.

    Fase C: con ``filter_expr`` el mismo worker y las mismas señales se usan
    en modo de una sola fase. No hay segundo pipeline de carga, ni hilo,
    ni conexión adicional: el resultado de la consulta ya es la biblioteca.
    """

    #: ``(fotos, etiquetas, bibliotecas, total, has_more, prepared)``: fase 1,
    #: con el recuento de la biblioteca completa y su índice/orden precalculado.
    loaded = Signal(object, object, object, int, bool, object)
    #: ``(fotos restantes, prepared restante)``: única emisión final, incluso
    #: al cancelar.
    media_library_complete = Signal(object, object)
    #: Mensaje de error fatal de arranque (mismo guard que antes del show).
    failed = Signal(str)

    def __init__(
        self,
        media_library_path: Path,
        metadata_dir: Path,
        *,
        filter_expr: FilterExpr | None = None,
        filter_mode: bool = False,
    ) -> None:
        super().__init__()
        self._media_library_path = media_library_path
        self._metadata_dir = metadata_dir
        self._filter_expr = filter_expr
        self._filter_mode = filter_mode
        self._cancelled = False

    def cancel(self) -> None:
        """Descarta el resultado de la carga en curso (T2.6)."""
        self._cancelled = True

    @Slot(object)
    def _emit_first(self, first: MediaLibraryFirstPhase) -> None:
        """Entrega la fase 1 (datos puros + total + preparación) por señal."""
        self.loaded.emit(
            first.photos,
            first.tags,
            first.media_libraries,
            first.total,
            first.has_more,
            first.prepared,
        )

    @Slot()
    def load(self) -> None:
        """Carga las dos fases en el mismo hilo y entrega ambas por señal."""
        emitted = False
        try:
            try:
                opciones: dict[str, object] = {
                    "should_continue": lambda: not self._cancelled,
                    "on_first_phase": self._emit_first,
                }
                if self._filter_mode:
                    opciones["filter_expr"] = self._filter_expr
                    opciones["single_phase"] = True
                phases = load_media_library_phases(
                    self._media_library_path, self._metadata_dir, **opciones
                )
            except MediaLibraryLoadCancelled:
                return
            except sqlite3.Error as exc:
                if not self._cancelled:
                    self.failed.emit(str(exc))
                return
            except (OSError, RuntimeError) as exc:
                if not self._cancelled:
                    self.failed.emit(str(exc))
                return
            except Exception as exc:  # límite del worker: ninguna excepción escapa
                # Ninguna excepción puede escapar de un hilo de fondo: si lo
                # hiciera, el slot moriría y la ventana quedaría en «Cargando…»
                # para siempre. Se registra y se entrega por ``failed``.
                logger.exception("fallo inesperado al cargar el catálogo")
                if not self._cancelled:
                    self.failed.emit(f"Fallo inesperado al cargar el catálogo: {exc}")
                return
            if self._cancelled:
                return
            self.media_library_complete.emit(
                phases.remaining, phases.remaining_prepared
            )
            emitted = True
        finally:
            # Una sola emisión final por llamada: también en cancelación, en
            # fallo y cuando no hay fase 2. Es la señal que conecta a
            # ``thread.quit``, así que el hilo muere siempre al terminar.
            if not emitted:
                self.media_library_complete.emit([], None)


class MainWindow(MediaWindow):
    def __init__(
        self,
        media_library_path: Path,
        config: AppConfig,
        metadata_dir: Path | None = None,
        *,
        environment_warning: str | None = None,
    ) -> None:
        self.media_library_path = media_library_path
        self.config = config
        self._metadata_dir = _metadata_dir_for(media_library_path, metadata_dir)
        self._catalog_path = self._metadata_dir / CATALOG_FILE_NAME
        # Fase C: único registrador de ocupación de la app. El token
        # ``filter`` ya estaba reservado por la feature del indicador: aquí
        # se conecta a la recarga, sin crear otro registrador ni señal.
        self.activity = ActivityTracker()
        # La recarga reutiliza el mismo worker: generación creciente para
        # descartar señales tardías del worker cancelado.
        self._filter_generation = 0
        self._filter_expected_generation = 0
        app = QApplication.instance()
        if app is not None:
            # Una sola conexión global, aunque se encadenen recargas.
            app.aboutToQuit.connect(self._shutdown_background_work)

        service = ThumbnailService(
            QSize(THUMB_W, THUMB_H),
            cache_dir=thumbs_dir(self._metadata_dir),
        )
        # Arranque progresivo (T2.2, ADR 0011): la ventana nace vacía con su
        # estado de carga y aparece antes de tocar el catálogo; fotos,
        # etiquetas y ubicaciones llegan después por señal desde el worker.
        # La conexión RW de favoritos también se abre al llegar la carga
        # (``_on_media_library_loaded``): sin catálogo no hay sesión y todos los
        # errores fatales comparten la misma vía de aviso y cierre, con el
        # mensaje del guard de ``load_media_library`` (ahora tras el show).
        super().__init__(
            photos=[],
            thumbnails={},
            placeholder_icon=_placeholder_icon(Path()),
            thumbnail_loader=service.load_visible,
            title=self._window_title(),
            initial_panel_visible=False,
            grid_row=True,
            tag_catalog=(),
            media_libraries=(),
            activity=self.activity,
        )
        # El indicador se engancha antes de cualquier ``begin``: la ventana
        # base ya tiene construida su barra de estado al volver de ``super``.
        self.activity.busy_changed.connect(self.status.set_busy)
        self._thumbnail_service = service
        service.setParent(self)
        service.loaded.connect(self._on_thumbnail_loaded)
        service.failed.connect(self._on_thumbnail_failed)
        service.busy.connect(self._on_thumbnails_busy)
        # Estado de carga (T2.2): texto discreto en la rejilla y aviso
        # persistente en la barra; ``set_photos`` retira el fijado al
        # entrar los datos del worker.
        self.set_media_library_loading(True)
        self.status.set_pinned("cargando el catálogo…")
        self._load_cancelled = False
        # Arranque en dos fases (A.3): el total de fotos presentes llega con
        # la fase 1 y la barra lo muestra antes de que exista la fase 2;
        # ``_pending_append`` guarda el resto si la fase 2 llega mientras el
        # populate de la fase 1 aún corre por lotes.
        self._total_count: int | None = None
        self._has_more = False
        self._pending_append: list[MediaItem] = []
        # Avisos únicos al arrancar (ADR 0001 y enmienda del ADR 0008):
        # la barra de estado los muestra una vez, después del mensaje de
        # bienvenida; el de config y el del entorno se concatenan si los dos
        # existen.
        arranque_warnings = [
            warning
            for warning in (config.legacy_warning, environment_warning)
            if warning is not None
        ]
        if arranque_warnings:
            aviso = " ".join(arranque_warnings)
            # Con contexto: el temporizador se cancela si la ventana se
            # destruye antes de disparar.
            QTimer.singleShot(
                400, self, lambda: self.status.show_message(aviso, 8000)
            )
        self.activity.begin("catalog")
        self._start_media_library_load(media_library_path, self._metadata_dir)

    def _start_media_library_load(
        self,
        media_library_path: Path,
        metadata_dir: Path,
        *,
        filter_expr: FilterExpr | None = None,
        filter_mode: bool = False,
    ) -> None:
        """Carga del catálogo en un hilo worker propio (T2.3, ADR 0011).

        Fase C: el mismo worker y las mismas señales sirven al arranque y a
        la recarga. En modo filtro se conectan los slots de filtro y se pasa
        la expresión al worker; ``filter off`` también es modo filtro aunque
        su expresión sea ``None``. En modo arranque el cableado y el contrato
        de dos fases no cambian.
        """
        self._loader = MediaLibraryLoadWorker(
            media_library_path, metadata_dir, filter_expr=filter_expr, filter_mode=filter_mode
        )
        self._loader_thread = QThread(self)
        self._loader.moveToThread(self._loader_thread)
        if not filter_mode:
            self._loader.loaded.connect(self._on_media_library_loaded)
            self._loader.media_library_complete.connect(self._on_media_library_complete)
            self._loader.failed.connect(self._on_media_library_failed)
        else:
            self._loader.loaded.connect(self._on_filter_loaded)
            self._loader.media_library_complete.connect(self._on_filter_complete)
            self._loader.failed.connect(self._on_filter_failed)
        # El hilo es corto: termina al entregar el resultado final, en éxito
        # y en fallo (``quit`` es seguro e idempotente). A.3: antes ``loaded``
        # detenía el hilo, lo que mataría al worker al entregar la fase 1 y
        # dejaría sin cargar el resto; ahora solo lo hace ``media_library_complete``.
        self._loader.media_library_complete.connect(self._loader_thread.quit)
        self._loader.failed.connect(self._loader_thread.quit)
        self._loader_thread.started.connect(self._loader.load)
        self._loader_thread.finished.connect(self._loader.deleteLater)
        self._loader_thread.start()

    def _shutdown_background_work(self) -> None:
        """Cancela y espera todo el trabajo en fondo, en toda vía de salida.

        Idempotente: ``closeEvent`` y ``aboutToQuit`` pueden invocarlo en
        cualquier orden. Cubre el worker de carga (cancelación cooperativa
        con espera acotada), el servicio de miniaturas (descarta la cola y
        espera a las tareas activas) y el trabajo en fondo de la ventana
        (timers del populate, pool de decodificación del visor).

        Arranque en dos fases (A.3): hay **un único worker** que abre la
        conexión de solo lectura y emite ambas fases, así que ``cancel()``
        cubre la fase 1 y la fase 2 con la misma guardia; no hace falta
        cancelar dos hilos ni descartar dos resultados por separado.

        Antes solo cubría el worker de carga y el servicio de miniaturas
        quedaba solo en el ``closeEvent``: al salir con ``Ctrl+q``
        mientras se cargaban miniaturas, las tareas en vuelo emitían hacia
        objetos ya destruidos («RuntimeError: Signal source has been
        deleted»). Las esperas van acotadas y los emits residuales quedan
        bajo el guardia de cada tarea.
        """
        # Fase C: libera todo token antes de cancelar y de las esperas
        # acotadas. Cubre ``Ctrl+q``, ``:q``, ``aboutToQuit`` y
        # ``closeEvent``; es idempotente junto con los ``end`` de cada fase.
        self.activity.clear()
        self._load_cancelled = True
        loader = getattr(self, "_loader", None)
        thread = getattr(self, "_loader_thread", None)
        if loader is not None:
            loader.cancel()
        if thread is not None:
            thread.quit()
            if not thread.wait(10_000):
                logger.warning("el worker de carga no terminó en 10 s")
        service = getattr(self, "_thumbnail_service", None)
        if service is not None:
            service.shutdown()
        super().shutdown_background_work()

    def _on_media_library_loaded(
        self, photos, tags, media_libraries, total, has_more, prepared=None
    ) -> None:
        """Fase 1 del arranque (A.3 + Fase B): favoritas, total y preparación.

        Con ``has_more`` la fase 1 ya es solo la biblioteca filtrada en SQL;
        el filtro ``fav`` se activa igual que antes, pero sin crear ítems para
        las fotos que faltan. La barra muestra desde aquí «4 de 29567» y el
        aviso «cargando el resto de la biblioteca…», que ``set_photos``
        sobrescribiría con «filtro: #fav» si se fijara antes. ``prepared``
        (Fase B) viaja desde el worker y evita reconstruir el índice y el
        orden en el hilo de UI; con ``None`` se recalcula como siempre.
        """
        if self._load_cancelled:
            return
        try:
            # Conexión RW dedicada del visor para los favoritos (ADR 0006,
            # Decisión 10): no toma index.lock y WAL serializa con el
            # indexador. Se abre aquí, en el hilo de UI y solo si hubo
            # catálogo que leer: sin ella los favoritos no persisten, así
            # que un fallo al abrirla sigue siendo un error de arranque,
            # con el mismo aviso y cierre que antes.
            tag_connection = connect_read_write(self._catalog_path)
        except (CatalogError, OSError) as exc:
            QMessageBox.critical(None, "foto", str(exc))
            self.close()
            QApplication.exit(1)
            return
        self.tag_connection = tag_connection
        # Con ``has_more`` la lista ya trae solo favoritas, así que basta
        # con que el vocabulario conozca ``fav``. Sin fase 2 la fase 1 es la
        # biblioteca completa y se mantiene el comportamiento de siempre:
        # no se activa ningún filtro.
        initial_filter = (
            parse_filter("#fav")
            if has_more and find_tag_in_catalog(FAVORITE_TAG, tags)
            else None
        )
        self._total_count = total
        self._has_more = has_more
        self.set_media_library(
            photos,
            tags=tags,
            media_libraries=media_libraries,
            initial_filter=initial_filter,
            filter_keys=(
                frozenset(photo.key for photo in photos)
                if initial_filter is not None
                else None
            ),
            filter_input="#fav" if initial_filter is not None else "",
            total_count=total,
            prepared=prepared,
        )
        if has_more:
            self.set_media_library_loading(True)
            self.status.set_pinned("cargando el resto de la biblioteca…")

    def _on_media_library_complete(
        self, remaining: list[MediaItem], prepared: PreparedPhotos | None = None
    ) -> None:
        """Fase 2 del arranque (A.3 + Fase B): funde el resto sin repoblar.

        Sin favoritas (``has_more`` era ``False``) la fase 1 ya era la
        biblioteca completa y aquí no se toca nada. Con cancelación tampoco.
        Si el populate de la fase 1 sigue en curso, el append y su
        preparación se dejan a ``_finish_populate`` para no solapar dos
        sesiones y no perder la selección que restaura su ``on_done``.
        """
        # Desviación C.1: con una sola fase ``_finish_two_phase_startup`` no
        # se llama, así que el token ``catalog`` se libera aquí. Con
        # cancelación ``clear()`` ya cubre el cierre; ``end`` es idempotente.
        if not self._has_more:
            self.activity.end("catalog")
        if self._load_cancelled or not self._has_more:
            return
        self._has_more = False
        self.status.set_pinned(f"filtro: {self._filter_input}" if self._filter_input else "")
        self._append_on_done = self._finish_two_phase_startup
        if self._populate_active:
            self._pending_append = list(remaining)
            self._pending_prepared = prepared
            return
        self.append_photos(remaining, prepared=prepared)
        if not self._populate_active:
            self._finish_two_phase_startup()

    def _finish_two_phase_startup(self) -> None:
        """Cierra el estado de carga cuando el append de la fase 2 terminó.

        Se difiere al ``on_done`` del populate por lotes para que la barra
        siga diciendo «cargando el resto…» mientras quedan ítems por
        insertar. El banner se recalcula con la biblioteca ya completa: con
        solo las favoritas de la fase 1 su recuento de fotos no visibles
        estaría incompleto (ADR 0010).
        """
        self._append_on_done = None
        self._refresh_library_banner(list(self.photos.values()))
        self.set_media_library_loading(False)
        self.activity.end("catalog")
        self._update_counts()

    def _on_media_library_failed(self, message: str) -> None:
        """Error fatal de arranque tras el show (T2.2, ADR 0011).

        Mismo mensaje y cierre con código 1 que el guard previo al show de
        antes; ahora llega por señal, ya con la ventana visible.
        """
        if self._load_cancelled:
            return
        self.set_media_library_loading(False)
        self.activity.end("catalog")
        QMessageBox.critical(None, "foto", message)
        self.close()
        QApplication.exit(1)

    # ------------------------------------------------------------------
    # Fase C — recarga de la biblioteca por filtro (mismo worker)
    # ------------------------------------------------------------------
    @staticmethod
    def _wait_loader(thread: QThread, aviso: str) -> None:
        """Espera acotada al hilo anterior sin bloquear el bucle de eventos.

        ``media_library_complete`` conecta a ``thread.quit`` con conexión automática
        y cruza de hilo: un ``wait()`` sin procesar eventos dejaría la señal
        encolada y expiraría el plazo. ``isRunning()`` solo decide cuánto bombear:
        Qt marca el hilo como ``Finishing`` antes de haber terminado su rutina de
        cierre (emite ``finished`` y ejecuta los borrados diferidos), así que puede
        devolver ``False`` mientras el worker todavía se está destruyendo. Por eso
        la espera **siempre** termina con ``wait()``, que sí garantiza el fin del
        hilo.
        """
        app = QApplication.instance()
        limite = time.monotonic() + 10
        while thread.isRunning() and time.monotonic() < limite:
            if app is not None:
                app.processEvents()
            time.sleep(0.001)
        restante = max(1, int((limite - time.monotonic()) * 1000))
        if not thread.wait(restante):
            logger.warning(aviso)

    def _reload_filter(self, expr: FilterExpr | None) -> None:
        """Cancela la consulta anterior y lanza el worker en modo filtro.

        El worker es el mismo del arranque: una sola conexión `mode=ro`, una
        sola fase y las señales de siempre. Las señales del worker cancelado
        se descartan por generación, así que nunca se entreguen parciales ni
        se sustituya el estado vigente.
        """
        self._filter_generation += 1
        self._filter_expected_generation = self._filter_generation
        self._filter_pending_expr = expr
        anterior = getattr(self, "_loader", None)
        hilo = getattr(self, "_loader_thread", None)
        if anterior is not None and hilo is not None:
            anterior.cancel()
            self._wait_loader(hilo, "el worker de filtro anterior no terminó en 10 s")
        self._filter_pending = True
        self._filter_previous_pinned = self.status._pinned
        # Texto e indicador son canales independientes (S4).
        self.status.set_pinned("estableciendo filtro…")
        self._begin_activity("filter")
        if not self._visible_count():
            self.set_media_library_loading(True)
        self._start_media_library_load(
            self.media_library_path, self._metadata_dir, filter_expr=expr, filter_mode=True
        )

    def _cancel_filter(self) -> None:
        """Corta la consulta en curso (Esc): queda vigente el filtro anterior."""
        loader = getattr(self, "_loader", None)
        thread = getattr(self, "_loader_thread", None)
        if loader is not None:
            loader.cancel()
        if thread is not None:
            self._wait_loader(thread, "el worker de filtro no terminó al cancelar")
        self._filter_generation += 1
        self._filter_pending = False
        self._filter_pending_expr = None
        self._end_activity("filter")
        self.set_media_library_loading(False)
        self.status.set_pinned(self._filter_previous_pinned)

    def _filter_slot_is_current(self) -> bool:
        """Ignora señales tardías de un worker cancelado o sustituido."""
        return (
            self._filter_pending
            and not self._load_cancelled
            and self._filter_generation == self._filter_expected_generation
        )

    def _on_filter_loaded(
        self, photos, tags, media_libraries, total, has_more, prepared=None
    ) -> None:
        """Resultado de la consulta: reemplaza por completo la biblioteca."""
        if not self._filter_slot_is_current():
            return
        self._filter_pending = False
        self._filter_expr = self._filter_pending_expr
        self._filter_input = self._filter_pending_input
        self.tag_catalog = tuple(tags)
        self._media_libraries = tuple(media_libraries)
        self._refresh_library_banner(photos)
        self._layout_content()
        self.set_photos(
            photos,
            filter_expr=self._filter_expr,
            filter_keys=(
                frozenset(photo.key for photo in photos)
                if self._filter_expr is not None
                else None
            ),
            filter_input=self._filter_input,
            total_count=total,
            prepared=prepared,
        )
        self.set_media_library_loading(False)
        self.status.set_pinned(
            f"filtro: {self._filter_input}" if self._filter_expr is not None else ""
        )
        self.status.clear_error()
        self._end_activity("filter")

    def _on_filter_complete(self, remaining, prepared=None) -> None:
        """Única emisión final: solo cierra el token si no hubo resultado."""
        if not self._filter_slot_is_current():
            return
        self._filter_pending = False
        self._end_activity("filter")

    def _on_filter_failed(self, message: str) -> None:
        """Fallo de la consulta: error visible y filtro anterior intacto."""
        if not self._filter_slot_is_current():
            return
        self._filter_pending = False
        self._filter_pending_expr = None
        self._end_activity("filter")
        self.set_media_library_loading(False)
        self.status.set_pinned(self._filter_previous_pinned)
        self.status.show_error(message)

    def _window_title(self) -> str:
        return f"foto — {self.media_library_path.name}"

    def closeEvent(self, event):
        # Cierre a mitad de carga o con miniaturas en vuelo (T2.6): mismo
        # apagado del trabajo en fondo que ``aboutToQuit`` —``Ctrl+q``,
        # ``:q`` y ⌘Q salen del bucle sin pasar por este evento—.
        self._shutdown_background_work()
        super().closeEvent(event)

    def _on_thumbnails_busy(self, busy: bool) -> None:
        """Traduce la ocupación agregada del servicio al token ``thumbnails``."""
        if busy:
            self.activity.begin("thumbnails")
        else:
            self.activity.end("thumbnails")

    def _on_thumbnail_loaded(self, key: str, image: QImage) -> None:
        pixmap = QPixmap.fromImage(image)
        if not pixmap.isNull():
            self.set_thumbnail(key, QIcon(pixmap))

    def _on_thumbnail_failed(self, key: str, message: str) -> None:
        logger.debug("Miniatura fallida para %s: %s", key, message)


def _activate_window(window, *, macos: bool) -> None:
    """Trata de llevar la ventana al frente, sin bloquear el hilo de UI (R6).

    ``raise_``/``activateWindow`` son locales y baratos; en macOS se añade
    una petición de activación vía ``osascript`` con ``QProcess.startDetached``
    —asíncrona, sin espera ni zombis— porque Cocoa no siempre atiende al
    ``activateWindow`` propio en el arranque. Se llama una sola vez tras
    ``show()``; fuera de macOS no se lanza ningún proceso.
    """
    window.raise_()
    window.activateWindow()
    if not macos:
        return
    QProcess.startDetached(
        "osascript",
        [
            "-e",
            (
                'tell application "System Events" to set frontmost of '
                f'(first process whose unix id is {os.getpid()}) to true'
            ),
        ],
    )


def main() -> None:
    args = _build_ui_parser().parse_args(sys.argv[1:])
    app = QApplication(sys.argv)
    app.setApplicationName("foto")
    # Icono de la app (dock de macOS incluido): se fija en la aplicación
    # antes de crear cualquier ventana, para que todas lo hereden.
    app.setWindowIcon(_app_icon())
    apply_theme(app)

    try:
        config, media_libraries, environment_warning = _resolve_before_dialog(args)
    except ConfigError as exc:
        QMessageBox.critical(None, "foto", str(exc))
        sys.exit(1)

    if not media_libraries:
        # Sin declaración: el diálogo de primera ejecución actúa sin config y
        # en ficheros v1 y v3 sin declaración (persiste una única entrada
        # default en v3); un fichero v2 sin declaración pide la edición a
        # mano (ADR 0010, decisión de este paso: el diálogo no se amplía a
        # v2).
        if config.version == 2 and config.config_path.exists():
            QMessageBox.critical(
                None,
                "foto",
                "La configuración (version = 2) no declara bibliotecas y la "
                "interfaz no puede escribirlas: decláralas a mano en "
                "'[[media_library]]' en config.toml.",
            )
            sys.exit(1)

        directory = QFileDialog.getExistingDirectory(
            None,
            "Seleccionar biblioteca",
            str(Path.home()),
        )
        if not directory:
            sys.exit(0)

        media_library_path = Path(directory).resolve()
        config = AppConfig(
            config_path=config.config_path,
            media_libraries=(
                MediaLibrary(
                    name=DEFAULT_MEDIA_LIBRARY_NAME,
                    path=media_library_path,
                    tier=DEFAULT_MEDIA_LIBRARY_TIER,
                ),
            ),
            version=3,
        )
        try:
            save_config(config)
        except (OSError, ConfigError) as exc:
            QMessageBox.critical(
                None,
                "foto",
                f"No se pudo guardar la configuración:\n{exc}",
            )
            sys.exit(1)

        media_libraries = config.media_libraries

    media_library_path = media_libraries[0].path

    try:
        metadata_dir = _resolve_metadata_dir(media_libraries, args)
    except (ConfigError, MediaLibraryError) as exc:
        QMessageBox.critical(None, "foto", f"Metainformación inválida: {exc}")
        sys.exit(1)

    try:
        window = MainWindow(
            media_library_path, config, metadata_dir,
            environment_warning=environment_warning,
        )
    except SystemExit:
        raise
    except (OSError, RuntimeError) as exc:
        QMessageBox.critical(None, "foto", str(exc))
        sys.exit(1)
    if sys.platform == "darwin":
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            window.setGeometry(screen.availableGeometry())
        window.show()
        QApplication.processEvents()
        _activate_window(window, macos=True)
    else:
        window.show()
        _activate_window(window, macos=False)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
