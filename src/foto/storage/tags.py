"""Etiquetas del catálogo: normalización, lectura y escritura (ADR 0006).

El catálogo SQLite es la fuente de verdad de las etiquetas y los favoritos.
Módulo sin Qt: la ventana consume sus funciones y nunca ejecuta SQL. Las
asignaciones están ligadas al hash de contenido y nunca se trasladan entre
hashes; ``fav`` es la única etiqueta de sistema y se resuelve siempre por
``kind='system'``, jamás por ``id`` (los ``AUTOINCREMENT`` varían entre
bibliotecas).

La unicidad la garantiza el esquema (``INSERT OR IGNORE``/``UPDATE OR
IGNORE``), no el código. Las operaciones de escritura son transacciones
mínimas con commit inmediato, para no retrasar los checkpoints ni bloquear
los lotes del indexador más de lo inevitable. Las asignaciones llegan a la
UI con su región proporcional cuando la tienen (ADR 0006, Decisión 7).
"""

from __future__ import annotations

import re
import sqlite3
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from foto.core.errors import CatalogError, TagError

#: Nombre de la etiqueta de sistema del favorito.
FAVORITE_TAG = "fav"

#: Región proporcional sobre la imagen orientada: ``(x, y, w, h)`` en [0, 1].
#: Definido aquí, sin Qt, para que datos y reglas puras compartan el tipo.
Region = tuple[float, float, float, float]

_WHITESPACE = re.compile(r"\s+")


@dataclass(frozen=True)
class Tag:
    """Etiqueta existente en el catálogo."""

    id: int
    name: str
    kind: str
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class TagAssignment:
    """Asignación foto–etiqueta tal como viaja a la UI.

    ``region`` llega de ``media_tags`` (ADR 0006, Decisión 7, revisión de
    2026-11-24): ``None`` para la foto completa, cuatro reales para el
    rectángulo. Se añade al final del ``dataclass`` para no romper los
    constructores positionales existentes.
    """

    media_hash: str
    tag_id: int
    tag_name: str
    kind: str
    source: str
    status: str
    region: Region | None = None


# ----------------------------------------------------------------------
# Normalización (ADR 0006, Decisión 5)
# ----------------------------------------------------------------------
def normalize_tag_name(name: str) -> str:
    """Normaliza un nombre de etiqueta: NFC + casefold + espacios + strip.

    Sin plegar acentos: ``año 2024`` y ``AÑO 2024`` son la misma etiqueta,
    pero ``año 2024`` y ``anio 2024`` no (el plegado fusionaría personas
    distintas; ``ñ`` es letra). Rechaza el vacío y el solo espacios.
    """
    normalized = unicodedata.normalize("NFC", name).casefold()
    normalized = _WHITESPACE.sub(" ", normalized).strip()
    if not normalized:
        raise TagError("El nombre de la etiqueta no puede quedar vacío")
    return normalized


# ----------------------------------------------------------------------
# Plegado de acentos del filtro (D6, enmienda de ADR 0006 del 2026-11-29)
# ----------------------------------------------------------------------
#: Tabla finita y explícita ``ord(c) -> base sin acento`` para la comparación
#: del filtro. No altera la identidad de las etiquetas (Decisión 5); la misma
#: tabla servirá en Fase B para generar los ``REPLACE`` de la consulta SQL,
#: sin funciones SQLite personalizadas ni columnas nuevas.
ACCENT_FOLD_TABLE: dict[int, str] = {
    ord("á"): "a",
    ord("à"): "a",
    ord("ä"): "a",
    ord("â"): "a",
    ord("ã"): "a",
    ord("å"): "a",
    ord("é"): "e",
    ord("è"): "e",
    ord("ë"): "e",
    ord("ê"): "e",
    ord("í"): "i",
    ord("ì"): "i",
    ord("ï"): "i",
    ord("î"): "i",
    ord("ó"): "o",
    ord("ò"): "o",
    ord("ö"): "o",
    ord("ô"): "o",
    ord("õ"): "o",
    ord("ú"): "u",
    ord("ù"): "u",
    ord("ü"): "u",
    ord("û"): "u",
    ord("ñ"): "n",
    ord("ç"): "c",
}


def fold_accents(text: str) -> str:
    """Pliega los acentos de ``text`` para la comparación del filtro (D6).

    Aplica ``casefold()`` y ``str.translate(ACCENT_FOLD_TABLE)``: no colapsa
    espacios y no consulta ``unicodedata`` en tiempo de ejecución. Solo vive
    en el camino del filtro; la identidad de las etiquetas no cambia.
    """
    return text.casefold().translate(ACCENT_FOLD_TABLE)


def normalize_filter_term(name: str) -> str:
    """Normaliza un término de etiqueta o lugar del filtro (D6).

    Reutiliza ``normalize_tag_name`` (NFC + casefold + espacios colapsados,
    sin plegar) y después pliega los acentos solo para la comparación del
    filtro: ``año`` sigue siendo distinto de ``anio`` en el catálogo.
    """
    return fold_accents(normalize_tag_name(name))


