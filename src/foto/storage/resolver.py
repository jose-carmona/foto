"""Resolución de bibliotecas y metainformación compartida por los binarios.

Con el ADR 0010 cada raíz declarada es una biblioteca, declarada en el
fichero de configuración —``[[media_library]]`` en v3 (ADR 0001); los
formatos antiguos ``[library].path`` (v1) y ``[[library.locations]]`` (v2)
se convierten al leer— y ``resolve_media_libraries()`` es su única lectura.
La enmienda del ADR 0008 (2026-12-06) añade el entorno: ``FOTO_MEDIA_LIBRARY``
declara **una** biblioteca que se **añade** a las declaradas, y la variable
heredada ``FOTO_LIBRARY`` se lee con la misma semántica y un aviso único
(``LEGACY_ENVIRONMENT_LIBRARY``); definidas las dos, manda la nueva y el
aviso menciona la ignorada. No existe ``--library``.

La cadena de metainformación del ADR 0008 no cambia en niveles
(``--metadata`` → ``FOTO_METADATA`` → ``[metadata].path``) y gana la regla
del default: con una sola biblioteca declarada, ``<biblioteca>/.foto``; con
varias y sin override, error explícito (ambigüedad prohibida). Reglas duras
aplicadas por biblioteca: la metainformación no puede caer dentro de una
biblioteca ``archive`` ni de un paquete de Apple Photos (ADR 0009).
"""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from foto.core.errors import MediaLibraryError
from foto.core.scanner import is_apple_photos_library
from foto.storage.config import (
    DEFAULT_MEDIA_LIBRARY_NAME,
    DEFAULT_MEDIA_LIBRARY_TIER,
    ConfigError,
    MediaLibrary,
    load_config,
)
from foto.storage.media_library import FOTO_DIR_NAME

#: Fuente vigente (enmienda del ADR 0008, 2026-12-06): declara **una**
#: biblioteca que se añade a las declaradas en config.
ENVIRONMENT_MEDIA_LIBRARY = "FOTO_MEDIA_LIBRARY"
#: Fuente heredada: se lee con la misma semántica y un aviso (ya no es error).
LEGACY_ENVIRONMENT_LIBRARY = "FOTO_LIBRARY"
ENVIRONMENT_METADATA = "FOTO_METADATA"

ORIGIN_OPTION = "option"
ORIGIN_ENVIRONMENT = "environment"
ORIGIN_CONFIG = "config"
ORIGIN_DEFAULT = "default"

__all__ = [
    "DEFAULT_MEDIA_LIBRARY_NAME",
    "DEFAULT_MEDIA_LIBRARY_TIER",
    "ENVIRONMENT_MEDIA_LIBRARY",
    "ENVIRONMENT_METADATA",
    "LEGACY_ENVIRONMENT_LIBRARY",
    "ORIGIN_CONFIG",
    "ORIGIN_DEFAULT",
    "ORIGIN_ENVIRONMENT",
    "ORIGIN_OPTION",
    "MediaLibrary",
    "MediaLibraryResolution",
    "MetadataResolution",
    "resolve_media_libraries",
    "resolve_metadata_dir",
]


@dataclass(frozen=True)
class MediaLibraryResolution:
    """Resultado de la lectura de la declaración de bibliotecas (ADR 0008).

    ``media_libraries`` es la lista resultante: las declaradas en
    ``config.toml`` más la que aporta el entorno (``FOTO_MEDIA_LIBRARY``, o la
    heredada ``FOTO_LIBRARY``), si procede. ``warning`` lleva el texto del
    aviso único (variable heredada leída o ignorada): ``None`` si no hay
    aviso; cada binario lo muestra una vez, al estilo del ``legacy_warning``
    de config.
    """

    media_libraries: tuple[MediaLibrary, ...]
    warning: str | None = None


@dataclass(frozen=True)
class MetadataResolution:
    """Directorio de metainformación y nivel de precedencia del que procede."""

    metadata_dir: Path | None
    origin: str | None


def _validated_metadata_dir(path: Path, origin: str) -> Path:
    """Comprueba que la ruta de metainformación, si existe, sea un directorio.

    Si no existe no se crea aquí: lo inicializa el bootstrap de
    ``storage/catalog.py``. Existe y no es un directorio es un error
    explícito, con la ruta y el origen de la cadena.
    """
    if path.exists() and not path.is_dir():
        raise MediaLibraryError(
            f"La ruta de metainformación (origen {origin}) existe y no es un "
            f"directorio: {path}"
        )
    return path


