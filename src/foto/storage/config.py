"""Carga y escritura de configuración."""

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
LIBRARY_SECTION = "library"
LOCATIONS_KEY = "locations"
METADATA_SECTION = "metadata"
PATH_KEY = "path"
NAME_KEY = "name"
TIER_KEY = "tier"
LATEST_CONFIG_VERSION = 2

#: Nombre de la única ubicación que equivale a ``[library].path`` en v1
#: (ADR 0010): la biblioteca preexistente es la principal.
DEFAULT_LOCATION_NAME = "default"
#: Tier de compatibilidad de la ubicación ``default`` de una config v1: gana
#: los desempates canónicos si luego se declara una ubicación ``archive``.
DEFAULT_LOCATION_TIER = "fast"
#: Únicos ``tier`` válidos en ``[[library.locations]]`` (ADR 0010).
LOCATION_TIERS = ("fast", "archive")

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
class Location:
    """Una ubicación declarada de la biblioteca (ADR 0010).

    ``name`` es su identidad estable (``path`` y ``tier`` pueden cambiar);
    ``path`` llega ya expandida y absoluta. ``tier`` (`fast`/`archive`) es la
    base de la futura política de emplazamiento.
    """

    name: str
    path: Path
    tier: str = DEFAULT_LOCATION_TIER


@dataclass(frozen=True)
class AppConfig:
    """Configuración global de la aplicación."""

    config_path: Path
    library_path: Path | None = None
    metadata_path: Path | None = None
    version: int = 1
    geocoding: GeocodingSettings = field(default_factory=GeocodingSettings)
    apple_photos: ApplePhotosSettings = field(default_factory=ApplePhotosSettings)
    locations: tuple[Location, ...] = ()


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
# introduce ``[[library.locations]]`` (ADR 0010).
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


def _validate_library_section(
    data: dict[str, object], base_dir: Path, version: int
) -> tuple[Path | None, tuple[Location, ...]]:
    """Valida ``[library]`` según la versión y devuelve (path, ubicaciones).

    - v1: ``[library].path`` es una única ubicación ``default`` (se resuelve
      en el llamador); ``[[library.locations]]`` es error con mensaje que
      sugiere subir la versión.
    - v2: la única sintaxis de ubicaciones es ``[[library.locations]]``
      (nombres no vacíos y únicos, ``tier`` fast/archive, rutas expandidas
      únicas); ``[library].path`` suelto es error, con o sin lista.
    """
    if LIBRARY_SECTION not in data:
        return None, ()

    section = data[LIBRARY_SECTION]
    if not isinstance(section, dict):
        raise ConfigError(f"La sección '[{LIBRARY_SECTION}]' debe ser una tabla TOML")

    raw_locations = section.get(LOCATIONS_KEY)
    has_path = PATH_KEY in section

    if version < 2:
        if raw_locations is not None:
            raise ConfigError(
                "La lista '[[library.locations]]' solo es válida en "
                f"'{VERSION_KEY} = 2': sube la versión del fichero de configuración"
            )
        if not has_path:
            return None, ()
        path_value = section[PATH_KEY]
        if not isinstance(path_value, str):
            raise ConfigError(f"El campo '[{LIBRARY_SECTION}].{PATH_KEY}' debe ser texto")
        return _expand_path(path_value, base_dir), ()

    # version >= 2: la única sintaxis de ubicaciones es la lista.
    if raw_locations is None:
        if has_path:
            raise ConfigError(
                f"En '{VERSION_KEY} = 2' la única sintaxis de ubicaciones es "
                f"'[[{LIBRARY_SECTION}.{LOCATIONS_KEY}]]': '[{LIBRARY_SECTION}]."
                f"{PATH_KEY}' suelto no es válido"
            )
        return None, ()
    if not isinstance(raw_locations, list) or not all(
        isinstance(entry, dict) for entry in raw_locations
    ):
        raise ConfigError(
            f"'[[{LIBRARY_SECTION}.{LOCATIONS_KEY}]]' debe ser un array de tablas TOML"
        )
    if has_path:
        raise ConfigError(
            f"'[{LIBRARY_SECTION}].{PATH_KEY}' no puede convivir con "
            f"'[[{LIBRARY_SECTION}.{LOCATIONS_KEY}]]' (ambigüedad prohibida): "
            "en version = 2 declara las ubicaciones solo en la lista"
        )

    locations: list[Location] = []
    seen_names: set[str] = set()
    seen_paths: set[Path] = set()
    for index, entry in enumerate(raw_locations, start=1):
        name = entry.get(NAME_KEY)
        if not isinstance(name, str) or not name.strip():
            raise ConfigError(
                f"La ubicación {index} de '[[{LIBRARY_SECTION}.{LOCATIONS_KEY}]]' "
                f"debe tener un '{NAME_KEY}' de texto no vacío"
            )
        path_value = entry.get(PATH_KEY)
        if not isinstance(path_value, str) or not path_value.strip():
            raise ConfigError(
                f"La ubicación '{name}' debe tener un '{PATH_KEY}' de texto no vacío"
            )
        if "://" in path_value:
            raise ConfigError(
                f"La ubicación '{name}' usa una ruta con esquema "
                f"('{path_value}'): los volúmenes remotos no están soportados "
                "todavía; declara una ruta local"
            )
        tier = entry.get(TIER_KEY)
        if not isinstance(tier, str) or tier not in LOCATION_TIERS:
            raise ConfigError(
                f"La ubicación '{name}' debe tener un '{TIER_KEY}' de texto: "
                f"{' o '.join(LOCATION_TIERS)}"
            )
        if name in seen_names:
            raise ConfigError(
                f"El nombre de ubicación '{name}' está duplicado en "
                f"'[[{LIBRARY_SECTION}.{LOCATIONS_KEY}]]'"
            )
        path = _expand_path(path_value, base_dir)
        if path in seen_paths:
            raise ConfigError(
                f"La ubicación '{name}' comparte ruta expandida con otra "
                f"({path}): las rutas deben ser únicas"
            )
        seen_names.add(name)
        seen_paths.add(path)
        locations.append(Location(name=name, path=path, tier=tier))

    return None, tuple(locations)