# ----------------------------------------------------------------------
# Lectura (conexión de solo lectura del visor o cualquier otra)
# ----------------------------------------------------------------------
def list_tags(connection: sqlite3.Connection) -> list[Tag]:
    """Devuelve todas las etiquetas, por orden de creación."""
    rows = connection.execute(
        "SELECT id, name, kind, created_at, updated_at FROM tags ORDER BY id"
    ).fetchall()
    return [_tag_from_row(row) for row in rows]


def find_tag_by_name(connection: sqlite3.Connection, name: str) -> Tag | None:
    """Resuelve una etiqueta por su nombre normalizado, o ``None``."""
    normalized = normalize_tag_name(name)
    row = connection.execute(
        "SELECT id, name, kind, created_at, updated_at FROM tags "
        "WHERE name_normalized = ?",
        (normalized,),
    ).fetchone()
    return _tag_from_row(row) if row is not None else None


def favorite_tag(connection: sqlite3.Connection) -> Tag:
    """Devuelve la etiqueta de sistema ``fav``, resuelta por ``kind``.

    Jamás por ``id``. La migración la garantiza; su ausencia es un error
    del catálogo, no un estado normal.
    """
    row = connection.execute(
        "SELECT id, name, kind, created_at, updated_at FROM tags "
        "WHERE kind = 'system'"
    ).fetchone()
    if row is None:
        raise TagError("El catálogo no tiene la etiqueta de sistema 'fav'")
    return _tag_from_row(row)


def assignments_by_hash(
    connection: sqlite3.Connection,
) -> dict[str, tuple[TagAssignment, ...]]:
    """Asignaciones por hash, para cargar en memoria al arrancar.

    Una entrada por hash con asignaciones; los hashes sin asignaciones no
    aparecen. Contar ``confirmed`` + ``suggested`` (jamás ``rejected``) es
    regla de presentación, no de la consulta. La región viaja en la misma
    consulta y el ``id`` desempata el orden de las caras de una misma persona.
    """
    rows = connection.execute(
        "SELECT pt.id, pt.media_hash, pt.tag_id, t.name, t.kind, pt.source, "
        "pt.status, pt.region_x, pt.region_y, pt.region_w, pt.region_h "
        "FROM media_tags pt JOIN tags t ON t.id = pt.tag_id "
        "ORDER BY pt.media_hash, t.name, pt.id"
    ).fetchall()
    grouped: dict[str, list[TagAssignment]] = {}
    for row in rows:
        media_hash = str(row["media_hash"])
        grouped.setdefault(media_hash, []).append(
            TagAssignment(
                media_hash=media_hash,
                tag_id=int(row["tag_id"]),
                tag_name=str(row["name"]),
                kind=str(row["kind"]),
                source=str(row["source"]),
                status=str(row["status"]),
                region=_region_from_row(row),
            )
        )
    return {media_hash: tuple(items) for media_hash, items in grouped.items()}


def _region_from_row(row: sqlite3.Row) -> Region | None:
    """Las cuatro columnas juntas, o ``None`` (todo-o-nada del esquema)."""
    if row["region_x"] is None:
        return None
    return (
        float(row["region_x"]),
        float(row["region_y"]),
        float(row["region_w"]),
        float(row["region_h"]),
    )


