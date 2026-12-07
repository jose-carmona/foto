"""Interfaz de línea de comandos de ``foto-import`` (ADR 0007).

Escritor único: toma ``index.lock`` como ``foto-index``, porque escribe en
``photos`` (columnas ``place_*``) además de en ``tags``/``media_tags``. Con
``--dry-run`` no toma el lock ni escribe: valida y aplica sobre una copia en
memoria del catálogo (mismo patrón que ``foto-index``).
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from foto.core.errors import (
    CatalogError,
    LockBusyError,
    LockError,
    MediaLibraryError,
    TransferError,
)
from foto.storage.catalog import CATALOG_FILE_NAME, Catalog
from foto.storage.config import ConfigError, load_config
from foto.storage.lock import LOCK_FILE_NAME, IndexerLock
from foto.storage.resolver import resolve_media_libraries, resolve_metadata_dir
from foto.transfer import model
from foto.transfer.importer import (
    AppliedFile,
    ImportCounters,
    ImportSummary,
    apply_places_file,
    apply_tags_file,
    read_places_file,
    read_tags_file,
)

logger = logging.getLogger("foto.transfer")

EPILOG = """\
bibliotecas (ADR 0010): cada raíz declarada es una biblioteca y se
  declara en config.toml, con [[media_library]] en version = 3 (los
  formatos antiguos [library].path, version = 1, y [[library.locations]],
  version = 2, se convierten al leer). FOTO_MEDIA_LIBRARY declara una
  biblioteca adicional (se añade a las de config); FOTO_LIBRARY se lee
  con aviso. No existe --library.
precedencia de la metainformación (.foto, ADR 0008):
  1. --metadata PATH
  2. FOTO_METADATA
  3. [metadata].path de config.toml
  4. <única biblioteca declarada>/.foto (por defecto; con varias
     bibliotecas hay que concretarla: --metadata, FOTO_METADATA o
     [metadata].path)

foto-import no crea nada: exige un catálogo ya creado por foto-index.

códigos de salida:
  0  éxito
  1  error no fatal (avisos de importación incluidos)
  2  configuración, catálogo o fichero inválido
  3  otro proceso tiene el lock de la biblioteca
  130  interrumpido (SIGINT)

ejemplos:
  uv run foto-import --tags ~/backups/tags.json
  uv run foto-import --metadata ~/Fotos.foto --tags a.json
  uv run foto-import --tags a.json --places b.json
  uv run foto-import --tags a.json --dry-run --verbose