def _validate_metadata_section(data: dict[str, object], base_dir: Path) -> Path | None:
    """Valida ``[metadata]`` (ADR 0008) y devuelve la ruta expandida o ``None``.

    La sección es opt-in: si no existe, la metainformación se deriva de la
    biblioteca. ``path`` admite ``~`` y rutas relativas al directorio del
    fichero de configuración, igual que ``[library].path``.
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
    """Carga la configuración global, validando esquema y versión."""
    resolved = resolve_config_path(config_path)
    if not resolved.exists():
        return AppConfig(config_path=resolved, library_path=None, version=1)

    data = _read_toml_file(resolved)
    version = _validate_version(data)
    library_path, locations = _validate_library_section(data, resolved.parent, version)
    metadata_path = _validate_metadata_section(data, resolved.parent)
    geocoding = _validate_geocoding_section(data)
    apple_photos = _validate_apple_photos_section(data)

    # ADR 0010: en v1, ``[library].path`` equivale a una única ubicación
    # ``default`` (fast): la biblioteca preexistente es la principal.
    if version < 2 and library_path is not None and not locations:
        locations = (
            Location(
                name=DEFAULT_LOCATION_NAME,
                path=library_path,
                tier=DEFAULT_LOCATION_TIER,
            ),
        )

    return AppConfig(
        config_path=resolved,
        library_path=library_path,
        metadata_path=metadata_path,
        version=version,
        geocoding=geocoding,
        apple_photos=apple_photos,
        locations=locations,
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


def _render_canonical(version: int, library_path: Path | None) -> str:
    """Contenido completo para un fichero que aún no existe."""
    lines = [f"{VERSION_KEY} = {version}", "", f"[{LIBRARY_SECTION}]"]
    if library_path is not None:
        lines.append(f"{PATH_KEY} = {_escape_toml_string(str(library_path))}")
    else:
        lines.append(f'# {PATH_KEY} = "/ruta/a/biblioteca"')
    return "\n".join(lines) + "\n"


def _table_name(line: str) -> str | None:
    """Nombre de la tabla declarada en la línea, o ``None`` si no es cabecera.

    Las subtablas (``[library.x]``), los arrays de tablas y las cabeceras con
    claves entre comillas devuelven cadena vacía: no son ``[library]``.
    """
    head = line.strip().partition("#")[0].strip()
    if not (head.startswith("[") and head.endswith("]")):
        return None
    inner = head.lstrip("[").rstrip("]").strip()
    if not inner or '"' in inner or "'" in inner or "." in inner:
        return ""
    return inner


def _path_line_details(line: str) -> tuple[str, str] | None:
    """Fin de línea y comentario final de una línea ``path``, si es esa clave."""
    stripped = line.strip()
    if not re.match(r"^path\s*=", stripped):
        return None

    remainder = re.sub(r"^\s*path\s*=\s*", "", stripped, count=1)
    if remainder.startswith('"'):
        match = re.match(r'"(?:[^"\\]|\\.)*"', remainder)
        end_of_value = match.end() if match else 0
    elif remainder.startswith("'"):
        end_of_value = remainder.find("'", 1) + 1
    else:
        end_of_value = 0

    if end_of_value <= 0:
        raise ConfigError(f"El campo '[{LIBRARY_SECTION}].{PATH_KEY}' debe ser texto")

    tail = remainder[end_of_value:].strip()
    if tail and not tail.startswith("#"):
        raise ConfigError("No se pudo actualizar la configuración: la clave "
                          f"'{PATH_KEY}' tiene un formato inesperado")

    eol = ""
    if line.endswith("\r\n"):
        eol = "\r\n"
    elif line.endswith("\n"):
        eol = "\n"
    return eol, (f"  {tail}" if tail else "")


def _update_library_path(text: str, library_path: Path | None) -> str:
    """Reescribe solo ``[library].path`` y conserva el resto del contenido.

    Comentarios, claves desconocidas, secciones desconocidas y el formato del
    resto del fichero no se tocan. Si la sección no existe, se añade al final;
    si existe sin ``path``, la clave se inserta tras la cabecera.
    """
    if library_path is not None:
        active_value = _escape_toml_string(str(library_path))
    else:
        active_value = ""

    def new_line(eol: str = "\n", trailing: str = "") -> str:
        if library_path is not None:
            return f"{PATH_KEY} = {active_value}{trailing}{eol}"
        return f"# {PATH_KEY} = \"/ruta/a/biblioteca\"{eol}"

    lines = text.splitlines(keepends=True)
    if not lines:
        return _render_canonical(1, library_path)

    result: list[str] = []
    section_found = False
    in_library = False
    replaced = False
    insert_at: int | None = None
    header_ends_open = False

    for line in lines:
        name = _table_name(line)
        if name is not None:
            in_library = name == LIBRARY_SECTION
            if in_library:
                if section_found:
                    raise ConfigError(
                        "No se pudo actualizar la configuración: la sección "
                        f"'[{LIBRARY_SECTION}]' está duplicada"
                    )
                section_found = True
                insert_at = len(result) + 1
                header_ends_open = not line.endswith("\n")
            result.append(line)
            continue

        if in_library and not replaced:
            details = _path_line_details(line)
            if details is not None:
                line_eol, trailing = details
                if library_path is not None:
                    result.append(f"{PATH_KEY} = {active_value}{trailing}{line_eol}")
                else:
                    result.append(f"# {PATH_KEY} = \"/ruta/a/biblioteca\"{line_eol}")
                replaced = True
                continue

        result.append(line)

    if section_found and not replaced:
        if insert_at is None:  # pragma: no cover - invariante de estructura
            raise ConfigError("No se pudo actualizar la configuración")
        body = new_line()
        if header_ends_open:
            body = "\n" + body
        result.insert(insert_at, body)
    elif not section_found:
        if not result[-1].endswith("\n"):
            result.append("\n")
        result.append("\n")
        result.append(f"[{LIBRARY_SECTION}]\n")
        result.append(new_line())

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
    """Guarda la configuración global de forma atómica y conservadora.

    Si el fichero ya existe, solo se actualiza ``[library].path``: comentarios,
    claves y secciones desconocidas se conservan tal cual (C01). ``[metadata]``
    (ADR 0008) nunca se escribe ni reordena: es opt-in y se edita a mano. Un
    fichero existente inválido o con versión incompatible produce ``ConfigError``
    en lugar de sobrescribirse silenciosamente (C02). Acepta ``version = 2``
    (ADR 0010): rehúsa escribir ``[library].path`` en cualquier fichero v2
    (con o sin ``[[library.locations]]``) y, sin nada que escribir, deja el
    fichero v2 intacto: en v2 las ubicaciones se editan a mano y el diálogo
    de primera ejecución persiste solo en ficheros v1.
    """
    path = config.config_path
    path.parent.mkdir(parents=True, exist_ok=True)

    if config.version >= 2 and config.library_path is not None:
        raise ConfigError(
            "No se puede escribir '[library].path' en un fichero "
            f"'{VERSION_KEY} = 2': las ubicaciones se declaran solo en "
            "'[[library.locations]]', editadas a mano"
        )

    canonical = _render_canonical(config.version, config.library_path)
    content = canonical

    try:
        text = path.read_text(encoding="utf-8") if path.exists() else None
    except OSError as exc:
        reason = exc.strerror or type(exc).__name__
        raise ConfigError(f"No se pudo leer la configuración: {reason}") from exc

    if text is not None and text.strip():
        # Validar el contenido existente antes de tocarlo.
        data = _read_toml_file(path)
        file_version = _validate_version(data)
        _validate_library_section(data, path.parent, file_version)
        _validate_metadata_section(data, path.parent)
        if file_version >= 2:
            if config.library_path is not None:
                raise ConfigError(
                    "No se puede escribir '[library].path' en un fichero "
                    f"'{VERSION_KEY} = 2': las ubicaciones se declaran solo en "
                    "'[[library.locations]]', editadas a mano"
                )
            # Un fichero v2 es de edición manual: sin [library].path que
            # escribir, se deja intacto (conservador, ADR 0010).
            return

        content = _update_library_path(text, config.library_path)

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
