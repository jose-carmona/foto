"""Carga y escritura de configuración (v3, ADR 0001).

La declaración vigente es ``[[media_library]]`` en ``version = 3``. El lector
convierte los formatos antiguos —``[library].path`` en v1 y
``[[library.locations]]`` en v2— al leer, con un aviso único
(``AppConfig.legacy_warning``) y el escritor reescribe el bloque de
declaración al guardar, conservando el resto del fichero byte a byte.
"""

from __future__ import annotations

import logging
import os
import re
import tempfile

try:
    import tomllib
except ImportError:
    try:
        import tomli as tomllib  # type: ignore
    except ImportError:
        tomllib = None  # type: ignore
from dataclasses import dataclass, field, replace
from pathlib import Path

import platformdirs

VERSION_KEY = "version"
METADATA_SECTION = "metadata"
PATH_KEY = "path"
NAME_KEY = "name"
TIER_KEY = "tier"
LATEST_CONFIG_VERSION = 3

#: Sección vigente de la declaración de bibliotecas (ADR 0001, v3).
MEDIA_LIBRARY_SECTION = "media_library"

#: Sección y clave de los formatos antiguos (v1 y v2): solo los lee el
#: conversor de la fase de lectura heredada; el escritor ya no los produce.
LEGACY_LIBRARY_SECTION = "library"
LEGACY_LOCATIONS_KEY = "locations"

#: Nombre de la entrada que equivale a ``[library].path`` en v1 (formato
#: antiguo): la biblioteca preexistente es la principal.
DEFAULT_MEDIA_LIBRARY_NAME = "default"
#: Tier de compatibilidad de la entrada ``default`` de una config v1: gana
#: los desempates canónicos si luego se declara una biblioteca ``archive``.
DEFAULT_MEDIA_LIBRARY_TIER = "fast"
#: Únicos ``tier`` válidos en ``[[media_library]]`` (ADR 0010).
MEDIA_LIBRARY_TIERS = ("fast", "archive")

GEOCODING_SECTION = "geocoding"
ENABLED_KEY = "enabled"
ENDPOINT_KEY = "endpoint"
LANGUAGE_KEY = "language"
USER_AGENT_KEY = "user_agent"
REQUEST_INTERVAL_KEY = "request_interval_seconds"
TIMEOUT_KEY = "timeout_seconds"

#: Sección opt-in de la fase ``apple-import`` (ADR 0009, § 13).
APPLE_PHOTOS_SECTION = "apple_photos"

#: Endpoint por defecto del geocodificador inverso (ver ADR 0005).
DEFAULT_GEOCODING_ENDPOINT = "https://nominatim.openstreetmap.org/reverse"
#: Zona horaria/idioma por defecto de los lugares normalizados.
DEFAULT_GEOCODING_LANGUAGE = "es"
#: Política de Nominatim: máximo una petición por segundo.
DEFAULT_REQUEST_INTERVAL_SECONDS = 1.0
#: Timeout de red por defecto, en segundos.
DEFAULT_GEOCODING_TIMEOUT_SECONDS = 10.0


def _project_version() -> str:
    """Versión del paquete ``foto`` con respaldo al valor de ``pyproject``."""
    try:
        from importlib.metadata import version

        return version("foto")
    except Exception:  # noqa: BLE001 - cualquier fallo de metadatos cae aquí
        return "0.1.0"


#: User-Agent identificativo y honesto, exigido por la política de Nominatim.
DEFAULT_GEOCODING_USER_AGENT = f"foto/{_project_version()} (biblioteca personal en local)"


@dataclass(frozen=True)
class GeocodingSettings:
    """Sección ``[geocoding]``: servicio de geocodificación inversa."""

    enabled: bool = True
    endpoint: str = DEFAULT_GEOCODING_ENDPOINT
    language: str = DEFAULT_GEOCODING_LANGUAGE
    user_agent: str = DEFAULT_GEOCODING_USER_AGENT
    request_interval_seconds: float = DEFAULT_REQUEST_INTERVAL_SECONDS
    timeout_seconds: float = DEFAULT_GEOCODING_TIMEOUT_SECONDS


@dataclass(frozen=True)
class ApplePhotosSettings:
    """Sección ``[apple_photos]``: fase ``apple-import`` (ADR 0009, § 13).

    Opt-in y con una única clave: ``enabled`` (``false`` por defecto). Con
    ``false`` la fase se registra ``skipped`` aunque la raíz sea un paquete
    de Apple Photos; con ``true`` importa favoritos y personas. Sin flags
    nuevos: la detección de la fuente es por sufijo y la activación, por
    configuración.
    """

    enabled: bool = False