def _media_library_from_environment(
    path_value: str, declared: tuple[MediaLibrary, ...]
) -> MediaLibrary:
    """Construye la biblioteca que declara el entorno (enmienda del ADR 0008).

    Mismas validaciones que una entrada de ``[[media_library]]``: ruta
    expandida y absoluta, y nombre único. El nombre se deriva del basename de
    la ruta; si colisiona con una declarada, ``ConfigError`` con el mensaje
    de config. Si la ruta ya está declarada, no se llama aquí (el llamador
    compara la ruta antes).
    """
    resolved = Path(path_value).expanduser().resolve()
    name = resolved.name or DEFAULT_MEDIA_LIBRARY_NAME
    for media_library in declared:
        if media_library.name == name:
            raise ConfigError(
                f"El nombre de biblioteca '{name}' está duplicado: la variable "
                f"{ENVIRONMENT_MEDIA_LIBRARY} declara una biblioteca cuyo "
                "nombre ya existe en '[[media_library]]'; usa otro nombre o "
                "otra ruta"
            )
    return MediaLibrary(
        name=name, path=resolved, tier=DEFAULT_MEDIA_LIBRARY_TIER
    )


def _path_already_declared(path_value: str, declared: tuple[MediaLibrary, ...]) -> bool:
    """¿La ruta del entorno, expandida y absoluta, ya está declarada?"""
    resolved = Path(path_value).expanduser().resolve()
    return any(media_library.path == resolved for media_library in declared)


def resolve_media_libraries(
    config_path: Path | None = None,
    *,
    environment: Mapping[str, str] | None = None,
) -> MediaLibraryResolution:
    """Lee la declaración de bibliotecas desde config y el entorno (ADR 0008).

    ``[[media_library]]`` de ``config.toml`` es la base; ``FOTO_MEDIA_LIBRARY``
    declara **una** biblioteca que se **añade** a esa lista (con las mismas
    validaciones que una entrada de config). La variable heredada
    ``FOTO_LIBRARY`` se lee con la misma semántica y un aviso único cuando la
    nueva no está definida; definidas las dos, manda la nueva y el aviso
    menciona la ignorada. Si la ruta del entorno ya está declarada, no se
    añade nada y no hay aviso. Sin declaración ni entorno, la lista queda
    vacía; los formatos antiguos de config (``[library].path`` en v1 y
    ``[[library.locations]]`` en v2) se convierten al leer (ADR 0001).
    """
    sources = os.environ if environment is None else environment
    declared = load_config(config_path).media_libraries

    env_value = sources.get(ENVIRONMENT_MEDIA_LIBRARY)
    legacy_value = sources.get(LEGACY_ENVIRONMENT_LIBRARY)
    warning: str | None = None
    if env_value:
        if _path_already_declared(env_value, declared):
            return MediaLibraryResolution(declared, None)
        candidate = _media_library_from_environment(env_value, declared)
        if legacy_value:
            warning = (
                f"La variable {ENVIRONMENT_MEDIA_LIBRARY} tiene prioridad y la "
                f"heredada {LEGACY_ENVIRONMENT_LIBRARY} se ignora: declara "
                "bibliotecas con '[[media_library]]' de config.toml o "
                f"{ENVIRONMENT_MEDIA_LIBRARY}."
            )
        return MediaLibraryResolution(
            (*declared, candidate), warning
        )
    if legacy_value:
        if _path_already_declared(legacy_value, declared):
            return MediaLibraryResolution(declared, None)
        candidate = _media_library_from_environment(legacy_value, declared)
        warning = (
            f"La variable {LEGACY_ENVIRONMENT_LIBRARY} es un formato heredado "
            f"y se lee como la vigente: usa {ENVIRONMENT_MEDIA_LIBRARY} "
            "o '[[media_library]]' de config.toml."
        )
        return MediaLibraryResolution(
            (*declared, candidate), warning
        )
    return MediaLibraryResolution(declared, None)