def _tag_from_row(row: sqlite3.Row) -> Tag:
    return Tag(
        id=int(row["id"]),
        name=str(row["name"]),
        kind=str(row["kind"]),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


# ----------------------------------------------------------------------
# Escritura (conexión RW dedicada y acotada del visor, ADR 0006 Decisión 10)
# ----------------------------------------------------------------------
def connect_read_write(path: Path) -> sqlite3.Connection:
    """Abre la conexión RW dedicada del visor, acotada a ``tags``/``media_tags``.

    No toma ``index.lock``: WAL y ``busy_timeout`` (5 s) serializan con los
    lotes del indexador. Nunca crea el fichero: el visor exige un catálogo
    ya migrado por ``foto-index``.
    """
    try:
        connection = sqlite3.connect(
            f"{path.as_uri()}?mode=rw", uri=True, timeout=5.0
        )
    except sqlite3.Error as exc:
        raise CatalogError(f"No se pudo abrir el catálogo: {exc}") from exc
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        connection.execute("PRAGMA journal_mode = WAL")
    except sqlite3.Error as exc:
        connection.close()
        raise CatalogError(f"No se pudo configurar SQLite: {exc}") from exc
    return connection


def assign_tag(
    connection: sqlite3.Connection,
    media_hash: str,
    tag: Tag,
    *,
    now: str,
) -> None:
    """Asigna la etiqueta a la foto completa (región NULL).

    La fila existente es el estado: confirmar una sugerencia actualiza la
    misma fila sin pisar ``source`` (queda el origen: sugerida por ML,
    confirmada por humano) ni ``created_at`` (cuándo se sugirió). Una fila
    ``rejected`` no se revive: reactivarla es borrarla, decisión explícita
    del usuario.
    """
    _assert_not_rejected(connection, media_hash, tag.id)
    try:
        cursor = connection.execute(
            "UPDATE OR IGNORE media_tags SET status = 'confirmed', "
            "updated_at = ? WHERE media_hash = ? AND tag_id = ? "
            "AND region_x IS NULL AND region_y IS NULL "
            "AND region_w IS NULL AND region_h IS NULL",
            (now, media_hash, tag.id),
        )
        if cursor.rowcount == 0:
            connection.execute(
                "INSERT OR IGNORE INTO media_tags "
                "(media_hash, tag_id, source, status, created_at, updated_at) "
                "VALUES (?, ?, 'manual', 'confirmed', ?, ?)",
                (media_hash, tag.id, now, now),
            )
        connection.commit()
    except sqlite3.Error as exc:
        connection.rollback()
        raise CatalogError(f"No se pudo escribir la asignación: {exc}") from exc


def unassign_tag(
    connection: sqlite3.Connection,
    media_hash: str,
    tag: Tag,
) -> bool:
    """Quita la asignación completa (región NULL); devuelve si existía."""
    try:
        cursor = connection.execute(
            "DELETE FROM media_tags WHERE media_hash = ? AND tag_id = ? "
            "AND region_x IS NULL AND region_y IS NULL "
            "AND region_w IS NULL AND region_h IS NULL",
            (media_hash, tag.id),
        )
        connection.commit()
    except sqlite3.Error as exc:
        connection.rollback()
        raise CatalogError(f"No se pudo quitar la asignación: {exc}") from exc
    return cursor.rowcount > 0


def toggle_favorite(
    connection: sqlite3.Connection,
    media_hash: str,
    *,
    now: str,
) -> bool:
    """Conmuta la asignación de ``fav`` en la foto; devuelve el nuevo estado.

    ``fav`` se resuelve por ``kind='system'``, jamás por ``id``. El
    conmutado borra la asignación completa (región NULL) sea cual sea su
    estado y, si no existía, la crea ``manual``/``confirmed`` en una única
    transacción. Si la fila que se quita venía importada
    (``source='import'``, ADR 0009), la decisión del dueño de no tenerla
    deja rastro como fila ``manual``/``rejected``: sin ella, la siguiente
    pasada de ``apple-import`` recrearía el favorito que el dueño acaba de
    quitar. Borrar la fila ``rejected`` la reactiva, como el resto de
    etiquetas (ADR 0006).
    """
    fav = favorite_tag(connection)
    try:
        row = connection.execute(
            "SELECT source, status FROM media_tags WHERE media_hash = ? AND tag_id = ? "
            "AND region_x IS NULL AND region_y IS NULL "
            "AND region_w IS NULL AND region_h IS NULL",
            (media_hash, fav.id),
        ).fetchone()
        cursor = connection.execute(
            "DELETE FROM media_tags WHERE media_hash = ? AND tag_id = ? "
            "AND region_x IS NULL AND region_y IS NULL "
            "AND region_w IS NULL AND region_h IS NULL",
            (media_hash, fav.id),
        )
        favored = False
        if cursor.rowcount == 0:
            connection.execute(
                "INSERT OR IGNORE INTO media_tags "
                "(media_hash, tag_id, source, status, created_at, updated_at) "
                "VALUES (?, ?, 'manual', 'confirmed', ?, ?)",
                (media_hash, fav.id, now, now),
            )
            favored = True
        elif row is not None and str(row["status"]) == "rejected":
            # Borrar la fila rechazada la reactiva (ADR 0006): nace la
            # asignación manual del dueño.
            connection.execute(
                "INSERT OR IGNORE INTO media_tags "
                "(media_hash, tag_id, source, status, created_at, updated_at) "
                "VALUES (?, ?, 'manual', 'confirmed', ?, ?)",
                (media_hash, fav.id, now, now),
            )
            favored = True
        elif row is not None and str(row["source"]) == "import":
            # Quitar un favorito importado deja la decisión del dueño
            # como fila rechazada, para que la importación no la reviva.
            connection.execute(
                "INSERT INTO media_tags "
                "(media_hash, tag_id, source, status, created_at, updated_at) "
                "VALUES (?, ?, 'manual', 'rejected', ?, ?)",
                (media_hash, fav.id, now, now),
            )
        connection.commit()
    except sqlite3.Error as exc:
        connection.rollback()
        raise CatalogError(f"No se pudo conmutar el favorito: {exc}") from exc
    return favored


def _assert_not_rejected(
    connection: sqlite3.Connection, media_hash: str, tag_id: int
) -> None:
    """Bloquea asignar sobre una fila ``rejected`` de foto completa."""
    row = connection.execute(
        "SELECT status FROM media_tags WHERE media_hash = ? AND tag_id = ? "
        "AND region_x IS NULL AND region_y IS NULL "
        "AND region_w IS NULL AND region_h IS NULL",
        (media_hash, tag_id),
    ).fetchone()
    if row is not None and str(row["status"]) == "rejected":
        raise TagError(
            "La etiqueta fue rechazada en esa foto: borrar la fila "
            "'rejected' la reactiva"
        )