@dataclass(frozen=True)
class MediaLibrary:
    """Una biblioteca declarada en ``[[media_library]]`` (ADR 0010).

    ``name`` es su identidad estable (``path`` y ``tier`` pueden cambiar);
    ``path`` llega ya expandida y absoluta. ``tier`` (`fast`/`archive`) es la
    base de la futura política de emplazamiento.
    """

    name: str
    path: Path
    tier: str = DEFAULT_MEDIA_LIBRARY_TIER


@dataclass(frozen=True)
class AppConfig:
    """Configuración global de la aplicación (formato v3, ADR 0001).

    ``legacy_warning`` lleva el texto del aviso único de formato antiguo
    (v1/v2 convertido al leer): ``None`` si el fichero no declara biblioteca
    o ya está en ``version = 3``. Cada binario lo muestra una vez.
    """

    config_path: Path
    metadata_path: Path | None = None
    version: int = 1
    geocoding: GeocodingSettings = field(default_factory=GeocodingSettings)
    apple_photos: ApplePhotosSettings = field(default_factory=ApplePhotosSettings)
    media_libraries: tuple[MediaLibrary, ...] = ()
    legacy_warning: str | None = None


class ConfigError(Exception):
    """Error de configuración."""


def get_default_config_path() -> Path:
    """Ruta por defecto del fichero de configuración."""
    config_dir = Path(platformdirs.user_config_dir("foto"))
    return config_dir / "config.toml"


def resolve_config_path(config_path: Path | None = None) -> Path:
    """Resuelve la ruta del fichero de configuración con precedencia."""
    if config_path is not None:
        return Path(config_path).expanduser().resolve()

    env_config = os.environ.get("FOTO_CONFIG")
    if env_config:
        return Path(env_config).expanduser().resolve()

    return get_default_config_path().expanduser().resolve()


def _expand_path(value: str, base_dir: Path) -> Path:
    """Expande ruta relativa respecto al directorio base."""
    path = Path(value).expanduser()
    if path.is_absolute():
        return path.resolve()
    return (base_dir / path).resolve()


# Política de versión: un fichero sin ``version`` se trata como v1; v2
# introdujo ``[[library.locations]]`` (formato antiguo) y v3 introduce
# ``[[media_library]]`` (ADR 0001).
def _validate_version(data: dict[str, object]) -> int:
    """Valida ``version`` y devuelve la versión como entero."""
    if VERSION_KEY not in data:
        return 1

    version = data[VERSION_KEY]
    # bool es instancia de int en Python: se rechaza con comprobación exacta.
    if type(version) is not int:
        raise ConfigError(f"El campo '{VERSION_KEY}' debe ser un entero")
    if version < 1:
        raise ConfigError(f"La versión de la configuración no es válida: {version}")
    if version > LATEST_CONFIG_VERSION:
        raise ConfigError(
            f"La configuración usa la versión {version}, más nueva que la "
            f"soportada ({LATEST_CONFIG_VERSION}). Actualiza foto."
        )

    return version


