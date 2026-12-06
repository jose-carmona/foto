"""Orquestación del indexado de la biblioteca como pipeline de fases.

Fases (ADR 0005): ``scan`` (recorrido, hashing, bibliotecas, metadatos y
reconciliación), ``geocode`` (geocodificación inversa de las fotos con GPS)
y ``apple-import`` (importación mínima de favoritos y personas desde
``database/Photos.sqlite`` de un paquete Apple, ADR 0009). Cada fase
registra su estado, sus contadores y su motivo en el historial de la pasada
y el resumen; el despacho es por nombre, y los servicios inyectables
(``Geocoder``, lector de Apple, …) no conocen el pipeline desde aquí.

Multi-biblioteca (ADR 0010): al arrancar, y dentro del lock del indexador, la
pasada sincroniza la declaración de ``[[media_library]]`` (config v3, ADR
0001) con la tabla ``media_libraries`` del catálogo (``storage/sync.py``) y
después recorre **solo las bibliotecas declaradas y disponibles**. Una
biblioteca ausente (USB desmontado) avisa y se degrada: sus filas no se
tocan y la pasada no falla.
"""

from __future__ import annotations

import logging
import os
import sqlite3
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from foto.core.errors import (
    GeocodingRejectedError,
    GeocodingResponseError,
    HashError,
    IndexingError,
)
from foto.core.geocoding import REVERSE_ZOOM, Geocoder, cell_for
from foto.core.hashing import Hasher, Sha256Hasher
from foto.core.metadata import ExtractionOutcome, MetadataExtractor
from foto.core.scanner import (
    FileSignature,
    MediaLibraryScanner,
    ScanIssue,
    apple_photos_scan_policy,
    is_apple_photos_library,
)
from foto.storage.apple_photos import (
    ApplePhotosError,
    ApplePhotosLibrary,
    AppleSnapshot,
    apple_uuid_from_rel_path,
)
from foto.storage.availability import AVAILABLE, availability_state
from foto.storage.catalog import Catalog, FileRow, NamedMediaLibraryRow
from foto.storage.config import MediaLibrary
from foto.storage.sync import SyncReport, sync_media_libraries
from foto.storage.tags import Tag, normalize_tag_name

logger = logging.getLogger(__name__)

DEFAULT_BATCH_SIZE = 250
DEFAULT_METADATA_BATCH_SIZE = 100
DEFAULT_GEOCODE_BATCH_SIZE = 100

#: Fases del pipeline, en orden de ejecución.
INDEXING_PHASES: tuple[str, ...] = ("scan", "geocode", "apple-import")


@dataclass(frozen=True)
class IndexingOptions:
    """Opciones de una pasada del indexador."""

    full: bool = False
    prune: bool = False
    prune_after_days: int = 30
    dry_run: bool = False
    skip: frozenset[str] = frozenset()

    @property
    def mode(self) -> str:
        return "full" if self.full else "incremental"


@dataclass
class PhaseResult:
    """Resultado de una fase del pipeline: estado y motivo.

    ``status`` admite ``ok``, ``partial``, ``skipped`` y ``error``.
    """

    status: str = "ok"
    reason: str | None = None


@dataclass
class GeocodePhaseResult:
    """Resultado y contadores de la fase de geocodificación."""

    status: str = "ok"
    reason: str | None = None
    candidates: int = 0
    geocoded_ok: int = 0
    geocoded_error: int = 0
    cache_hits: int = 0
    http_requests: int = 0
    unique_cells: int = 0
    dry_run: bool = False


@dataclass
class AppleImportPhaseResult:
    """Resultado y contadores de la fase ``apple-import`` (ADR 0009, § 7).

    ``favorites_imported`` y ``persons_imported`` cuentan asignaciones
    creadas en esta pasada (una repetida no crea nada); ``unresolved``
    cuenta assets de Apple con algo que importar que no resolvieron a
    ninguna foto del catálogo; ``errors``, los fallos de la fase.
    """

    status: str = "ok"
    reason: str | None = None
    favorites_imported: int = 0
    persons_imported: int = 0
    unresolved: int = 0
    errors: int = 0


