"""Excepciones propias del núcleo y de los adaptadores de almacenamiento."""

from __future__ import annotations


class FotoError(Exception):
    """Error base del proyecto."""


class IndexingError(FotoError):
    """Error del proceso de indexado."""


class MediaLibraryError(IndexingError):
    """La biblioteca no existe, no es válida o no se puede preparar."""


class HashError(IndexingError):
    """No se pudo calcular un hash estable del contenido."""


class ScanError(IndexingError):
    """Error al recorrer la biblioteca."""


class MetadataError(IndexingError):
    """Error no recuperable del extractor de metadatos."""


class GeocodingError(IndexingError):
    """Error de la fase de geocodificación inversa."""


class GeocodingRejectedError(GeocodingError):
    """El servicio rechazó la petición (o la red no respondió).

    La fase de geocodificación se detiene en el acto sin marcar error en
    ninguna foto: lo pendiente se retoma en la siguiente pasada.
    """


class GeocodingResponseError(GeocodingError):
    """Respuesta no interpretable o vacía para una foto concreta.

    Se marca esa foto como ``error`` y la fase continúa con el resto.
    """


class ApplePhotosError(IndexingError):
    """La base de datos de Apple Photos no existe o no es interpretable.

    Elevada por el lector de ``Photos.sqlite`` cuando falta el fichero o el
    modelo no tiene las tablas/columnas esperadas (ADR 0009, § 8): la fase
    ``apple-import`` la reporta como fase en ``error`` sin abortar la pasada.
    """


class CatalogError(FotoError):
    """Error del catálogo SQLite."""


class CatalogVersionError(CatalogError):
    """El catálogo usa una versión de esquema no soportada."""


class TagError(FotoError):
    """Error al normalizar, resolver o escribir etiquetas (ADR 0006)."""


class TransferError(FotoError):
    """Error de exportación o importación JSON de metadatos (ADR 0007)."""


class LockError(FotoError):
    """No se pudo usar el lock del indexador."""


class LockBusyError(LockError):
    """Otro proceso mantiene el lock del indexador."""