def _validate_media_library_entries(
    raw_entries: object, base_dir: Path
) -> tuple[MediaLibrary, ...]:
    """Valida las entradas ``[[media_library]]`` y devuelve las bibliotecas.

    Un único validador para el formato vigente (v3) y para la conversión de
    la lista antigua de v2: ``name`` de texto no vacío y único, ``path`` de
    texto no vacío y sin esquema ``://``, expandida y absoluta y única entre
    entradas, y ``tier`` en fast/archive.
    """
    if raw_entries is None:
        return ()
    if not isinstance(raw_entries, list) or not all(
        isinstance(entry, dict) for entry in raw_entries
    ):
        raise ConfigError(
            f"'[[{MEDIA_LIBRARY_SECTION}]]' debe ser un array de tablas TOML"
        )

    media_libraries: list[MediaLibrary] = []
    seen_names: set[str] = set()
    seen_paths: set[Path] = set()
    for index, entry in enumerate(raw_entries, start=1):
        name = entry.get(NAME_KEY)
        if not isinstance(name, str) or not name.strip():
            raise ConfigError(
                f"La biblioteca {index} de '[[{MEDIA_LIBRARY_SECTION}]]' "
                f"debe tener un '{NAME_KEY}' de texto no vacío"
            )
        path_value = entry.get(PATH_KEY)
        if not isinstance(path_value, str) or not path_value.strip():
            raise ConfigError(
                f"La biblioteca '{name}' debe tener un '{PATH_KEY}' de texto no vacío"
            )
        if "://" in path_value:
            raise ConfigError(
                f"La biblioteca '{name}' usa una ruta con esquema "
                f"('{path_value}'): los volúmenes remotos no están soportados "
                "todavía; declara una ruta local"
            )
        tier = entry.get(TIER_KEY)
        if not isinstance(tier, str) or tier not in MEDIA_LIBRARY_TIERS:
            raise ConfigError(
                f"La biblioteca '{name}' debe tener un '{TIER_KEY}' de texto: "
                f"{' o '.join(MEDIA_LIBRARY_TIERS)}"
            )
        if name in seen_names:
            raise ConfigError(
                f"El nombre de biblioteca '{name}' está duplicado en "
                f"'[[{MEDIA_LIBRARY_SECTION}]]'"
            )
        path = _expand_path(path_value, base_dir)
        if path in seen_paths:
            raise ConfigError(
                f"La biblioteca '{name}' comparte ruta expandida con otra "
                f"({path}): las rutas deben ser únicas"
            )
        seen_names.add(name)
        seen_paths.add(path)
        media_libraries.append(MediaLibrary(name=name, path=path, tier=tier))

    return tuple(media_libraries)


def _convert_legacy_library_section(
    data: dict[str, object], base_dir: Path, version: int
) -> tuple[MediaLibrary, ...]:
    """Convierte la declaración antigua (v1/v2) a entradas ``[[media_library]]``.

    Formatos heredados (solo lectura, ADR 0001):

    - v1: ``[library].path`` equivale a una única entrada ``default`` (fast);
      la lista antigua es error con mensaje que sugiere subir la versión.
    - v2: la única sintaxis es ``[[library.locations]]`` (una entrada por
      elemento, conservando ``name``/``path``/``tier``); ``[library].path``
      suelto es error, con o sin lista.
    """
    section = data.get(LEGACY_LIBRARY_SECTION)
    if section is None:
        return ()

    if not isinstance(section, dict):
        raise ConfigError(
            f"La sección '[{LEGACY_LIBRARY_SECTION}]' debe ser una tabla TOML"
        )

    raw_locations = section.get(LEGACY_LOCATIONS_KEY)
    has_path = PATH_KEY in section

    if version < 2:
        if raw_locations is not None:
            raise ConfigError(
                "La lista '[[library.locations]]' solo es válida en "
                f"'{VERSION_KEY} = 2': sube la versión del fichero de configuración"
            )
        if not has_path:
            return ()
        path_value = section[PATH_KEY]
        if not isinstance(path_value, str):
            raise ConfigError(
                f"El campo '[{LEGACY_LIBRARY_SECTION}].{PATH_KEY}' debe ser texto"
            )
        return (
            MediaLibrary(
                name=DEFAULT_MEDIA_LIBRARY_NAME,
                path=_expand_path(path_value, base_dir),
                tier=DEFAULT_MEDIA_LIBRARY_TIER,
            ),
        )

    # version = 2: la única sintaxis de ubicaciones es la lista antigua.
    if raw_locations is None:
        if has_path:
            raise ConfigError(
                f"En '{VERSION_KEY} = 2' la única sintaxis de ubicaciones es "
                f"'[[{LEGACY_LIBRARY_SECTION}.{LEGACY_LOCATIONS_KEY}]]': "
                f"'[{LEGACY_LIBRARY_SECTION}].{PATH_KEY}' suelto no es válido"
            )
        return ()
    if not isinstance(raw_locations, list) or not all(
        isinstance(entry, dict) for entry in raw_locations
    ):
        raise ConfigError(
            f"'[[{LEGACY_LIBRARY_SECTION}.{LEGACY_LOCATIONS_KEY}]]' debe ser "
            "un array de tablas TOML"
        )
    if has_path:
        raise ConfigError(
            f"'[{LEGACY_LIBRARY_SECTION}].{PATH_KEY}' no puede convivir con "
            f"'[[{LEGACY_LIBRARY_SECTION}.{LEGACY_LOCATIONS_KEY}]]' "
            "(ambigüedad prohibida): en version = 2 declara las ubicaciones "
            "solo en la lista"
        )

    return _validate_media_library_entries(raw_locations, base_dir)