@dataclass
class IndexingSummary:
    """Resumen de una pasada, apto para consola y para ``--json``.

    Los contadores de la fase ``scan`` se mantienen a nivel de pasada, como
    hasta ahora; cada fase aporta además su ``status``, su ``reason`` y sus
    contadores propios al JSON segmentado de ``to_dict``.
    """

    mode: str
    status: str = "ok"
    dry_run: bool = False
    scanned: int = 0
    unchanged: int = 0
    added: int = 0
    modified: int = 0
    missing: int = 0
    media_total: int = 0
    media_libraries_total: int = 0
    duplicate_media: int = 0
    hashed_bytes: int = 0
    hashed_files: int = 0
    metadata_extracted: int = 0
    errors: int = 0
    metadata_pending: int = 0
    place_pending: int = 0
    pruned_media_libraries: int = 0
    pruned_media: int = 0
    duration_seconds: float = 0.0
    partial_reason: str | None = None
    media_libraries_scanned: tuple[str, ...] = ()
    media_libraries_unavailable: tuple[str, ...] = ()
    media_libraries_sync: SyncReport = field(default_factory=SyncReport)
    scan_phase: PhaseResult = field(default_factory=PhaseResult)
    geocode: GeocodePhaseResult = field(default_factory=GeocodePhaseResult)
    apple_import: AppleImportPhaseResult = field(default_factory=AppleImportPhaseResult)

    def to_dict(self) -> dict[str, object]:
        """Representación serializable del resumen, segmentada por fase."""
        return {
            "mode": self.mode,
            "status": self.status,
            "dry_run": self.dry_run,
            "duration_seconds": self.duration_seconds,
            "totals": {
                "media": self.media_total,
                "media_libraries": self.media_libraries_total,
                "duplicate_media": self.duplicate_media,
                "metadata_pending": self.metadata_pending,
                "place_pending": self.place_pending,
            },
            "media_libraries": {
                **self.media_libraries_sync.to_dict(),
                "scanned": list(self.media_libraries_scanned),
                "unavailable": list(self.media_libraries_unavailable),
            },
            "phases": {
                "scan": {
                    "status": self.scan_phase.status,
                    "reason": self.scan_phase.reason,
                    "scanned": self.scanned,
                    "unchanged": self.unchanged,
                    "added": self.added,
                    "modified": self.modified,
                    "missing": self.missing,
                    "errors": self.errors,
                    "hashed_files": self.hashed_files,
                    "hashed_bytes": self.hashed_bytes,
                    "metadata_extracted": self.metadata_extracted,
                    "metadata_pending": self.metadata_pending,
                    "pruned_media_libraries": self.pruned_media_libraries,
                    "pruned_media": self.pruned_media,
                },
                "geocode": {
                    "status": self.geocode.status,
                    "reason": self.geocode.reason,
                    "candidates": self.geocode.candidates,
                    "geocoded_ok": self.geocode.geocoded_ok,
                    "geocoded_error": self.geocode.geocoded_error,
                    "cache_hits": self.geocode.cache_hits,
                    "http_requests": self.geocode.http_requests,
                    "unique_cells": self.geocode.unique_cells,
                    "dry_run": self.geocode.dry_run,
                },
                "apple-import": {
                    "status": self.apple_import.status,
                    "reason": self.apple_import.reason,
                    "favorites_imported": self.apple_import.favorites_imported,
                    "persons_imported": self.apple_import.persons_imported,
                    "unresolved": self.apple_import.unresolved,
                    "errors": self.apple_import.errors,
                },
            },
        }


def _utcnow() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


def _iso(value: datetime) -> str:
    return value.isoformat()


def _stat_signature(path) -> FileSignature:
    try:
        stat = os.stat(path, follow_symlinks=False)
    except OSError as exc:
        reason = exc.strerror or type(exc).__name__
        raise HashError(f"No se pudo leer el fichero: {reason}") from exc
    return FileSignature(
        size=stat.st_size,
        mtime_ns=stat.st_mtime_ns,
        inode=getattr(stat, "st_ino", None),
        device=getattr(stat, "st_dev", None),
    )


