"""Modelo de los ficheros JSON de transferencia y validación pura (ADR 0007).

Los dataclasses representan los dos formatos de los ficheros
(``foto/tags`` y ``foto/places``). La versión vigente es la **2** (las
entradas usan la clave ``media`` y ``counts.media``); el lector acepta la
**1** con aviso (clave ``photo`` y ``counts.photos``), y una versión más
nueva que la soportada aborta. Las funciones de aquí son puras: convierten
el modelo a ``dict`` serializable, el ``dict`` a texto JSON determinista y
validan los valores contra las reglas del formato (hash bien formado,
``kind``/``source``/``status`` del dominio, ``region`` en rango y versión de
formato conocida al leer). Ninguna toca disco ni SQL: eso es trabajo de
``exporter`` e ``importer``.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from foto.core.errors import TransferError

#: Valores de la cabecera ``format`` de cada fichero (congelados).
TAGS_FORMAT = "foto/tags"
PLACES_FORMAT = "foto/places"

#: Versión vigente del formato de los ficheros (v2, ADR 0007 fase del
#: 2026-12-06). El lector acepta también la 1 con aviso; cambiarla exige
#: migrar el lector (ADR 0007, Decisión 3).
FORMAT_VERSION = 2
#: Versiones que el lector acepta: la vigente y la anterior.
SUPPORTED_FORMAT_VERSIONS = (1, 2)

_HASH_PATTERN = re.compile(r"^sha256:[0-9a-f]{64}$")

#: Dominios del catálogo que el fichero debe respetar (ADR 0006 + ADR 0007).
TAG_KINDS = frozenset({"system", "person", "place", "event", "free"})
ASSIGNMENT_SOURCES = frozenset({"manual", "ml", "import"})
ASSIGNMENT_STATUSES = frozenset({"confirmed", "suggested", "rejected"})

Region = tuple[float, float, float, float]


@dataclass(frozen=True)
class TagEntry:
    """Etiqueta del fichero ``tags.json``.

    ``normalized`` es la referencia estable: las asignaciones apuntan a ella,
    nunca al ``id`` AUTOINCREMENT (varía entre bibliotecas).
    """

    name: str
    normalized: str
    kind: str
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class AssignmentEntry:
    """Asignación foto–etiqueta tal como viaja en el fichero.

    ``tag`` es el ``name_normalized`` de la etiqueta; ``region`` es ``None``
    (foto completa) o ``(x, y, w, h)`` en ``[0, 1]`` con ``w, h > 0``.
    ``source`` y ``status`` se conservan tal cual para trazabilidad; al
    importar, la fila nace ``source='import'`` (ADR 0007, Decisión 8).
    """

    photo: str
    tag: str
    source: str
    status: str
    confidence: float | None
    region: Region | None
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class TagsFile:
    """Contenido íntegro de un ``tags.json`` (sin la cabecera serializada).

    ``format_version`` es la versión leída del fichero (la vigente al
    escribir): el CLI la usa para el aviso único de formato antiguo.
    """

    generated_at: str
    tags: tuple[TagEntry, ...]
    assignments: tuple[AssignmentEntry, ...]
    format_version: int = FORMAT_VERSION


@dataclass(frozen=True)
class PlaceEntry:
    """Lugar resuelto de una foto para ``places.json``.

    Solo viajan filas con ``place_status='ok'``; ``address`` es el objeto
    ``address`` íntegro de Nominatim parseado, o ``None`` si el JSON del
    catálogo no parseó (se avisa, nunca se aborta).
    """

    photo: str
    country: str | None
    country_code: str | None
    state: str | None
    city: str | None
    municipality: str | None
    display_name: str | None
    address: dict[str, object] | None
    resolved_at: str | None


@dataclass(frozen=True)
class PlacesFile:
    """Contenido íntegro de un ``places.json``."""

    generated_at: str
    places: tuple[PlaceEntry, ...]
    format_version: int = FORMAT_VERSION


# ----------------------------------------------------------------------
# Serialización pura: dataclass -> dict -> texto JSON determinista
# ----------------------------------------------------------------------
def region_to_value(region: Region | None) -> list[float] | None:
    """Región del modelo a JSON: ``null`` o ``[x, y, w, h]``."""
    return None if region is None else [region[0], region[1], region[2], region[3]]


def tags_file_to_dict(data: TagsFile) -> dict[str, object]:
    """``TagsFile`` al dict exacto del formato ``foto/tags`` v2."""
    return {
        "format": TAGS_FORMAT,
        "version": FORMAT_VERSION,
        "generated_at": data.generated_at,
        "counts": {"tags": len(data.tags), "assignments": len(data.assignments)},
        "tags": [
            {
                "name": tag.name,
                "normalized": tag.normalized,
                "kind": tag.kind,
                "created_at": tag.created_at,
                "updated_at": tag.updated_at,
            }
            for tag in data.tags
        ],
        "assignments": [
            {
                "media": assignment.photo,
                "tag": assignment.tag,
                "source": assignment.source,
                "status": assignment.status,
                "confidence": assignment.confidence,
                "region": region_to_value(assignment.region),
                "created_at": assignment.created_at,
                "updated_at": assignment.updated_at,
            }
            for assignment in data.assignments
        ],
    }


def places_file_to_dict(data: PlacesFile) -> dict[str, object]:
    """``PlacesFile`` al dict exacto del formato ``foto/places`` v2."""
    return {
        "format": PLACES_FORMAT,
        "version": FORMAT_VERSION,
        "generated_at": data.generated_at,
        "counts": {"media": len(data.places)},
        "places": [
            {
                "media": place.photo,
                "country": place.country,
                "country_code": place.country_code,
                "state": place.state,
                "city": place.city,
                "municipality": place.municipality,
                "display_name": place.display_name,
                "address": place.address,
                "resolved_at": place.resolved_at,
            }
            for place in data.places
        ],
    }


def serialize_json(payload: dict[str, object]) -> str:
    """Serializa un fichero con las convenciones del formato (ADR 0007).

    UTF-8, ``indent=2``, ``ensure_ascii=False`` y terminado en ``\\n``. El
    orden determinista lo aportan los dicts en inserción y las tuplas ya
    ordenadas del modelo, no ``sort_keys``.
    """
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


# ----------------------------------------------------------------------
# Validación pura (compartida con el futuro import)
# ----------------------------------------------------------------------
def validate_media_hash(value: object) -> str | None:
    """Devuelve un mensaje si el valor no es un hash ``sha256:<64 hex>``."""
    if not isinstance(value, str) or _HASH_PATTERN.match(value) is None:
        return f"hash de foto mal formado: {value!r} (se espera 'sha256:<64 hex>')"
    return None


def validate_tag_kind(value: object) -> str | None:
    if not isinstance(value, str) or value not in TAG_KINDS:
        return f"kind de etiqueta fuera de rango: {value!r}"
    return None


def validate_assignment_source(value: object) -> str | None:
    if not isinstance(value, str) or value not in ASSIGNMENT_SOURCES:
        return f"source de asignación fuera de rango: {value!r}"
    return None


def validate_assignment_status(value: object) -> str | None:
    if not isinstance(value, str) or value not in ASSIGNMENT_STATUSES:
        return f"status de asignación fuera de rango: {value!r}"
    return None


def validate_confidence(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return f"confidence no es numérico: {value!r}"
    if not 0.0 <= float(value) <= 1.0:
        return f"confidence fuera de rango [0, 1]: {value!r}"
    return None


def validate_region(value: object) -> str | None:
    """Valida ``region``: ``None`` o ``(x, y, w, h)`` en ``[0, 1]``, ``w, h > 0``."""
    if value is None:
        return None
    if not isinstance(value, tuple) or len(value) != 4:
        return f"región mal formada: {value!r} (se espera null o [x, y, w, h])"
    x, y, w, h = value
    for name, coordinate in (("x", x), ("y", y)):
        if not isinstance(coordinate, (int, float)) or isinstance(coordinate, bool):
            return f"coordenada {name} de la región no es numérica: {coordinate!r}"
        if not 0.0 <= float(coordinate) <= 1.0:
            return f"coordenada {name} de la región fuera de rango [0, 1]: {coordinate!r}"
    for name, size in (("w", w), ("h", h)):
        if not isinstance(size, (int, float)) or isinstance(size, bool):
            return f"tamaño {name} de la región no es numérico: {size!r}"
        if not 0.0 < float(size) <= 1.0:
            return f"tamaño {name} de la región fuera de rango (0, 1]: {size!r}"
    return None


def validate_tags_file(data: TagsFile) -> list[str]:
    """Valida un ``TagsFile`` completo contra el formato; devuelve problemas.

    Devuelve la lista completa de problemas (vacía si es válido) para que el
    llamador decida: la exportación aborta con cualquiera y el import
    validará el fichero entero antes de escribir nada (ADR 0007, Decisión 5).
    """
    problems: list[str] = []
    for tag in data.tags:
        message = validate_tag_kind(tag.kind)
        if message is not None:
            problems.append(f"etiqueta {tag.normalized!r}: {message}")
    for assignment in data.assignments:
        prefix = f"asignación de {assignment.tag!r} a {assignment.photo!r}"
        for message in (
            validate_media_hash(assignment.photo),
            validate_assignment_source(assignment.source),
            validate_assignment_status(assignment.status),
            validate_confidence(assignment.confidence),
            validate_region(assignment.region),
        ):
            if message is not None:
                problems.append(f"{prefix}: {message}")
    return problems


def validate_places_file(data: PlacesFile) -> list[str]:
    """Valida un ``PlacesFile`` completo contra el formato; devuelve problemas."""
    problems: list[str] = []
    for place in data.places:
        message = validate_media_hash(place.photo)
        if message is not None:
            problems.append(message)
    return problems


def require_valid_tags_file(data: TagsFile) -> None:
    """Lanza ``TransferError`` si el ``TagsFile`` viola el formato."""
    problems = validate_tags_file(data)
    if problems:
        raise TransferError(
            "El fichero de etiquetas viola el formato: " + "; ".join(problems)
        )


def require_valid_places_file(data: PlacesFile) -> None:
    """Lanza ``TransferError`` si el ``PlacesFile`` viola el formato."""
    problems = validate_places_file(data)
    if problems:
        raise TransferError(
            "El fichero de lugares viola el formato: " + "; ".join(problems)
        )


# ----------------------------------------------------------------------
# Lectura: dict del fichero -> modelo, con validación completa
# ----------------------------------------------------------------------
def _check_file_header(payload: object, expected_format: str) -> tuple[str, int]:
    """Valida la cabecera (formato y versión conocidos) y devuelve ``(generated_at, versión)``.

    Acepta la versión vigente y la anterior (v1, ADR 0007 fase del
    2026-12-06); un fichero de versión más nueva que el binario aborta con
    un mensaje claro, con el mismo criterio que el catálogo (ADR 0007,
    Decisión 5).
    """
    if not isinstance(payload, dict):
        raise TransferError("El fichero no es un objeto JSON")
    if payload.get("format") != expected_format:
        raise TransferError(
            f"Formato desconocido: {payload.get('format')!r} "
            f"(se espera {expected_format!r})"
        )
    version = payload.get("version")
    if not isinstance(version, int) or isinstance(version, bool):
        raise TransferError("El fichero no declara una 'version' entera")
    if version > FORMAT_VERSION:
        raise TransferError(
            f"El fichero usa {expected_format} versión {version}, más nueva que "
            f"la soportada ({FORMAT_VERSION}). Actualiza foto antes de importar."
        )
    if version not in SUPPORTED_FORMAT_VERSIONS:
        raise TransferError(f"Versión de formato desconocida: {version}")
    generated_at = payload.get("generated_at")
    if not isinstance(generated_at, str) or not generated_at:
        raise TransferError("El fichero no declara un 'generated_at' de texto")
    return generated_at, version


def _required_text(payload: dict[str, object], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value:
        raise TransferError(f"El campo '{key}' debe ser un texto no vacío")
    return value


def _optional_text(payload: dict[str, object], key: str) -> str | None:
    value = payload.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise TransferError(f"El campo '{key}' debe ser texto o null")
    return value


def _region_from_value(value: object) -> Region | None:
    """``region`` del JSON a tupla del modelo, con los problemas del formato."""
    if value is None:
        return None
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        raise TransferError(f"Región mal formada: {value!r} (se espera null o [x, y, w, h])")
    if any(isinstance(coordinate, bool) or not isinstance(coordinate, (int, float)) for coordinate in value):
        raise TransferError(f"Región con coordenadas no numéricas: {value!r}")
    region: Region = (float(value[0]), float(value[1]), float(value[2]), float(value[3]))
    message = validate_region(region)
    if message is not None:
        raise TransferError(message)
    return region


def tags_file_from_dict(payload: object) -> TagsFile:
    """Construye y valida un ``TagsFile`` desde el dict del fichero.

    Valida el fichero completo antes de devolverlo (formato y versión
    conocidos, hashes bien formados, ``kind``/``source``/``status``/``region``
    en rango y referencias ``tag`` presentes en la sección ``tags`` del
    propio fichero): un fichero inválido aborta sin escribir nada. La v1 usa
    la clave ``photo`` en las entradas y la v2 la clave ``media`` (el modelo
    es el mismo; la versión viaja en ``format_version``).
    """
    generated_at, version = _check_file_header(payload, TAGS_FORMAT)
    assert isinstance(payload, dict)  # garantizado por _check_file_header
    hash_key = "media" if version == 2 else "photo"
    raw_tags = payload.get("tags")
    if not isinstance(raw_tags, list):
        raise TransferError("La sección 'tags' no es una lista")
    tags: list[TagEntry] = []
    for raw in raw_tags:
        if not isinstance(raw, dict):
            raise TransferError("Una entrada de 'tags' no es un objeto")
        kind = _required_text(raw, "kind")
        message = validate_tag_kind(kind)
        if message is not None:
            raise TransferError(message)
        tags.append(
            TagEntry(
                name=_required_text(raw, "name"),
                normalized=_required_text(raw, "normalized"),
                kind=kind,
                created_at=_required_text(raw, "created_at"),
                updated_at=_required_text(raw, "updated_at"),
            )
        )

    raw_assignments = payload.get("assignments")
    if not isinstance(raw_assignments, list):
        raise TransferError("La sección 'assignments' no es una lista")
    assignments: list[AssignmentEntry] = []
    for raw in raw_assignments:
        if not isinstance(raw, dict):
            raise TransferError("Una entrada de 'assignments' no es un objeto")
        source = _required_text(raw, "source")
        status = _required_text(raw, "status")
        confidence = raw.get("confidence")
        message = validate_confidence(confidence)
        if message is not None:
            raise TransferError(message)
        assignments.append(
            AssignmentEntry(
                photo=_required_text(raw, hash_key),
                tag=_required_text(raw, "tag"),
                source=source,
                status=status,
                confidence=None if confidence is None else float(confidence),
                region=_region_from_value(raw.get("region")),
                created_at=_required_text(raw, "created_at"),
                updated_at=_required_text(raw, "updated_at"),
            )
        )

    data = TagsFile(
        generated_at=generated_at,
        tags=tuple(tags),
        assignments=tuple(assignments),
        format_version=version,
    )
    require_valid_tags_file(data)
    problems = validate_tags_references(data)
    if problems:
        raise TransferError(
            "El fichero de etiquetas viola el formato: " + "; ".join(problems)
        )
    return data


def validate_tags_references(data: TagsFile) -> list[str]:
    """Cada asignación debe referenciar una etiqueta de la sección ``tags``."""
    known = {tag.normalized for tag in data.tags}
    return [
        f"la asignación referencia una etiqueta ausente de la sección 'tags': {assignment.tag!r}"
        for assignment in data.assignments
        if assignment.tag not in known
    ]


def places_file_from_dict(payload: object) -> PlacesFile:
    """Construye y valida un ``PlacesFile`` desde el dict del fichero.

    La v1 usa la clave ``photo`` en las entradas y la v2 la clave ``media``
    (la versión viaja en ``format_version``).
    """
    generated_at, version = _check_file_header(payload, PLACES_FORMAT)
    assert isinstance(payload, dict)  # garantizado por _check_file_header
    hash_key = "media" if version == 2 else "photo"
    raw_places = payload.get("places")
    if not isinstance(raw_places, list):
        raise TransferError("La sección 'places' no es una lista")
    places: list[PlaceEntry] = []
    problems: list[str] = []
    for raw in raw_places:
        if not isinstance(raw, dict):
            raise TransferError("Una entrada de 'places' no es un objeto")
        photo = _required_text(raw, hash_key)
        message = validate_media_hash(photo)
        if message is not None:
            problems.append(message)
            continue
        address = raw.get("address")
        if address is not None and not isinstance(address, dict):
            raise TransferError("El campo 'address' debe ser un objeto o null")
        places.append(
            PlaceEntry(
                photo=photo,
                country=_optional_text(raw, "country"),
                country_code=_optional_text(raw, "country_code"),
                state=_optional_text(raw, "state"),
                city=_optional_text(raw, "city"),
                municipality=_optional_text(raw, "municipality"),
                display_name=_optional_text(raw, "display_name"),
                address=address,
                resolved_at=_optional_text(raw, "resolved_at"),
            )
        )
    data = PlacesFile(
        generated_at=generated_at, places=tuple(places), format_version=version
    )
    require_valid_places_file(data)
    if problems:
        raise TransferError(
            "El fichero de lugares viola el formato: " + "; ".join(problems)
        )
    return data