def _validate_declaration(
    data: dict[str, object], base_dir: Path, version: int
) -> tuple[tuple[MediaLibrary, ...], str | None]:
    """Valida la declaración según la versión y devuelve (entradas, aviso).

    - v3: ``[[media_library]]``; la sintaxis antigua en un fichero v3 es
      error (la ambigüedad está prohibida).
    - v1/v2: convierte el formato antiguo al leer (ADR 0001); el aviso único
      se rellena solo si el fichero declara biblioteca.
    """
    if version >= 3:
        if LEGACY_LIBRARY_SECTION in data:
            raise ConfigError(
                "La sintaxis antigua '[library]' / '[[library.locations]]' no "
                f"es válida en un fichero '{VERSION_KEY} = 3': declara las "
                f"bibliotecas en '[[{MEDIA_LIBRARY_SECTION}]]'"
            )
        return _validate_media_library_entries(
            data.get(MEDIA_LIBRARY_SECTION), base_dir
        ), None

    if MEDIA_LIBRARY_SECTION in data:
        raise ConfigError(
            f"'[[{MEDIA_LIBRARY_SECTION}]]' solo es válida en "
            f"'{VERSION_KEY} = 3': sube la versión del fichero de configuración"
        )
    media_libraries = _convert_legacy_library_section(data, base_dir, version)
    if not media_libraries:
        return (), None
    warning = (
        f"La configuración usa el formato antiguo ({VERSION_KEY} = {version}). "
        "Se ha leído y se reescribirá a "
        f"'{VERSION_KEY} = 3' ('[[{MEDIA_LIBRARY_SECTION}]]') en el próximo "
        "guardado."
    )
    return media_libraries, warning


def _validate_metadata_section(data: dict[str, object], base_dir: Path) -> Path | None:
    """Valida ``[metadata]`` (ADR 0008) y devuelve la ruta expandida o ``None``.

    La sección es opt-in: si no existe, la metainformación se deriva de la
    biblioteca. ``path`` admite ``~`` y rutas relativas al directorio del
    fichero de configuración, igual que ``[[media_library]].path``.
    """
    if METADATA_SECTION not in data:
        return None

    section = data[METADATA_SECTION]
    if not isinstance(section, dict):
        raise ConfigError(f"La sección '[{METADATA_SECTION}]' debe ser una tabla TOML")

    if PATH_KEY not in section:
        return None

    path_value = section[PATH_KEY]
    if not isinstance(path_value, str):
        raise ConfigError(f"El campo '[{METADATA_SECTION}].{PATH_KEY}' debe ser texto")
    if not path_value.strip():
        raise ConfigError(
            f"El campo '[{METADATA_SECTION}].{PATH_KEY}' no puede estar vacío"
        )

    return _expand_path(path_value, base_dir)


def _validate_geocoding_section(data: dict[str, object]) -> GeocodingSettings:
    """Valida ``[geocoding]`` y devuelve la configuración efectiva."""
    section = data.get(GEOCODING_SECTION)
    if section is None:
        return GeocodingSettings()
    if not isinstance(section, dict):
        raise ConfigError(f"La sección '[{GEOCODING_SECTION}]' debe ser una tabla TOML")

    settings = GeocodingSettings()
    if ENABLED_KEY in section:
        value = section[ENABLED_KEY]
        if type(value) is not bool:
            raise ConfigError(f"El campo '[{GEOCODING_SECTION}].{ENABLED_KEY}' debe ser booleano")
        settings = replace(settings, enabled=value)  # type: ignore[arg-type]
    if ENDPOINT_KEY in section:
        value = section[ENDPOINT_KEY]
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(f"El campo '[{GEOCODING_SECTION}].{ENDPOINT_KEY}' debe ser texto")
        settings = replace(settings, endpoint=value.strip())
    if LANGUAGE_KEY in section:
        value = section[LANGUAGE_KEY]
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(f"El campo '[{GEOCODING_SECTION}].{LANGUAGE_KEY}' debe ser texto")
        settings = replace(settings, language=value.strip())
    if USER_AGENT_KEY in section:
        value = section[USER_AGENT_KEY]
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(f"El campo '[{GEOCODING_SECTION}].{USER_AGENT_KEY}' debe ser texto")
        settings = replace(settings, user_agent=value.strip())
    if REQUEST_INTERVAL_KEY in section:
        value = section[REQUEST_INTERVAL_KEY]
        if type(value) not in (int, float) or value < 0:
            raise ConfigError(
                f"El campo '[{GEOCODING_SECTION}].{REQUEST_INTERVAL_KEY}' debe ser un número no negativo"
            )
        settings = replace(settings, request_interval_seconds=float(value))
    if TIMEOUT_KEY in section:
        value = section[TIMEOUT_KEY]
        if type(value) not in (int, float) or value <= 0:
            raise ConfigError(
                f"El campo '[{GEOCODING_SECTION}].{TIMEOUT_KEY}' debe ser un número positivo"
            )
        settings = replace(settings, timeout_seconds=float(value))
    return settings


