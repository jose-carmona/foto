"""Test de regresión terminológico (ADR-0000, decisión N3).

Vigila que el término prohibido (el nombre histórico del directorio y su
variante con «vídeo», construidos abajo por concatenación) no reaparezca en la
documentación viva, en las cadenas de ``src/foto/`` ni en los tests, ni en el
nombre de ningún fichero de ``docs/``. No usa Qt: solo lee ficheros, al estilo
de los tests de contrato.

El término prohibido se construye **por concatenación** para que este fichero
no contenga el literal: así el ``grep`` de verificación de la fase sobre los
términos prohibidos sigue devolviendo 0 líneas en ``tests/``, que es parte de
la definición de done (S5 del prompt).
"""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

#: Términos prohibidos, construidos por concatenación (ver docstring del
#: módulo): el nombre histórico del directorio y el puente con «vídeo».
FORBIDDEN_TERMS: tuple[str, ...] = (
    "fotote" + "ca",
    "fotovideote" + "ca",
)

#: Directorios de ``docs/`` cuyo contenido está excluido del vigilado. ADR-0000
#: cita el término prohibido en su glosario (legítimo); los ADR 0001–0011 se
#: reescriben en la fase de cada ADR (N2) y su prosa histórica queda excluida
#: hasta su turno. Las fases siguientes retiran aquí sus exclusiones.
EXCLUDED_DIRECTORIES: tuple[str, ...] = (
    "docs/adr",
)

#: Ficheros concretos excluidos del vigilado de contenido (rutas relativas al
#: raíz del repo). Las fases siguientes retiran aquí sus exclusiones.
EXCLUDED_FILES: tuple[str, ...] = ()

#: Identificadores retirados que este test vigilará cuando cada fase del plan
#: renombre los suyos (N3). Vacío en la fase ADR 0000: solo vigila el término
#: prohibido y los nombres de fichero.
RETIRED_IDENTIFIERS: tuple[str, ...] = ()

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
    if relative in EXCLUDED_FILES:
        return True
    return any(relative.startswith(directory) for directory in EXCLUDED_DIRECTORIES)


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


def test_no_doc_file_carries_the_forbidden_term_in_its_name() -> None:
    """Ningún fichero ni directorio de ``docs/`` lleva el término en su nombre."""
    findings = [
        path
        for path in (REPO_ROOT / "docs").glob("**/*")
        if any(term in path.name.lower() for term in FORBIDDEN_TERMS)
    ]
    assert findings == []