def resolve_metadata_dir(
    media_libraries: Sequence[MediaLibrary],
    metadata: Path | None = None,
    *,
    config_path: Path | None = None,
    environment: Mapping[str, str] | None = None,
) -> MetadataResolution:
    """Aplica la precedencia del ADR 0008 para la metainformación.

    ``--metadata`` → ``FOTO_METADATA`` → ``[metadata].path`` de ``config.toml``
    → ``<única biblioteca declarada>/.foto``. Con varias bibliotecas y sin
    override es ``ConfigError``: la ambigüedad está prohibida (ADR 0010).
    Vive en este módulo junto a la declaración: es el único sitio con la
    precedencia. El directorio por defecto es el único derivado de las
    bibliotecas.

    Reglas duras (por biblioteca): el resultado —sea cual sea su origen— no
    puede caer dentro de una biblioteca ``tier = "archive"`` ni de un paquete
    de Apple Photos (ADR 0009); el fallo es ``MediaLibraryError`` con la acción
    sugerida, sin fallback automático.
    """
    frozen_media_libraries = tuple(media_libraries)
    resolution = _resolve_metadata_origin(
        frozen_media_libraries,
        metadata,
        config_path=config_path,
        environment=environment,
    )
    return _enforce_media_library_rules(frozen_media_libraries, resolution)


def _resolve_metadata_origin(
    media_libraries: tuple[MediaLibrary, ...],
    metadata: Path | None,
    *,
    config_path: Path | None,
    environment: Mapping[str, str] | None,
) -> MetadataResolution:
    """La cadena de precedencia del ADR 0008, sin reglas de bibliotecas."""
    if metadata is not None:
        resolved = _validated_metadata_dir(
            Path(metadata).expanduser().resolve(), ORIGIN_OPTION
        )
        return MetadataResolution(resolved, ORIGIN_OPTION)

    sources = os.environ if environment is None else environment
    override = sources.get(ENVIRONMENT_METADATA)
    if override:
        resolved = _validated_metadata_dir(
            Path(override).expanduser().resolve(), ORIGIN_ENVIRONMENT
        )
        return MetadataResolution(resolved, ORIGIN_ENVIRONMENT)

    config = load_config(config_path)
    if config.metadata_path is not None:
        resolved = _validated_metadata_dir(
            config.metadata_path, ORIGIN_CONFIG
        )
        return MetadataResolution(resolved, ORIGIN_CONFIG)

    if len(media_libraries) == 1:
        return MetadataResolution(
            media_libraries[0].path / FOTO_DIR_NAME, ORIGIN_DEFAULT
        )
    if not media_libraries:
        raise ConfigError(
            "No hay bibliotecas declaradas: decláralas en "
            "'[[media_library]]' de config.toml (los formatos antiguos "
            "'[library].path' y '[[library.locations]]' se convierten al leer)"
        )
    raise ConfigError(
        "Con varias bibliotecas declaradas la metainformación debe "
        "concretarse: usa --metadata PATH, FOTO_METADATA o [metadata].path "
        "en config.toml"
    )


def _enforce_media_library_rules(
    media_libraries: tuple[MediaLibrary, ...], resolution: MetadataResolution
) -> MetadataResolution:
    """Reglas duras por biblioteca (ADR 0009 y ADR 0010).

    Compara el directorio resultante (expandido y resuelto, sea cual sea su
    origen) contra cada biblioteca declarada. No hay fallback automático: si
    no hay ruta externa explícita, el error exige proporcionarla.
    """
    directory = resolution.metadata_dir
    if directory is None:
        return resolution
    resolved_dir = Path(directory).expanduser().resolve()
    for media_library in media_libraries:
        root = media_library.path
        inside = resolved_dir == root or resolved_dir.is_relative_to(root)
        if not inside:
            continue
        if media_library.tier == "archive":
            raise MediaLibraryError(
                f"La metainformación (origen {resolution.origin}) no puede "
                f"vivir en la biblioteca de archivo '{media_library.name}' ({root}): "
                "reubícala con --metadata PATH, FOTO_METADATA o [metadata].path"
            )
        if is_apple_photos_library(root):
            raise MediaLibraryError(
                f"La biblioteca '{media_library.name}' es un paquete de Apple "
                "Photos y la metainformación (origen "
                f"{resolution.origin}) no puede vivir dentro de él: usa "
                "--metadata PATH, FOTO_METADATA o [metadata].path apuntando "
                "a una ruta fuera del paquete"
            )
    return resolution