def _validate_apple_photos_section(data: dict[str, object]) -> ApplePhotosSettings:
    """Valida ``[apple_photos]`` (ADR 0009, § 13) y devuelve la efectiva.

    Opt-in al estilo de la validación de geocodificación: errores explícitos
    de tipo; el canonical de ``save_config`` nunca la escribe.
    """
    section = data.get(APPLE_PHOTOS_SECTION)
    if section is None:
        return ApplePhotosSettings()
    if not isinstance(section, dict):
        raise ConfigError(f"La sección '[{APPLE_PHOTOS_SECTION}]' debe ser una tabla TOML")
    settings = ApplePhotosSettings()
    if ENABLED_KEY in section:
        value = section[ENABLED_KEY]
        if type(value) is not bool:
            raise ConfigError(
                f"El campo '[{APPLE_PHOTOS_SECTION}].{ENABLED_KEY}' debe ser booleano"
            )
        settings = replace(settings, enabled=value)  # type: ignore[arg-type]
    return settings


def load_config(config_path: Path | None = None) -> AppConfig:
    """Carga la configuración global, validando esquema y versión.

    Lee ``[[media_library]]`` en ``version = 3`` y convierte los formatos
    antiguos (v1 y v2, ADR 0001) al leer; el texto del aviso único llega en
    ``AppConfig.legacy_warning``.
    """
    resolved = resolve_config_path(config_path)
    if not resolved.exists():
        return AppConfig(config_path=resolved, version=1)

    data = _read_toml_file(resolved)
    version = _validate_version(data)
    media_libraries, legacy_warning = _validate_declaration(data, resolved.parent, version)
    metadata_path = _validate_metadata_section(data, resolved.parent)
    geocoding = _validate_geocoding_section(data)
    apple_photos = _validate_apple_photos_section(data)

    return AppConfig(
        config_path=resolved,
        metadata_path=metadata_path,
        version=version,
        geocoding=geocoding,
        apple_photos=apple_photos,
        media_libraries=media_libraries,
        legacy_warning=legacy_warning,
    )


def _read_toml_file(path: Path) -> dict[str, object]:
    """Lee un fichero TOML; un contenido inválido produce ``ConfigError``."""
    try:
        if tomllib is None:
            raise ConfigError("No hay soporte para leer TOML")
        with path.open("rb") as handle:
            return tomllib.load(handle)
    except ConfigError:
        raise
    except Exception as exc:
        raise ConfigError(f"No se pudo leer la configuración: {exc}") from exc


# ----------------------------------------------------------------------
# Escritura conservadora (C01) y serialización TOML (C06)
# ----------------------------------------------------------------------
def _escape_toml_string(value: str) -> str:
    """Devuelve ``value`` como literal TOML básico, escapado y entre comillas."""
    escapes = {
        "\\": "\\\\",
        '"': '\\"',
        "\b": "\\b",
        "\f": "\\f",
        "\n": "\\n",
        "\r": "\\r",
        "\t": "\\t",
    }
    pieces = []
    for char in value:
        escape = escapes.get(char)
        if escape is not None:
            pieces.append(escape)
        elif char < " " or char == "\x7f":
            pieces.append(f"\\u{ord(char):04x}")
        else:
            pieces.append(char)
    return '"' + "".join(pieces) + '"'


def _render_canonical() -> str:
    """Contenido completo para un fichero que aún no existe (v3, ADR 0001).

    El bloque de declaración va entero comentado para que el lector lo
    acepte como un fichero sin declaración.
    """
    return (
        f"{VERSION_KEY} = {LATEST_CONFIG_VERSION}\n"
        "\n"
        f"# [[{MEDIA_LIBRARY_SECTION}]]\n"
        f'# {NAME_KEY} = "principal"\n'
        f'# {PATH_KEY} = "/ruta/a/biblioteca"\n'
        f'# {TIER_KEY} = "fast"\n'
    )