class Indexer:
    """Ejecuta una pasada incremental o completa sobre las bibliotecas.

    La pasada es un pipeline de fases: cada fase se ejecuta solo si la pasada
    llegó a ella sin error fatal, y todas comparten lock, catálogo y resumen.
    ADR 0010: el ``Indexer`` recibe las bibliotecas **declaradas en la
    config**; al arrancar sincroniza la declaración con el catálogo y luego
    recorre solo las disponibles. El lock lo toma el llamador: la
    sincronización corre dentro de él, antes de las fases.
    """

    def __init__(
        self,
        catalog: Catalog,
        media_libraries: Sequence[MediaLibrary],
        *,
        options: IndexingOptions,
        hasher: Hasher | None = None,
        extractor: MetadataExtractor | None = None,
        geocoder: Geocoder | None = None,
        scanner: Callable[[Path], MediaLibraryScanner] | None = None,
        apple_library_factory: Callable[[Path], ApplePhotosLibrary] | None = None,
        now: Callable[[], datetime] = _utcnow,
        batch_size: int = DEFAULT_BATCH_SIZE,
        metadata_batch_size: int = DEFAULT_METADATA_BATCH_SIZE,
        geocode_batch_size: int = DEFAULT_GEOCODE_BATCH_SIZE,
    ) -> None:
        if options.skip - set(INDEXING_PHASES):
            unknown = ", ".join(sorted(options.skip - set(INDEXING_PHASES)))
            raise IndexingError(f"Se desconoce la fase a omitir: {unknown}")
        self.catalog = catalog
        self.media_libraries = tuple(media_libraries)
        self.options = options
        self.hasher = hasher or Sha256Hasher()
        self.extractor = extractor
        self.geocoder = geocoder
        # Factoría de scanner inyectable (misma pieza que Hasher,
        # MetadataExtractor y Geocoder). Sin ella, el Indexer aplica la
        # política por biblioteca mirando la raíz (Apple Photos, ADR 0009).
        self.scanner = scanner
        # Lector de Photos.sqlite inyectable (ADR 0009, § 7): la CLI lo
        # pasa solo con [apple_photos] enabled = true; sin él la fase se
        # registra skipped.
        self.apple_library_factory = apple_library_factory
        self._now = now
        self.batch_size = max(1, batch_size)
        self.metadata_batch_size = max(1, metadata_batch_size)
        self.geocode_batch_size = max(1, geocode_batch_size)
        self._incomplete_scans: list[str] = []
        self._scanned_media_library_ids: list[int] = []

    # ------------------------------------------------------------------
    # Pasada
    # ------------------------------------------------------------------
    def run(self) -> IndexingSummary:
        """Ejecuta el pipeline de fases y devuelve su resumen."""
        if not self.media_libraries:
            raise IndexingError(
                "No hay bibliotecas declaradas: decláralas en "
                "'[[media_library]]' de config.toml"
            )
        if self.options.prune_after_days < 0:
            raise IndexingError("--prune-after no puede ser negativo")

        started_monotonic = time.monotonic()
        started_at = _iso(self._now())
        summary = IndexingSummary(
            mode=self.options.mode,
            dry_run=self.options.dry_run,
            geocode=GeocodePhaseResult(dry_run=self.options.dry_run),
        )

        self.catalog.mark_interrupted_runs(started_at)
        run_id = self.catalog.start_run(self.options.mode, started_at)

        self._incomplete_scans = []
        self._scanned_media_library_ids = []
        completed: set[str] = set()
        try:
            # Sincronización config ↔ catálogo (ADR 0010, Decisión 3):
            # dentro del lock del llamador y antes de las fases. Con
            # --dry-run corre sobre la copia en memoria del catálogo, así
            # que el diff se calcula sin escribir en disco.
            summary.media_libraries_sync = sync_media_libraries(
                self.catalog, self.media_libraries, self._now()
            )
            interrupted = False
            # Despacho por nombre (ADR 0009, § 7): el encadenamiento de
            # casos no escala con las fases nuevas del pipeline.
            dispatch: dict[str, Callable[[IndexingSummary, int], None]] = {
                "scan": self._run_scan_phase,
                "geocode": self._run_geocode_phase,
                "apple-import": self._run_apple_import_phase,
            }
            for phase in INDEXING_PHASES:
                if interrupted:
                    self._record_phase(
                        run_id, summary, phase, status="skipped",
                        reason="La pasada se interrumpió en una fase anterior",
                    )
                    continue
                if phase in self.options.skip:
                    self._record_phase(
                        run_id, summary, phase, status="skipped",
                        reason=f"Excluida con --skip {phase}",
                    )
                    continue
                try:
                    dispatch[phase](summary, run_id)
                    completed.add(phase)
                except KeyboardInterrupt:
                    interrupted = True
                    raise

            counts = self.catalog.counts()
            summary.media_total = counts.media
            summary.media_libraries_total = counts.media_libraries_total
            summary.duplicate_media = counts.duplicate_media
            summary.metadata_pending = counts.metadata_pending
            summary.place_pending = counts.place_pending
            summary.duration_seconds = round(time.monotonic() - started_monotonic, 3)
            _apply_phase_status(summary)
            self.catalog.finish_run(
                run_id,
                status=summary.status,
                finished_at=_iso(self._now()),
                scanned=summary.scanned,
                unchanged=summary.unchanged,
                added=summary.added,
                modified=summary.modified,
                missing=summary.missing,
                errors=summary.errors,
                hashed_bytes=summary.hashed_bytes,
            )
            return summary
        except KeyboardInterrupt:
            try:
                self._record_interrupted_phases(run_id, summary, completed)
            except Exception:
                logger.debug(
                    "No se pudo registrar la interrupción de fase en el catálogo",
                    exc_info=True,
                )
            self._finish_aborted_run(run_id, summary, "interrupted")
            raise
        except Exception:
            try:
                self._record_pending_phases_as_error(run_id, summary, completed)
            except Exception:
                logger.debug(
                    "No se pudo registrar el error de fase en el catálogo",
                    exc_info=True,
                )
            self._finish_aborted_run(run_id, summary, "error")
            raise
        finally:
            self.catalog.drop_seen()

    def _finish_aborted_run(self, run_id: int, summary: IndexingSummary, status: str) -> None:
        try:
            self.catalog.finish_run(
                run_id,
                status=status,
                finished_at=_iso(self._now()),
                scanned=summary.scanned,
                unchanged=summary.unchanged,
                added=summary.added,
                modified=summary.modified,
                missing=summary.missing,
                errors=summary.errors,
                hashed_bytes=summary.hashed_bytes,
            )
        except Exception:
            logger.debug("No se pudo cerrar el run del catálogo", exc_info=True)

    # ------------------------------------------------------------------
    # Fase scan
    # ------------------------------------------------------------------
    def _run_scan_phase(self, summary: IndexingSummary, run_id: int) -> None:
        """Lanza la fase ``scan``: recorrido, metadatos y reconciliación.

        Recorre **solo las bibliotecas declaradas y disponibles** (ADR 0010,
        Decisión 5). Una biblioteca ausente avisa y se degrada: sus filas no
        se tocan y la pasada no falla. Un recorrido parcial o con errores de
        ficheros no es fatal: la fase queda ``partial`` y el pipeline
        continúa. Solo una excepción (catálogo, disco…) aborta la pasada.
        """
        self.catalog.prepare_seen()
        for declared in self.media_libraries:
            record = self.catalog.get_named_media_library(declared.name)
            if record is None:
                raise IndexingError(
                    f"La biblioteca '{declared.name}' no está registrada en el "
                    "catálogo; ejecuta foto-index para sincronizarla"
                )
            if record.state != "active":
                raise IndexingError(
                    f"La biblioteca '{declared.name}' está dada de baja en el "
                    "catálogo pero sigue declarada en la config; ejecuta "
                    "foto-index para sincronizarla"
                )
            if availability_state(declared.path) != AVAILABLE:
                summary.media_libraries_unavailable += (declared.name,)
                logger.warning(
                    "La biblioteca «%s» no está disponible (%s): sus fotos no "
                    "se tocan y no se marcan ausencias",
                    declared.name,
                    declared.path,
                )
                continue
            if is_apple_photos_library(declared.path):
                logger.info(
                    "Biblioteca «%s»: política de escaneo de Apple Photos "
                    "aplicada (solo originals/; variantes editadas y "
                    "derivados quedan fuera)",
                    declared.name,
                )
            self._scan_media_library(summary, record)

        if self.extractor is not None:
            self._extract_metadata(summary)

        # prune: no es una fase propia, es trabajo opcional del scan.
        if self.options.prune:
            (
                summary.pruned_media_libraries,
                summary.pruned_media,
            ) = self.catalog.prune(
                self._now(),
                self.options.prune_after_days,
                tuple(self._scanned_media_library_ids),
            )
        summary.scan_phase.status = "ok" if self._scan_phase_ok(summary) else "partial"
        self.catalog.record_phase(
            run_id,
            "scan",
            status=summary.scan_phase.status,
            reason=summary.scan_phase.reason,
            now=_iso(self._now()),
        )

    def _scan_phase_ok(self, summary: IndexingSummary) -> bool:
        return not self._incomplete_scans and summary.errors == 0

    def _scan_media_library(
        self, summary: IndexingSummary, record: NamedMediaLibraryRow
    ) -> None:
        """Recorre una biblioteca disponible y reconcilia sus ausencias.

        Devuelve sin marcar nada si el recorrido fue parcial: la
        reconciliación de ausencias solo se aplica a recorridos completos,
        y solo de esta biblioteca (el estado ``present`` es por biblioteca).
        """
        scanner = self._make_scanner(record.path)
        seen_buffer: list[str] = []

        for event in scanner.scan():
            if isinstance(event, ScanIssue):
                summary.errors += 1
                if event.kind == "file":
                    summary.scanned += 1
                    seen_buffer.append(event.rel_path)
                seen_buffer = self._flush_seen(record.id, seen_buffer)
                continue

            summary.scanned += 1
            self._process_file(event, summary, record)
            seen_buffer.append(event.rel_path)
            seen_buffer = self._flush_seen(record.id, seen_buffer)

        self._flush_seen(record.id, seen_buffer, force=True)
        self.catalog.commit()
        self._scanned_media_library_ids.append(record.id)
        summary.media_libraries_scanned += (record.name,)
        self.catalog.mark_media_library_scanned(record.id, _iso(self._now()))
        self.catalog.commit()

        if scanner.complete:
            summary.missing += self.catalog.mark_missing_files(
                record.id, _iso(self._now())
            )
            self.catalog.commit()
        else:
            self._incomplete_scans.append(record.name)
            reason = (
                f"El recorrido de «{record.name}» fue parcial "
                f"({scanner.directory_errors} directorios fallaron); no se "
                "marcaron sus ausencias para no confundir un error de "
                "acceso con fotos borradas"
            )
            if summary.scan_phase.reason is None:
                summary.scan_phase.reason = reason
            logger.warning(
                "El recorrido de «%s» no fue completo: %s directorios fallaron",
                record.name,
                scanner.directory_errors,
            )

    def _flush_seen(
        self, media_library_id: int, buffer: list[str], *, force: bool = False
    ) -> list[str]:
        if not buffer:
            return buffer
        if not force and len(buffer) < self.batch_size:
            return buffer
        self.catalog.add_seen(media_library_id, buffer)
        self.catalog.commit()
        return []

    def _make_scanner(self, root: Path) -> MediaLibraryScanner:
        """El scanner de una biblioteca: inyectado o el de siempre (ADR 0009).

        La política Apple se aplica **por biblioteca** mirando la raíz
        (ADR 0010, Decisión 9): el resto de bibliotecas recorren su raíz
        entera. Si la política es incompatible con la raíz (raíz relativa
        incluida ausente), ``MediaLibraryScanner.scan`` lo eleva como
        ``MediaLibraryError`` antes de procesar ningún fichero.
        """
        source = self.scanner
        if source is not None:
            return source(root)
        policy = (
            apple_photos_scan_policy() if is_apple_photos_library(root) else None
        )
        return MediaLibraryScanner(root, policy=policy)


    def _process_file(
        self, scanned, summary: IndexingSummary, record: NamedMediaLibraryRow
    ) -> None:
        now = _iso(self._now())
        signature = scanned.signature
        existing = self.catalog.get_file(record.id, scanned.rel_path)

        if existing is None:
            self._index_new(scanned, summary, record, now)
            return

        same_signature = self._same_signature(existing, signature)
        if not self.options.full and same_signature:
            if existing.status == "present":
                summary.unchanged += 1
            else:
                self.catalog.mark_file_present(record.id, scanned.rel_path, now)
                logger.info("La foto reaparece en %s", scanned.rel_path)
                summary.unchanged += 1
            return

        # Firma distinta o modo --full: hay que leer y hashear.
        try:
            media_hash, fresh, hashed_bytes = self._stable_hash(scanned.path)
        except (HashError, OSError) as exc:
            summary.errors += 1
            logger.warning("No se pudo hashear %s: %s", scanned.rel_path, exc)
            return

        summary.hashed_bytes += hashed_bytes
        summary.hashed_files += 1
        if media_hash == existing.media_hash:
            self.catalog.update_file_signature(
                media_library_id=record.id,
                rel_path=scanned.rel_path,
                media_hash=media_hash,
                size=fresh.size,
                mtime_ns=fresh.mtime_ns,
                inode=fresh.inode,
                device=fresh.device,
                now=now,
            )
            summary.unchanged += 1
            return

        self.catalog.insert_photo(
            media_hash,
            scanned.path.suffix.lower(),
            None,
            now,
        )
        self.catalog.update_file_signature(
            media_library_id=record.id,
            rel_path=scanned.rel_path,
            media_hash=media_hash,
            size=fresh.size,
            mtime_ns=fresh.mtime_ns,
            inode=fresh.inode,
            device=fresh.device,
            now=now,
        )
        summary.modified += 1
        logger.info("Contenido modificado en %s", scanned.rel_path)

    def _index_new(
        self, scanned, summary: IndexingSummary, record: NamedMediaLibraryRow, now: str
    ) -> None:
        try:
            media_hash, fresh, hashed_bytes = self._stable_hash(scanned.path)
        except (HashError, OSError) as exc:
            summary.errors += 1
            logger.warning("No se pudo hashear %s: %s", scanned.rel_path, exc)
            return

        summary.hashed_bytes += hashed_bytes
        summary.hashed_files += 1
        self.catalog.insert_photo(
            media_hash,
            scanned.path.suffix.lower(),
            None,
            now,
        )
        self.catalog.insert_file(
            media_library_id=record.id,
            rel_path=scanned.rel_path,
            media_hash=media_hash,
            size=fresh.size,
            mtime_ns=fresh.mtime_ns,
            inode=fresh.inode,
            device=fresh.device,
            now=now,
        )
        summary.added += 1
        logger.info("Nueva imagen en %s", scanned.rel_path)

    def _stable_hash(self, path) -> tuple[str, FileSignature, int]:
        """Hashea comprobando que la firma no cambió durante la lectura."""
        for _ in range(2):
            before = _stat_signature(path)
            media_hash = self.hasher.hash_file(path)
            after = _stat_signature(path)
            if before == after:
                return media_hash, after, before.size
        raise HashError("El fichero cambió durante la lectura")

    @staticmethod
    def _same_signature(existing: FileRow, signature: FileSignature) -> bool:
        return (
            existing.size == signature.size
            and existing.mtime_ns == signature.mtime_ns
            and existing.inode == signature.inode
            and existing.device == signature.device
        )

    def _extract_metadata(self, summary: IndexingSummary) -> None:
        after_hash: str | None = None
        while True:
            targets = self.catalog.fetch_metadata_batch(
                full=self.options.full,
                after_hash=after_hash,
                limit=self.metadata_batch_size,
            )
            if not targets:
                break

            paths = [
                target.media_library_path / target.rel_path for target in targets
            ]
            logger.info(
                "Extrayendo metadatos de %d ficheros (desde %s)",
                len(targets),
                targets[0].rel_path,
            )
            outcomes = self.extractor.extract_batch(paths)
            now = _iso(self._now())

            for target, path in zip(targets, paths):
                outcome = outcomes.get(path)
                if outcome is None:
                    outcome = ExtractionOutcome(error="El extractor no devolvió resultado")
                if outcome.error is not None:
                    self.catalog.update_metadata_error(target.hash, outcome.error, now)
                    summary.errors += 1
                    logger.warning(
                        "No se pudieron extraer metadatos de %s: %s",
                        target.rel_path,
                        outcome.error,
                    )
                elif outcome.metadata is not None:
                    self.catalog.update_metadata(target.hash, outcome.metadata, now)
                    summary.metadata_extracted += 1
                else:
                    self.catalog.update_metadata_error(
                        target.hash, "El extractor devolvió un resultado vacío", now
                    )
                    summary.errors += 1

            self.catalog.commit()
            after_hash = targets[-1].hash

    # ------------------------------------------------------------------
    # Geocodificación inversa como fase del pipeline
    # ------------------------------------------------------------------
    def _run_geocode_phase(self, summary: IndexingSummary, run_id: int) -> None:
        geocode = summary.geocode
        geocode.dry_run = self.options.dry_run
        try:
            if self.options.dry_run:
                self._geocode_dry_run(summary)
            elif self.geocoder is None:
                geocode.status = "skipped"
                geocode.reason = "sin geocodificador configurado"
            else:
                self._geocode(summary)
        except KeyboardInterrupt:
            geocode.status = "partial"
            geocode.reason = "Interrumpido con SIGINT"
            try:
                self.catalog.commit()
            except Exception:
                logger.debug(
                    "No se pudo cerrar la transacción al interrumpir geocodificar",
                    exc_info=True,
                )
            raise
        self.catalog.record_phase(
            run_id,
            "geocode",
            status=geocode.status,
            reason=geocode.reason,
            candidates=geocode.candidates,
            processed=geocode.geocoded_ok,
            errors=geocode.geocoded_error,
            cache_hits=geocode.cache_hits,
            http_requests=geocode.http_requests,
            now=_iso(self._now()),
        )

    def _geocode_dry_run(self, summary: IndexingSummary) -> None:
        """Informe de la fase sin tocar la red ni escribir."""
        geocode = summary.geocode
        full = self.options.full
        geocode.candidates = self.catalog.count_geocode_candidates(full=full)
        targets = self.catalog.fetch_geocode_targets(full=full, after_hash=None, limit=None)
        cells = {cell_for(target.latitude, target.longitude).key for target in targets}
        geocode.unique_cells = len(cells)
        requested = sum(
            1 for latitude, longitude in cells
            if self.catalog.get_place_cell(latitude, longitude, min_zoom=REVERSE_ZOOM)
            is None
        )
        geocode.http_requests = requested
        geocode.cache_hits = geocode.candidates - requested
        geocode.status = "ok"
        logger.info(
            "Simulación de la fase geocode: %d candidatas, %d celdas a pedir",
            geocode.candidates,
            requested,
        )

    def _geocode(self, summary: IndexingSummary) -> None:
        """Geocodifica las fotos con GPS y sin lugar, con caché por celda."""
        geocode = summary.geocode
        full = self.options.full
        geocoder = self.geocoder
        assert geocoder is not None  # la fase solo arranca con servicio
        geocode.candidates = self.catalog.count_geocode_candidates(full=full)

        after_hash: str | None = None
        stop_reason: str | None = None
        while stop_reason is None:
            targets = self.catalog.fetch_geocode_targets(
                full=full,
                after_hash=after_hash,
                limit=self.geocode_batch_size,
            )
            if not targets:
                break

            for target in targets:
                cell = cell_for(target.latitude, target.longitude)
                record = self.catalog.get_place_cell(
                    cell.latitude, cell.longitude, min_zoom=REVERSE_ZOOM
                )
                if record is not None:
                    geocode.cache_hits += 1
                    logger.debug(
                        "Lugar en caché para la coordenada %s,%s (celda %s,%s)",
                        target.latitude, target.longitude,
                        cell.latitude, cell.longitude,
                    )
                else:
                    logger.info(
                        "Pidiendo metadatos de localización para la coordenada %s,%s",
                        target.latitude, target.longitude,
                    )
                    try:
                        record = geocoder.reverse(cell.latitude, cell.longitude)
                    except GeocodingResponseError as exc:
                        # Respuesta no interpretable: error de esta foto, la
                        # fase continúa con el resto.
                        self.catalog.update_place_error(
                            target.hash, str(exc), _iso(self._now())
                        )
                        geocode.geocoded_error += 1
                        logger.warning("No se pudo geocodificar una celda: %s", exc)
                        continue
                    except GeocodingRejectedError as exc:
                        # Rechazo o fallo de red: parar la fase en el acto.
                        stop_reason = str(exc)
                        break
                    geocode.http_requests += 1
                    self.catalog.put_place_cell(
                        cell.latitude,
                        cell.longitude,
                        record,
                        zoom=REVERSE_ZOOM,
                        now=_iso(self._now()),
                    )
                self.catalog.update_place(target.hash, record, _iso(self._now()))
                geocode.geocoded_ok += 1

            self.catalog.commit()
            after_hash = targets[-1].hash

        geocode.status = "ok"
        if stop_reason is not None:
            geocode.status = "partial"
            geocode.reason = f"La fase se detuvo: {stop_reason}"
            logger.warning("%s", geocode.reason)

    # ------------------------------------------------------------------
    # Importación de Apple (fase apple-import, ADR 0009)
    # ------------------------------------------------------------------
    def _run_apple_import_phase(self, summary: IndexingSummary, run_id: int) -> None:
        """Lanza la fase ``apple-import``: favoritos y personas de Apple.

        Solo lee ``Photos.sqlite`` de los paquetes Apple declarados y
        disponibles y escribe en el catálogo; no recorre el paquete ni
        toca la red (§ 7). Un fallo del lector de Apple deja la fase en
        ``error`` explícito **sin abortar la pasada**.
        """
        apple = summary.apple_import
        try:
            if self.options.dry_run:
                apple.status = "skipped"
                apple.reason = "Simulación (--dry-run): la fase no escribe"
            elif self.apple_library_factory is None:
                apple.status = "skipped"
                apple.reason = (
                    "Importación de Apple no activada ([apple_photos] "
                    "enabled = true)"
                )
            else:
                self._apple_import(summary)
        except KeyboardInterrupt:
            apple.status = "partial"
            apple.reason = "Interrumpido con SIGINT"
            try:
                self.catalog.commit()
            except Exception:
                logger.debug(
                    "No se pudo cerrar la transacción al interrumpir "
                    "la importación de Apple",
                    exc_info=True,
                )
            raise
        self.catalog.record_phase(
            run_id,
            "apple-import",
            status=apple.status,
            reason=apple.reason,
            processed=apple.favorites_imported + apple.persons_imported,
            errors=apple.errors,
            now=_iso(self._now()),
        )

    def _apple_import(self, summary: IndexingSummary) -> None:
        """Importa el estado de cada biblioteca Apple disponible."""
        apple = summary.apple_import
        media_libraries = self._apple_media_libraries()
        if not media_libraries:
            apple.status = "skipped"
            apple.reason = (
                "Ninguna biblioteca declarada es un paquete de Apple Photos"
            )
            return
        failures: list[str] = []
        succeeded = 0
        for record, root in media_libraries:
            try:
                self._import_apple_media_library(record, root, summary)
            except KeyboardInterrupt:
                apple.status = "partial"
                apple.reason = "Interrumpido con SIGINT"
                raise
            except (ApplePhotosError, sqlite3.Error) as exc:
                failures.append(f"«{record.name}»: {exc}")
                apple.errors += 1
                logger.error(
                    "La fase apple-import falló para la biblioteca «%s»: %s",
                    record.name,
                    exc,
                )
            else:
                succeeded += 1
        self.catalog.commit()
        if failures:
            apple.status = "partial" if succeeded else "error"
            apple.reason = "; ".join(failures)
        else:
            apple.status = "ok"

    def _apple_media_libraries(self) -> list[tuple[NamedMediaLibraryRow, Path]]:
        """Las bibliotecas declaradas que son paquetes Apple disponibles."""
        targets: list[tuple[NamedMediaLibraryRow, Path]] = []
        for declared in self.media_libraries:
            record = self.catalog.get_named_media_library(declared.name)
            if record is None or record.state != "active":
                continue
            if not is_apple_photos_library(declared.path):
                continue
            if availability_state(declared.path) != AVAILABLE:
                logger.warning(
                    "La biblioteca «%s» no está disponible: la fase "
                    "apple-import no la importa en esta pasada",
                    declared.name,
                )
                continue
            targets.append((record, declared.path))
        return targets

    def _import_apple_media_library(
        self,
        record: NamedMediaLibraryRow,
        root: Path,
        summary: IndexingSummary,
    ) -> None:
        """Lee ``Photos.sqlite`` de una biblioteca y aplica su estado."""
        factory = self.apple_library_factory
        assert factory is not None  # la fase solo corre con lector
        apple_library = factory(root)
        try:
            snapshot = apple_library.read_snapshot()
            self._apply_apple_media_library_state(record, snapshot, summary)
            self.catalog.commit()
        finally:
            apple_library.close()

    def _apply_apple_media_library_state(
        self,
        record: NamedMediaLibraryRow,
        snapshot: AppleSnapshot,
        summary: IndexingSummary,
    ) -> None:
        """Resuelve el vínculo catálogo ↔ asset y aplica el estado deseado.

        El vínculo sale del ``rel_path`` presente (``originals/<h>/<UUID>.<ext>``
        → ``apple_uuid``, § 9); lo que Apple ya no tiene se revoca solo en
        filas ``source = 'import'`` (§ 12) y lo no resoluble se cuenta (§ 7).
        """
        apple = summary.apple_import
        now = _iso(self._now())
        linked: dict[str, str] = {}
        for rel_path, media_hash in self.catalog.present_rel_paths(record.id):
            uuid = apple_uuid_from_rel_path(rel_path)
            if uuid is None:
                continue
            self.catalog.set_apple_uuid(media_hash, uuid, now)
            linked[uuid] = media_hash

        for uuid, asset in snapshot.assets.items():
            media_hash = linked.get(uuid)
            if media_hash is None:
                # Assets que Apple quiere marcar pero el catálogo no
                # tiene (vídeos, originales en la nube, no indexados).
                if asset.favorite or asset.persons:
                    apple.unresolved += 1
                continue
            self._apply_apple_asset_state(media_hash, asset, summary)

        for uuid, media_hash in linked.items():
            if uuid in snapshot.assets:
                continue
            # El asset ya no está en Apple (borrado del catálogo de
            # Photos): su estado importado se revoca.
            self._revoke_imported_state(media_hash)

    def _apply_apple_asset_state(
        self, media_hash: str, asset, summary: IndexingSummary
    ) -> None:
        """Upsert idempotente del estado de un asset resuelto (§ 10-§ 12)."""
        apple = summary.apple_import
        now = _iso(self._now())
        if asset.favorite:
            if self.catalog.upsert_imported_favorite(media_hash, now):
                apple.favorites_imported += 1
        else:
            self.catalog.revoke_imported_favorite(media_hash)

        desired: dict[tuple[str, float, float, float, float], Tag] = {}
        for person in asset.persons:
            tag = self.catalog.ensure_person_tag(person.name, now)
            key = (
                normalize_tag_name(person.name),
                person.region_x,
                person.region_y,
                person.region_w,
                person.region_h,
            )
            desired[key] = tag
            if self.catalog.insert_imported_person_assignment(
                media_hash,
                tag,
                region=(person.region_x, person.region_y,
                        person.region_w, person.region_h),
                now=now,
            ):
                apple.persons_imported += 1

        for row in self.catalog.imported_person_assignments(media_hash):
            key = (
                row.name_normalized,
                row.region_x if row.region_x is not None else -1.0,
                row.region_y if row.region_y is not None else -1.0,
                row.region_w if row.region_w is not None else -1.0,
                row.region_h if row.region_h is not None else -1.0,
            )
            if key not in desired:
                self.catalog.delete_imported_assignment(row.id)

    def _revoke_imported_state(self, media_hash: str) -> None:
        """Revoca el estado importado de una foto cuyo asset ya no está."""
        self.catalog.revoke_imported_favorite(media_hash)
        for row in self.catalog.imported_person_assignments(media_hash):
            self.catalog.delete_imported_assignment(row.id)

    # ------------------------------------------------------------------
    # Registro de fases en el catálogo
    # ------------------------------------------------------------------
    def _record_phase(
        self,
        run_id: int,
        summary: IndexingSummary,
        phase: str,
        *,
        status: str,
        reason: str,
    ) -> None:
        """Registra una fase no ejecutada y la refleja en el resumen."""
        if phase == "geocode":
            summary.geocode.status = status
            summary.geocode.reason = (
                reason if summary.geocode.reason is None else summary.geocode.reason
            )
        elif phase == "apple-import":
            summary.apple_import.status = status
            summary.apple_import.reason = (
                reason
                if summary.apple_import.reason is None
                else summary.apple_import.reason
            )
        else:
            summary.scan_phase.status = status
            summary.scan_phase.reason = reason
        self.catalog.record_phase(run_id, phase, status=status, reason=reason,
                                  now=_iso(self._now()))

    def _record_interrupted_phases(
        self, run_id: int, summary: IndexingSummary, completed: set[str]
    ) -> None:
        """Registra la fase interrumpida como ``partial`` y el resto ``skipped``."""
        interrupt_recorded = False
        for phase in INDEXING_PHASES:
            if phase in completed:
                continue
            if interrupt_recorded:
                self._record_phase(
                    run_id, summary, phase, status="skipped",
                    reason="La pasada se interrumpió en una fase anterior",
                )
                continue
            interrupt_recorded = True
            phase_result = self._phase_result(summary, phase)
            status = phase_result.status if phase_result.status == "partial" else "partial"
            reason = phase_result.reason or "Interrumpido con SIGINT"
            self.catalog.record_phase(run_id, phase, status=status, reason=reason,
                                      now=_iso(self._now()))

    def _record_pending_phases_as_error(
        self, run_id: int, summary: IndexingSummary, completed: set[str]
    ) -> None:
        """Marca como ``error`` la fase en curso y ``skipped`` el resto.

        Solo se llama cuando una excepción fatal abortó la pasada; las
        fases que no llegaron a ejecutarse quedan registradas.
        """
        failed_recorded = False
        for phase in INDEXING_PHASES:
            if phase in completed:
                continue
            failed = not failed_recorded
            failed_recorded = True
            status = "error" if failed else "skipped"
            reason = (
                "La pasada abortó con un error fatal en esta fase"
                if failed else "La pasada abortó en una fase anterior"
            )
            self._record_phase(run_id, summary, phase, status=status, reason=reason)

    @staticmethod
    def _phase_result(summary: IndexingSummary, phase: str) -> PhaseResult:
        """El ``PhaseResult`` de una fase para el registro de interrupciones."""
        if phase == "scan":
            return summary.scan_phase
        if phase == "apple-import":
            return PhaseResult(
                status=summary.apple_import.status,
                reason=summary.apple_import.reason,
            )
        return PhaseResult(status=summary.geocode.status, reason=summary.geocode.reason)


def _apply_phase_status(summary: IndexingSummary) -> None:
    """Deriva el estado de la pasada del estado de sus fases.

    Una pasada es ``partial`` si alguna fase ejecutada terminó parcial; el
    resto del estado (``interrupted``/``error``) lo decide quien captura la
    excepción correspondiente.
    """
    partial: list[tuple[str, str | None]] = []
    if summary.scan_phase.status == "partial":
        partial.append(("scan", summary.scan_phase.reason))
    if summary.geocode.status == "partial":
        partial.append(("geocode", summary.geocode.reason))
    if summary.apple_import.status in ("partial", "error"):
        # Una fase en ``error`` explícito no abortó la pasada, pero el
        # resumen no puede presentarse como ``ok``.
        partial.append(("apple-import", summary.apple_import.reason))

    if not partial:
        summary.status = "ok"
        summary.partial_reason = None
        return

    summary.status = "partial"
    motive = next((reason for _, reason in partial if reason), None)
    summary.partial_reason = motive or "; ".join(f"{name} parcial" for name, _ in partial)