"""


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="foto-import",
        description=(
            "Importa los ficheros JSON de foto-export sobre el catálogo con "
            "merge aditivo idempotente: añade lo que falta y no toca lo existente."
        ),
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--metadata",
        metavar="PATH",
        type=Path,
        help="directorio de metainformación; por defecto: <única biblioteca "
        "declarada>/.foto",
    )
    parser.add_argument("--config", metavar="PATH", type=Path, help="configuración global")
    parser.add_argument(
        "--tags", metavar="FILE", type=Path, help="fichero tags.json a importar"
    )
    parser.add_argument(
        "--places", metavar="FILE", type=Path, help="fichero places.json a importar"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="rellena también lugares de fotos con place_status='error' (nunca 'ok')",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="valida y calcula lo que cambiaría, sin escribir (no toma el lock)",
    )
    parser.add_argument(
        "--json", action="store_true", help="escribe el resumen en JSON por stdout"
    )
    verbosity = parser.add_mutually_exclusive_group()
    verbosity.add_argument("--quiet", action="store_true", help="solo errores")
    verbosity.add_argument("--verbose", action="store_true", help="más detalle")
    return parser


def _configure_logging(args: argparse.Namespace) -> None:
    if args.quiet:
        level = logging.ERROR
    elif args.verbose:
        level = logging.DEBUG
    else:
        level = logging.INFO
    logging.basicConfig(
        level=level,
        format="%(levelname)s: %(message)s",
        stream=sys.stderr,
        force=True,
    )


def _emit_counters(counters: ImportCounters) -> None:
    print(
        "  "
        f"etiquetas_creadas={counters.tags_created} "
        f"ya_existian={counters.tags_existing} "
        f"avisos_kind={counters.kind_warnings} "
        f"sistema_ignoradas={counters.ignored_tags}"
    )
    print(
        "  "
        f"asignaciones_aplicadas={counters.assignments_applied} "
        f"ya_existian={counters.assignments_existing} "
        f"sin_foto={counters.assignments_without_photo} "
        f"ignoradas={counters.assignments_ignored}"
    )
    print(
        "  "
        f"lugares_rellenados={counters.places_filled} "
        f"(forzados={counters.places_filled_force}) "
        f"resueltos_omitidos={counters.places_skipped_resolved} "
        f"con_error_omitidos={counters.places_skipped_error}"
    )
    print(f"  hashes_ausentes={len(counters.missing_hashes)}")
    if counters.missing_hashes:
        print(f"  avisos: {counters.warnings}")


def _emit_summary(summary: ImportSummary, args: argparse.Namespace) -> None:
    if args.quiet:
        return
    if args.json:
        print(json.dumps(summary.to_dict(), ensure_ascii=False, sort_keys=True))
        return

    prefix = "Simulación de importación" if summary.dry_run else "Importación"
    if summary.force:
        prefix += " (forzada)"
    for applied in summary.files:
        print(f"{prefix} [{applied.kind}] {applied.path.name}:")
        _emit_counters(applied.counters)
        # Detalle de los hashes ausentes solo con --verbose: son hashes de
        # contenido, no rutas personales, pero pueden ser largos.
        if args.verbose and applied.counters.missing_hashes:
            for missing in applied.counters.missing_hashes:
                print(f"    ausente: {missing}")
    print(f"{prefix} total:")
    _emit_counters(summary.totals)


def main(argv: Sequence[str] | None = None) -> int:
    """Punto de entrada de ``foto-import``."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    _configure_logging(args)

    if args.tags is None and args.places is None:
        parser.error("indica al menos un fichero: --tags FILE o --places FILE")

    try:
        config = load_config(args.config)
        resolution = resolve_media_libraries(config_path=args.config)
        media_libraries = list(resolution.media_libraries)
    except ConfigError as exc:
        logger.error("Configuración inválida: %s", exc)
        return 2

    # Aviso único de formato antiguo (ADR 0001): stderr, sin cambiar el
    # código de salida.
    if config.legacy_warning is not None:
        print(config.legacy_warning, file=sys.stderr)
    # Aviso único de la variable de entorno heredada (ADR 0008): stderr,
    # una línea, sin cambiar el código de salida.
    if resolution.warning is not None:
        print(resolution.warning, file=sys.stderr)

    if not media_libraries:
        logger.error(
            "No hay bibliotecas declaradas: decláralas en "
            "'[[media_library]]' de config.toml (los formatos antiguos "
            "'[library].path' y '[[library.locations]]' se convierten al leer)"
        )
        return 2

    # ADR 0008: la metainformación se resuelve solo por el resolvedor
    # compartido, nunca leyendo FOTO_METADATA ni config.toml por su cuenta.
    # Con varias bibliotecas declaradas, sin override es un error explícito.
    try:
        metadata_dir = resolve_metadata_dir(
            media_libraries, args.metadata, config_path=args.config
        ).metadata_dir
    except (ConfigError, MediaLibraryError) as exc:
        logger.error("Metainformación inválida: %s", exc)
        return 2
    assert metadata_dir is not None

    # ADR 0010 (Decisión 8): foto-import no crea nada. Sin metainformación
    # o sin catálogo, error pidiendo ejecutar foto-index primero.
    if not metadata_dir.is_dir():
        logger.error(
            "No hay metainformación en %s: ejecuta 'foto-index' en la "
            "biblioteca o corrige --metadata/FOTO_METADATA/[metadata].path",
            metadata_dir,
        )
        return 2
    catalog_path = metadata_dir / CATALOG_FILE_NAME
    if not catalog_path.exists():
        logger.error(
            "No hay catálogo en %s: ejecuta 'foto-index' antes de importar "
            "(foto-import no crea la biblioteca)", catalog_path
        )
        return 2

    # Los ficheros se validan completos antes de escribir nada: ni siquiera
    # se toma el lock si el fichero es inválido (ADR 0007, Decisión 5).
    tags_data = None
    places_data = None
    try:
        if args.tags is not None:
            tags_data = read_tags_file(args.tags)
        if args.places is not None:
            places_data = read_places_file(args.places)
    except TransferError as exc:
        logger.error("%s", exc)
        return 2

    # Aviso único de formato antiguo (ADR 0007, v1): stderr, una línea por
    # fichero, sin cambiar el código de salida. Espejo del aviso de la
    # configuración y del entorno.
    for fichero, datos in (
        (args.tags, tags_data),
        (args.places, places_data),
    ):
        if datos is not None and datos.format_version < model.FORMAT_VERSION:
            print(
                f"El fichero {fichero} usa el formato v{datos.format_version} "
                "('photo'); se lee igual (vigente: "
                f"v{model.FORMAT_VERSION}, 'media').",
                file=sys.stderr,
            )

    lock: IndexerLock | None = None
    catalog: Catalog | None = None
    try:
        # El lock se adquiere antes de abrir el catálogo: la apertura puede
        # activar WAL y crear o migrar el esquema, y son escrituras que deben
        # quedarse dentro de la garantía de escritor único.
        if not args.dry_run:
            lock = IndexerLock(metadata_dir / LOCK_FILE_NAME)
            try:
                lock.acquire()
            except LockBusyError as exc:
                logger.error("%s", exc)
                return 3
            except LockError as exc:
                logger.error("%s", exc)
                return 2

        try:
            if args.dry_run:
                catalog = Catalog.open_dry_run(
                    catalog_path, declared_media_libraries=tuple(media_libraries)
                )
            else:
                catalog = Catalog.open(catalog_path, declared_media_libraries=tuple(media_libraries))
        except CatalogError as exc:
            logger.error("No se pudo abrir el catálogo: %s", exc)
            return 2

        now = datetime.now(UTC).replace(microsecond=0).isoformat()
        applied_files: list[AppliedFile] = []
        if tags_data is not None:
            assert args.tags is not None
            counters = apply_tags_file(catalog, tags_data, now=now)
            applied_files.append(AppliedFile("tags", args.tags, counters))
        if places_data is not None:
            assert args.places is not None
            counters = apply_places_file(
                catalog, places_data, now=now, force=args.force
            )
            applied_files.append(AppliedFile("places", args.places, counters))

        totals = ImportCounters(
            tags_created=sum(applied.counters.tags_created for applied in applied_files),
            tags_existing=sum(applied.counters.tags_existing for applied in applied_files),
            kind_warnings=sum(applied.counters.kind_warnings for applied in applied_files),
            ignored_tags=sum(applied.counters.ignored_tags for applied in applied_files),
            assignments_applied=sum(
                applied.counters.assignments_applied for applied in applied_files
            ),
            assignments_existing=sum(
                applied.counters.assignments_existing for applied in applied_files
            ),
            assignments_without_photo=sum(
                applied.counters.assignments_without_photo for applied in applied_files
            ),
            assignments_ignored=sum(
                applied.counters.assignments_ignored for applied in applied_files
            ),
            places_filled=sum(applied.counters.places_filled for applied in applied_files),
            places_filled_force=sum(
                applied.counters.places_filled_force for applied in applied_files
            ),
            places_skipped_resolved=sum(
                applied.counters.places_skipped_resolved for applied in applied_files
            ),
            places_skipped_error=sum(
                applied.counters.places_skipped_error for applied in applied_files
            ),
            missing_hashes=tuple(
                sorted(
                    missing
                    for applied in applied_files
                    for missing in applied.counters.missing_hashes
                )
            ),
        )
        summary = ImportSummary(
            dry_run=args.dry_run, force=args.force, files=tuple(applied_files), totals=totals
        )
        _emit_summary(summary, args)
        return 0 if totals.warnings == 0 else 1
    except KeyboardInterrupt:
        logger.error("Importación interrumpida")
        return 130
    except (CatalogError, MediaLibraryError, TransferError) as exc:
        logger.error("%s", exc)
        return 2
    except Exception as exc:
        if args.verbose:
            logger.exception("Error inesperado durante la importación")
        else:
            logger.error("Error inesperado durante la importación: %s", exc)
        return 1
    finally:
        if catalog is not None:
            catalog.close()
        if lock is not None:
            lock.release()