def _declaration_header(line: str) -> str | None:
    """Clave del bloque de declaración en ``line``, o ``None``.

    Devuelve la clave del bloque de declaración antiguo —la sección v1 y la
    lista v2— o ``'media_library'`` cuando la línea es la cabecera del
    bloque (v1, v2 o v3); cadena vacía para cualquier otra cabecera de
    tabla y ``None`` para líneas que no son cabeceras.
    """
    head = line.strip().partition("#")[0].strip()
    if not (head.startswith("[") and head.endswith("]")):
        return None
    if head.startswith("[[") and head.endswith("]]"):
        inner = head[2:-2].strip()
    else:
        inner = head[1:-1].strip()
    if not inner or '"' in inner or "'" in inner:
        return ""
    known = (LEGACY_LIBRARY_SECTION, f"{LEGACY_LIBRARY_SECTION}.{LEGACY_LOCATIONS_KEY}", MEDIA_LIBRARY_SECTION)
    if inner in known:
        return inner
    return ""


def _declaration_block_v3(media_libraries: tuple[MediaLibrary, ...]) -> list[str]:
    """Líneas del bloque ``[[media_library]]`` para las entradas dadas.

    Cada entrada va separada de la siguiente por una línea en blanco (la
    última no lleva separador: el contexto decide lo que sigue).
    """
    block: list[str] = []
    for position, media_library in enumerate(media_libraries):
        if position > 0:
            block.append("\n")
        block.extend(
            (
                f"[[{MEDIA_LIBRARY_SECTION}]]\n",
                f"{NAME_KEY} = {_escape_toml_string(media_library.name)}\n",
                f"{PATH_KEY} = {_escape_toml_string(str(media_library.path))}\n",
                f"{TIER_KEY} = {_escape_toml_string(media_library.tier)}\n",
            )
        )
    return block


def _update_version_line(lines: list[str]) -> list[str]:
    """Actualiza la línea ``version`` del nivel raíz a ``version = 3``.

    Solo se toca la clave ``version`` del nivel raíz (antes de la primera
    cabecera de tabla). Si no existe, se inserta: antes de la primera
    cabecera si la hay, o al final del fichero si no. Un valor no entero
    (que la validación previa ya habría rechazado) produce ``ConfigError``.
    """
    for index, line in enumerate(lines):
        core = line
        eol = ""
        if line.endswith("\r\n"):
            eol = "\r\n"
            core = line[:-2]
        elif line.endswith("\n"):
            eol = "\n"
            core = line[:-1]

        head = core.strip().partition("#")[0].strip()
        if head.startswith("["):
            # Primera cabecera de tabla: el nivel raíz se acaba aquí.
            return (
                lines[:index]
                + [f"{VERSION_KEY} = {LATEST_CONFIG_VERSION}{eol}"]
                + lines[index:]
            )
        if not head:
            continue

        key_match = re.match(r"^(\s*version\s*=\s*)(.*)$", core)
        if key_match is None:
            continue
        value_match = re.match(r"^(\d+)(.*)$", key_match.group(2))
        if value_match is None:
            raise ConfigError(
                "No se pudo actualizar la configuración: la línea "
                f"'{VERSION_KEY}' tiene un formato inesperado"
            )
        return (
            lines[:index]
            + [
                (
                    f"{key_match.group(1)}{LATEST_CONFIG_VERSION}"
                    f"{value_match.group(2)}{eol}"
                )
            ]
            + lines[index + 1 :]
        )

    if lines and not lines[-1].endswith("\n"):
        lines = lines[:-1] + [lines[-1] + "\n"]
    return lines + [f"{VERSION_KEY} = {LATEST_CONFIG_VERSION}\n"]


