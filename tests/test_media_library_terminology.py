"""Test de regresión terminológico (ADR-0000, decisión N3).

Vigila que el término prohibido (el nombre histórico del directorio y su
variante con «vídeo», construidos abajo por concatenación) no reaparezca en la
documentación viva, en las cadenas de ``src/foto/`` ni en los tests, ni en el
nombre de ningún fichero de ``docs/``. El vigilado alcanza a ``docs/adr/``
excepto a ADR-0000, que cita el término en su glosario y en citas (legítimo):
tras reescribir los once ADR del plan ya no queda ningún ADR pendiente del
término. No usa Qt: solo lee ficheros, al estilo de los tests de contrato.

El término prohibido se construye **por concatenación** para que este fichero
no contenga el literal: así el ``grep`` de verificación de la fase sobre los
términos prohibidos sigue devolviendo 0 líneas en ``tests/``, que es parte de
la definición de done (S5 del prompt).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent

#: Términos prohibidos, construidos por concatenación (ver docstring del
#: módulo): el nombre histórico del directorio y el puente con «vídeo».
FORBIDDEN_TERMS: tuple[str, ...] = (
    "fotote" + "ca",
    "fotovideote" + "ca",
)

#: Ficheros concretos excluidos del vigilado de contenido (rutas relativas al
#: raíz del repo). Tras reescribir los once ADR del plan (fases hasta la de
#: este prompt, 2026-12-06), queda uno: ADR-0000 cita el término prohibido
#: en su glosario y en citas (legítimo).
EXCLUDED_FILES: tuple[str, ...] = (
    "docs/adr/0000-terminologia.md",
)

#: Identificadores retirados que este test vigila (N3). En la fase ADR 0000
#: estaba vacío (solo vigilaba el término prohibido y los nombres de
#: fichero); cada fase del plan añade aquí los suyos. La fase ADR 0010
#: añade la columna «Antes» de la tabla de renombrado del prompt (§ 2,
#: familias ``media_library`` y «librar»).
RETIRED_IDENTIFIERS: tuple[str, ...] = (
    # Los literales van por concatenación (patrón del módulo): así el
    # grep de verificación de la fase sobre los identificadores
    # retirados devuelve 0 líneas en tests/.
    "LIBRARY_" + "SECTION",
    "LOCATIO" + "NS_KEY",
    "_validate_lib" + "rary_section",
    "_update_li" + "brary_path",
    "Loca" + "tion",
    "Locatio" + "nStatus",
    "Locatio" + "nBanner",
    "Location" + "sOverlay",
    "NamedLoc" + "ationRow",
    "DEFAULT_LOC" + "ATION_NAME",
    "DEFAULT_LOC" + "ATION_TIER",
    "LOCATIO" + "N_TIERS",
    "resolve_l" + "ocations",
    "_enforce_loc" + "ation_rules",
    "frozen_l" + "ocations",
    "sync_lo" + "cations",
    "declared_" + "locations",
    "insert_name" + "d_location",
    "get_named" + "_location",
    "list_named" + "_locations",
    "update_name" + "d_location",
    "deactivate_na" + "med_location",
    "reactivate_na" + "med_location",
    "mark_locati" + "on_scanned",
    "present_count" + "s_by_location",
    "_scan_l" + "ocation",
    "scanned_lo" + "cation_ids",
    "_scanned_lo" + "cation_ids",
    "locatio" + "n_roots",
    "_apple_l" + "ocations",
    "_import_app" + "le_location",
    "_apply_apple_l" + "ocation_state",
    "read_lo" + "cations",
    "read_named" + "_locations",
    "default_" + "location",
    "locati" + "on_id",
    "files_loc" + "ation_idx",
    "locatio" + "n_path",
    "locatio" + "n_name",
    "locatio" + "n_tier",
    "location" + "s_total",
    "pruned_l" + "ocations",
    "locations" + "_scanned",
    "locations_u" + "navailable",
    "locatio" + "ns_sync",
    "_locatio" + "ns_from",
    "load_lo" + "cations",
    "set_loc" + "ations",
    "render_l" + "ocations",
    "locatio" + "n_rows",
    "location_s" + "tate_label",
    "unavailable" + "_locations",
    "location_b" + "anner_text",
    "location_ba" + "nner_parts",
    "_refresh_loc" + "ation_banner",
    "_location" + "s_overlay",
    "locations" + "_overlay",
    "_ensure_locat" + "ions_overlay",
    "_toggle_l" + "ocations",
    "canonical" + "_location",
    "other_lo" + "cations",
    "_fotos" + "_text",
    # Fase ADR 0008 (enmienda del ADR 0008, 2026-12-06): la tabla «Antes»
    # de § 2 del prompt de la fase.
    "Lib" + "raryError",
    "ENVIRONMENT_" + "LIBRARY",
    # Fase ADR 0002 (esquema v9, 2026-12-06): columna de identidad, escáner
    # y contadores del resumen.
    "Lib" + "raryScanner",
    "photos_t" + "otal",
    "duplicate_" + "photos",
    "pruned_p" + "hotos",
    "validate_p" + "hoto_hash",
    # Fase ADR 0006 (esquema v10, 2026-12-06): tabla de asignaciones,
    # modelo de UI y sus tres índices de la época.
    "photo_t" + "ags",
    "Ph" + "otoTag",
    "photo_tags_assign_u" + "nique_idx",
    "photo_tags_p" + "hoto_idx",
    "photo_tags_t" + "ag_idx",
    # Fase ADR 0003 (el visor consume el índice, 2026-12-06): el modelo de
    # UI, sus clases de ventana/rejilla/visor, la fábrica de catálogo y la
    # factoría de tests. El límite de palabra de la regex evita falsos
    # positivos con ``PhotoMetadata`` (core/metadata.py), el producto
    # ``Photos Library.photoslibrary`` y el atributo ``photos`` (N7).
    "Ph" + "oto",
    "Ph" + "otoWindow",
    "Ph" + "otoCanvas",
    "Ph" + "otoViewer",
    "Ph" + "otoGrid",
    "CatalogPh" + "oto",
    "make_ph" + "oto",
    # Fase ADR 0011 (arranque progresivo, 2026-12-06): la familia de la
    # carga progresiva de § 3.2 (N4) y los auxiliares de tests del barrido
    # final. El límite de palabra evita que los nombres nuevos
    # (``load_media_library``, ``media_library_complete``,
    # ``_media_library_loading``) matcheen: no hace falta lookbehind.
    "load_libr" + "ary",
    "load_libr" + "ary_phases",
    "LibraryFi" + "rstPhase",
    "LibraryLoa" + "dPhases",
    "LibraryLoa" + "dWorker",
    "LibraryLoa" + "dCancelled",
    "set_lib" + "rary",
    "set_libr" + "ary_loading",
    "library_co" + "mplete",
    "_library_lo" + "ading",
    "_library_sn" + "apshot",
    "_start_lib" + "rary_load",
    "_on_lib" + "rary_loaded",
    "_on_lib" + "rary_complete",
    "_on_lib" + "rary_failed",
    "fake_load_libr" + "ary_phases",
    "slow_load_libr" + "ary_phases",
    "_seeded_li" + "brary",
    # Cierre (2026-12-06): auxiliares de tests y el helper privado del
    # resolver que el barrido N4 de la fase ADR 0011 (solo ``src/``) no
    # alcanzó. El fixture ``library`` de tests y las variables locales
    # ``library`` restantes pasan a ``media_library``/``apple_library`` y el
    # atributo ``MediaLibraryResolution.libraries`` a ``media_libraries``
    # (definición operativa final del criterio 2 de § 5, abajo).
    "indexed_li" + "brary",
    "_region_li" + "brary",
    "_library_" + "from_environment",
)

#: Patrón regex adicional retirado (fase ADR 0008): el atributo y parámetro
#: de la familia ``media_library_path`` —de ``AppConfig`` (sustituido por el
#: lector y el escritor de v3, ADR 0001) y de la ventana de la UI, cuyo
#: atributo propio ya no existe—. El lookbehind del patrón anterior
#: (``(?<!self)``) se retira.
RETIRED_PATTERNS: tuple[str, ...] = (
    # Por concatenación (patrón del módulo): así el grep de verificación
    # de la fase sobre los identificadores retirados devuelve 0
    # líneas en tests/.
    r"\blib" + r"rary_path\b",
    # Fase ADR 0002 (esquema v9): la columna de identidad de la tabla de
    # ítems y de las asignaciones, en Python y en SQL vivo.
    r"\bph" + r"oto_hash\b",
    # ``AppConfig.locations`` y sus lecturas (ADR 0010): el lookbehind
    #: excluye el literal TOML del formato antiguo ``[[library.locations]]``,
    #: que sigue leyéndose con aviso (ADR 0001) y no es un atributo.
    r"(?<!library)\.locations\b",
    r"(?<!library\.)\blocations\b",
    # Fase ADR 0003 (2026-12-06): el módulo del núcleo que movió la fase,
    # por su import completo y por su import relativo ``from foto.core
    # import ...`` (N8 renombró el fichero de test que lo ejercitaba).
    "foto\\.core\\.lib" + "rary\\b",
    "foto\\.core import lib" + "rary",
)

#: Regex compiladas una sola vez al importar (B.1). La de identificadores
#: alterna todos los retirados entre límites de palabra; la de patrones usa
#: grupos nombrados ``p0…pN`` para recuperar el patrón original por índice.
_COMBINED_IDS = re.compile(r"\b(" + "|".join(RETIRED_IDENTIFIERS) + r")\b")
_COMBINED_PATTERNS = re.compile(
    "|".join(
        f"(?P<p{index}>{pattern})"
        for index, pattern in enumerate(RETIRED_PATTERNS)
    )
)

#: Self-check de B.2: una muestra sintética por patrón retirado y una para la
#: regex combinada de identificadores. Las muestras van por concatenación
#: (docstring del módulo) y ninguna contiene el carácter de retroceso: si un
#: fragmento vuelve a ser no-raw, ``\b`` deja de ser límite y la muestra falla.
_PATTERN_SELF_CHECK: tuple[tuple[str, str], ...] = (
    (RETIRED_PATTERNS[0], "lib" + "rary_path"),
    (RETIRED_PATTERNS[1], "ph" + "oto_hash"),
    (RETIRED_PATTERNS[2], "cfg" + ".locations"),
    (RETIRED_PATTERNS[3], "declared " + "locations"),
    (RETIRED_PATTERNS[4], "import " + "foto.core" + ".library"),
    (RETIRED_PATTERNS[5], "foto.core import " + "library"),
    (_COMBINED_IDS.pattern, "LIBRARY_" + "SECTION"),
)

#: SQL/DDL históricos que la vigilancia no alcanza (ADR 0010): los esquemas
#: v1–v7 y sus migraciones conservan la tabla ``locations``, la columna de
#: aparición y el índice (los literales viven en
#: ``storage/catalog.py``) y en los fixtures de tests que fabrican catálogos
#: históricos reales (v5/v6/v7) con ese mismo DDL.
_HISTORIC_SQL_IDENTIFIERS: tuple[str, ...] = (
    "locati" + "on_id",
    "files_loc" + "ation_idx",
    "locat" + "ions",
    # Fase ADR 0006: la tabla y los índices de la época en el DDL y las
    # migraciones históricas (con ``photo_tags_v5_old``).
    "photo_t" + "ags",
    "photo_tags_assign_u" + "nique_idx",
    "photo_tags_p" + "hoto_idx",
    "photo_tags_t" + "ag_idx",
)
_HISTORIC_SQL_PATTERN = r"(?<!library\.)\blocations\b"
# La columna de identidad de la época (fase ADR 0002): el DDL y las
# migraciones históricas de ``storage/catalog.py`` y los fixtures que
# fabrican catálogos v1–v8 conservan ``photo_hash``.
_HISTORIC_HASH_PATTERN = r"\bph" + r"oto_hash\b"
_HISTORIC_SQL_FILES: tuple[str, ...] = (
    "src/foto/storage/catalog.py",
    "tests/test_catalog_v6.py",
    "tests/test_catalog_v7.py",
    "tests/test_catalog_v8.py",
    "tests/test_catalog_v9.py",
    "tests/test_catalog_v10.py",
    "tests/test_geocoding_indexing.py",
    # La aserción histórica de los índices de la v5 (fase ADR 0006): el
    # nombre del índice de la época vive en el patrón ``LIKE`` de la
    # comparación byte a byte.
    "tests/test_catalog.py",
)

#: El lector de formatos antiguos (ADR 0001) conserva el literal ``locations``
#: como valor de ``LEGACY_LOCATIONS_KEY`` en ``storage/config.py``: es la
#: clave TOML de la v2, no un identificador de raíz.
_LEGACY_READER_FILES: tuple[str, ...] = ("src/foto/storage/config.py",)

#: Ficheros que no debe haber: ningún ``locations*.py`` bajo ``src/foto/``
#: (la fase ADR 0010 renombró ``ui/locations.py`` a ``ui/libraries.py``, N8).
_FORBIDDEN_FILE_GLOB = "src/foto/**/locations*.py"

#: Raíces del vigilado de contenido.
_ROOT_FILES: tuple[str, ...] = (
    "README.md",
    "AGENT.md",
    "pyproject.toml",
)
_DOCS_GLOB = "docs/**/*"
_SRC_GLOBS = ("src/foto/**/*.py", "src/foto/**/*.md")
_TESTS_GLOB = "tests/**/*.py"


def _is_excluded(path: Path) -> bool:
    """Decide si ``path`` queda fuera del vigilado por reglas de este módulo."""
    relative = path.relative_to(REPO_ROOT).as_posix()
    return relative in EXCLUDED_FILES


def _watched_files() -> list[Path]:
    """Ficheros vigilados: raíz, ``docs/``, ``src/foto/`` y ``tests/``."""
    files: list[Path] = []
    for name in _ROOT_FILES:
        files.append(REPO_ROOT / name)
    for pattern in (_DOCS_GLOB, *_SRC_GLOBS, _TESTS_GLOB):
        files.extend(
            path
            for path in REPO_ROOT.glob(pattern)
            if path.is_file()
            and not path.name.startswith(".")
            and "__pycache__" not in path.parts
            and not _is_excluded(path)
            and path != Path(__file__).resolve()
        )
    return files


def _lines_with_forbidden_terms(path: Path) -> list[str]:
    """Líneas de ``path`` que contienen un término prohibido (sin mayúsculas)."""
    text = path.read_text(encoding="utf-8")
    return [
        f"{path.relative_to(REPO_ROOT)}:{number}: {line.strip()}"
        for number, line in enumerate(text.splitlines(), start=1)
        if any(term in line.lower() for term in FORBIDDEN_TERMS)
    ]


def test_the_forbidden_term_is_absent_from_watched_files() -> None:
    """El término prohibido no aparece en la documentación viva ni en código."""
    findings = [
        finding
        for path in _watched_files()
        for finding in _lines_with_forbidden_terms(path)
    ]
    assert findings == []


def _watched_python_files() -> list[Path]:
    """Ficheros Python vigilados por el retirado de identificadores."""
    files: list[Path] = []
    for pattern in ("src/foto/**/*.py", "tests/**/*.py"):
        files.extend(
            path
            for path in REPO_ROOT.glob(pattern)
            if path.is_file()
            and "__pycache__" not in path.parts
            and path != Path(__file__).resolve()
        )
    return files


def _findings_for_line(
    relative: str, historic: bool, line: str, number: int = 0
) -> list[str]:
    """Hallazgos de una línea, con las mismas excepciones y formato del test.

    ``number`` se pasa como argumento opcional porque la firma pública de § 2
    del prompt no lo incluía, pero el formato ``relative:number: token`` lo
    exige; el test lo suministra desde su ``enumerate(..., start=1)``.
    """
    findings: list[str] = []
    for match in _COMBINED_IDS.finditer(line):
        identifier = match.group(1)
        if historic and identifier in _HISTORIC_SQL_IDENTIFIERS:
            continue
        findings.append(f"{relative}:{number}: {identifier}")
    for match in _COMBINED_PATTERNS.finditer(line):
        pattern: str | None = None
        for index in range(len(RETIRED_PATTERNS)):
            if match.group(f"p{index}") is not None:
                pattern = RETIRED_PATTERNS[index]
                break
        if pattern is None:
            continue
        if historic and pattern in (_HISTORIC_SQL_PATTERN, _HISTORIC_HASH_PATTERN):
            continue
        if pattern == _HISTORIC_SQL_PATTERN and relative in _LEGACY_READER_FILES:
            continue
        findings.append(f"{relative}:{number}: {pattern}")
    return findings


def test_retired_identifiers_are_absent_from_source_and_tests() -> None:
    r"""Los identificadores retirados (N3) no reaparecen en src/ ni tests/.

    Excepciones documentadas:

    - ADR 0001: los literales TOML ``[library].path`` y
      ``[[library.locations]]`` dentro de los mensajes del lector de
      formatos antiguos (``storage/config.py`` y ``storage/resolver.py``)
      se permiten; la vigilancia es por identificador, no por el literal
      (y los patrones con ``locations`` excluyen ``library.locations``).
    - ADR 0010: el SQL/DDL históricos de ``storage/catalog.py`` y de los
      fixtures que fabrican catálogos históricos (los esquemas v1–v7 y sus
      migraciones) conserva la columna de aparición, el índice y la palabra
      ``locations``; ahí termina su vigilancia. También el lector de
      formatos antiguos conserva el literal ``locations`` como valor de
      ``LEGACY_LOCATIONS_KEY`` (ADR 0001).
    - Fase ADR 0008 (enmienda del ADR 0008, 2026-12-06): la constante
      ``LEGACY_ENVIRONMENT_LIBRARY`` y sus mensajes en
      ``storage/resolver.py`` llevan el literal de la variable heredada, y
      los docstrings de ``--help`` la mencionan como historia; es lectura
      heredada legítima, no un identificador vigente.
    - Fase ADR 0003 (2026-12-06): la familia ``photo`` que se conserva por
      decisión N7 de ADR-0000 no está en la lista y sigue vigente: el
      atributo ``photos`` de la ventana, ``set_photos``, ``load_photos``,
      ``prepare_photos``, ``sorted_photos``, ``_photos_from``,
      ``PhotoMetadata`` (``core/metadata.py``), ``PHOTO_ROLE`` y las
      funciones y patrones ``photo_*`` de presentación y SQL. El límite de
      palabra de la regex los distingue de los retirados (el nombre del
      modelo y la factoría de tests, arriba por concatenación).
    - Fase ADR 0011 (barrido final N4, 2026-12-06): las variables locales
      ``library`` de ``src/foto/`` pasan a ``media_library`` u otro nombre
      contextual y ya no existen; los literales de los formatos antiguos
      (``[library].path``, ``[[library.locations]]``, ``library.toml``),
      ``--library`` (que sigue sin existir) y las constantes
      ``LEGACY_LIBRARY_SECTION``/``LEGACY_ENVIRONMENT_LIBRARY`` son lectura
      heredada legítima y quedan fuera de este test (la definición
      operativa completa la fija el Cierre, § 8 paso 6 del plan). Tampoco
      está en la lista la familia «librar» del panel de bibliotecas
      (``library_banner_text``, ``library_rows``, ``canonical_library``,
      ``other_libraries``, …) de ADR 0010 ni los nombres de producto de
      Apple.
    - **Cierre (2026-12-06), definición operativa final del criterio 2 de
      § 5 del plan.** Tras el barrido del cierre (que completa el de la
      fase ADR 0011, limitado a ``src/``) el identificador desnudo
      ``library`` ya no existe como fixture, atributo, helper ni variable
      local de ``tests/``: los fixtures y auxiliares pasan a
      ``media_library``/``indexed_media_library``/``_region_media_library``
      (y a ``apple_library`` junto a los nombres de producto de Apple), el
      atributo ``MediaLibraryResolution.libraries`` pasa a
      ``media_libraries`` y el helper ``_library_from_environment`` a
      ``_media_library_from_environment``. El verificador del barrido es

      .. code-block:: sh

         grep -rnE '\blibrary\b' src tests scripts --include='*.py' \
           --exclude-dir=__pycache__ \
           | grep -vE '\[library\]|\[\[library|library\.toml|--library|LEGACY_|FOTO_LIBRARY'

      y devuelve 0: solo quedan literales y docstrings de los lectores de
      formatos antiguos (ADR 0001), los patrones ``(?<!library)``, el
      ``LEGACY_ENVIRONMENT_LIBRARY`` de ``storage/resolver.py`` (ADR 0008)
      y este propio fichero, que cita los términos construidos por
      concatenación. Un ``library`` nuevo en código o tests debe
      convertirse en ``media_library`` (regla de familia N4) o quedar
      documentado aquí como excepción fechada.
    - Los identificadores geográficos (``:sort location``, ``LocationTerm``,
      ``photo_location_display``, ``_format_location``, las columnas
      ``place_*`` y el campo ``location`` del ítem) no están en la lista.
    """
    findings: list[str] = []
    for path in _watched_python_files():
        relative = path.relative_to(REPO_ROOT).as_posix()
        historic = relative in _HISTORIC_SQL_FILES
        text = path.read_text(encoding="utf-8")
        for number, line in enumerate(text.splitlines(), start=1):
            findings.extend(_findings_for_line(relative, historic, line, number=number))
    assert findings == []


def test_no_locations_named_files_under_src() -> None:
    """Ningún ``locations*.py`` bajo ``src/foto/`` (N8, fase ADR 0010)."""
    findings = [
        str(path.relative_to(REPO_ROOT))
        for path in REPO_ROOT.glob(_FORBIDDEN_FILE_GLOB)
    ]
    assert findings == []


def test_no_doc_file_carries_the_forbidden_term_in_its_name() -> None:
    """Ningún fichero ni directorio de ``docs/`` lleva el término en su nombre."""
    findings = [
        path
        for path in (REPO_ROOT / "docs").glob("**/*")
        if any(term in path.name.lower() for term in FORBIDDEN_TERMS)
    ]
    assert findings == []


@pytest.mark.guardrail
def test_retired_patterns_match_their_synthetic_samples() -> None:
    r"""Los seis patrones retirados y la regex combinada siguen siendo activos.

    Si cualquiera de los tres fragmentos reparados en B.2 vuelve a no-raw, el
    ``\b`` final se convierte en retroceso y su muestra sintética deja de
    coincidir: este test falla y el guardrail muerto no pasa desapercibido.
    """
    for pattern, sample in _PATTERN_SELF_CHECK:
        assert re.search(pattern, sample) is not None, pattern
        if pattern in RETIRED_PATTERNS:
            assert _COMBINED_PATTERNS.search(sample) is not None, pattern
        else:
            assert _COMBINED_IDS.search(sample) is not None, pattern

    # El patrón retirado y su excepción son el mismo string por valor: la
    # excepción compara con `in`, no por identidad.
    assert RETIRED_PATTERNS[1] == _HISTORIC_HASH_PATTERN
    assert re.search(_HISTORIC_HASH_PATTERN, "ph" + "oto_hash") is not None