def _rewrite_declaration_v3(text: str, config: AppConfig) -> str:
    """Reescribe el bloque de declaración a ``[[media_library]]`` (v3).

    Sustituye el bloque de declaración —``[library]`` / ``[[library.locations]]``
    en los formatos antiguos o ``[[media_library]]`` en v3— por las entradas
    de ``config.media_libraries`` y actualiza la línea ``version`` a 3. El resto
    del fichero se conserva byte a byte: comentarios, claves y secciones
    fuera del bloque no se tocan (C01). Si no hay bloque de declaración, se
    añade al final. Idempotente: dos aplicaciones seguidas dan el mismo
    resultado.
    """
    lines = _update_version_line(text.splitlines(keepends=True))
    if not lines:
        return _render_canonical()

    result: list[str] = []
    index = 0
    replaced = False
    while index < len(lines):
        header = _declaration_header(lines[index])
        if header is None or header == "":
            result.append(lines[index])
            index += 1
            continue

        # Bloque de declaración: cabecera y líneas propias hasta la siguiente
        # cabecera de tabla (de cualquier tipo). Los comentarios y claves del
        # bloque sustituido no se conservan; las líneas en blanco y los
        # comentarios posteriores a la última clave del bloque sí (separan
        # las secciones y documentan el resto del fichero).
        chunk = [lines[index]]
        index += 1
        while index < len(lines) and _declaration_header(lines[index]) is None:
            chunk.append(lines[index])
            index += 1
        trailing: list[str] = []
        while chunk:
            stripped = chunk[-1].strip()
            if stripped and not stripped.startswith("#"):
                break
            trailing.insert(0, chunk.pop())
        if not replaced:
            result.extend(_declaration_block_v3(config.media_libraries))
            replaced = True
        result.extend(trailing)

    if not replaced:
        # Sin bloque de declaración: se añade al final, como hacía el
        # escritor v1 con la sección.
        if result and not result[-1].endswith("\n"):
            result.append("\n")
        result.append("\n")
        result.extend(_declaration_block_v3(config.media_libraries))

    return "".join(result)


def _write_text_atomic(path: Path, content: str) -> None:
    """Persiste ``content`` con un temporal del mismo directorio y ``os.replace``."""
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=".config.", suffix=".tmp")
    tmp_path = Path(temporary)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            logging.getLogger(__name__).debug(
                "No se pudo limpiar el temporal", exc_info=True
            )


def save_config(config: AppConfig) -> None:
    """Guarda la configuración global de forma atómica y conservadora (v3).

    Escribe siempre ``version = 3`` con la declaración en ``[[media_library]]``
    (ADR 0001). Fichero nuevo o vacío: plantilla canónica comentada. Fichero
    existente: se reescribe solo el bloque de declaración —los formatos
    antiguos v1/v2 se convierten en el mismo guardado— y la línea ``version``;
    comentarios, claves desconocidas, secciones desconocidas, ``[metadata]``,
    ``[geocoding]`` y ``[apple_photos]`` se conservan byte a byte (C01). Con
    ``config.media_libraries`` vacía y fichero existente, no se toca nada: queda
    intacto, versión incluida. El contenido existente se valida antes de
    tocarlo (C02), el resultado se re-parsea (C06) y la escritura es atómica.
    """
    path = config.config_path
    path.parent.mkdir(parents=True, exist_ok=True)

    try:
        text = path.read_text(encoding="utf-8") if path.exists() else None
    except OSError as exc:
        reason = exc.strerror or type(exc).__name__
        raise ConfigError(f"No se pudo leer la configuración: {reason}") from exc

    if text is None or not text.strip():
        # Fichero nuevo: con entradas que escribir, el bloque real; sin
        # ellas, la plantilla canónica entera comentada.
        if config.media_libraries:
            content = (
                f"{VERSION_KEY} = {LATEST_CONFIG_VERSION}\n"
                "\n"
                + "".join(_declaration_block_v3(config.media_libraries))
            )
        else:
            content = _render_canonical()
        _write_text_atomic(path, content)
        return

    # Validar el contenido existente antes de tocarlo (C02).
    data = _read_toml_file(path)
    file_version = _validate_version(data)
    _validate_declaration(data, path.parent, file_version)
    _validate_metadata_section(data, path.parent)

    if not config.media_libraries:
        # Sin nada que escribir: intacto, versión incluida (conservador).
        return

    content = _rewrite_declaration_v3(text, config)

    # Defensa adicional (C06): el resultado debe seguir siendo TOML válido.
    try:
        if tomllib is None:
            raise ConfigError("No hay soporte para escribir TOML")
        tomllib.loads(content)
    except ConfigError:
        raise
    except Exception as exc:
        raise ConfigError(
            f"No se pudo actualizar la configuración: {exc}"
        ) from exc

    _write_text_atomic(path, content)
