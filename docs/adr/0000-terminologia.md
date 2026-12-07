# ADR 0000 — Terminología: biblioteca / media library

- **Estado:** aceptada
- **Fecha:** 2026-12-03
- **Decide:** Jose
- **Ámbito:** el nombre del directorio con contenido a indexar (fotos y vídeos), su uso en prosa española e inglesa, los identificadores que lo representan en código y la compatibilidad de las tres versiones afectadas. Aplica a todo el árbol versionado salvo los informes históricos de `prompts/`.
- **Relacionado:** [ADR 0001](0001-configuracion.md), [ADR 0007](0007-exportar-importar-metadatos.md), [ADR 0008](0008-resolucion-de-ubicaciones.md), [ADR 0009](0009-indexado-apple-photos.md), [ADR 0010](0010-bibliotecas-distribuidas.md). Enmienda con nota de adopción los ADR 0001–0011.

## Contexto

El proyecto llamaba «fototeca» al directorio con contenido a indexar, mientras
el código usaba `library` y la UI y los tests usaban «biblioteca» como sinónimo.
Cuando el roadmap incorporó vídeo apareció además «fotovideoteca», sin que
ninguno de los tres nombres definiera qué designaba: el conjunto de ítems o el
directorio. Esta falta de glosario producía textos que hablaban solo de fotos,
identificadores renombrados a medias y decisiones duplicadas en varios ADR.

## Decisión

### 1. Términos y casing

- Español: `biblioteca`. Inglés: `media library`.
- Minúscula salvo al inicio de frase, como cualquier palabra, en prosa y en
  docstrings. En código se aplica la convención del lenguaje: `media_library`,
  `MediaLibrary`, `FOTO_MEDIA_LIBRARY`.
- Primera mención de cada documento: «la biblioteca (media library, directorio
  de fotos y vídeos a indexar)».

### 2. Definición

Una biblioteca / media library es **un directorio que contiene contenido a
indexar (fotos y vídeos)**. Cada raíz declarada en la configuración es una
biblioteca: una configuración con N raíces declara N bibliotecas y `:libraries`
muestra N filas. No es el conjunto de ítems; ese conjunto se nombra con
«fotos», «vídeos» o «medios» según el caso.

### 3. Glosario

| Concepto | Término canónico | No usar | Nota |
| --- | --- | --- | --- |
| Directorio con contenido a indexar (fotos y vídeos) | `biblioteca` (es) / `media library` (en) | fototeca, fotovideoteca, *photo library* | Minúscula salvo inicio de frase. Primera mención: «la biblioteca (media library, directorio de fotos y vídeos a indexar)». |
| Cada raíz declarada en la configuración | una biblioteca / a media library | «ubicación de la biblioteca» (la biblioteca **es** la raíz) | `[[media_library]]` con `name`, `path` y `tier`; una entrada por biblioteca. |
| Directorio de metainformación | `.foto/` | — | Nombre congelado; no se renombra. |
| Un ítem individual | foto / vídeo / **medio** cuando se habla de ambos | «foto» para vídeos | «no hay medios», «visor de medios», «N medios no visibles». |
| Biblioteca de Apple Photos | `biblioteca de Apple Photos` / `Apple Photos library` | traducir el nombre del producto | `Photos Library.photoslibrary`, `Photos.sqlite` se conservan tal cual. |
| Identificadores y esquema | `media_library`, `MediaLibrary`, `FOTO_MEDIA_LIBRARY`, tabla `media`, `media_hash`, `media_tags`, `MediaItem`, `MediaGrid` | `library`, `Photo`, `photos`, `photo_hash` en código nuevo | Renombrados con migración; tabla completa en § 4. |
| Comando de bibliotecas | `:libraries` | `:location`, `:locations`, `:library` | Muestra las bibliotecas disponibles: cada fila es un directorio declarado (nombre, tier, ruta, estado y nº de medios). `:sort location` sigue siendo geográfico. |

### 4. Renombrado de identificadores

| Antes | Después | Superficie |
| --- | --- | --- |
| `[library]` / `[library].path` (v1) | `[media_library]` (v3) | `config.toml`, ADR 0001/0008 |
| `[[library.locations]]` (v2) | `[[media_library]]` repetido (v3) | config, resolver, sync, CLI, UI |
| `FOTO_LIBRARY` | `FOTO_MEDIA_LIBRARY` | `resolver.py`, entorno, tests |
| `library_path` | `media_library_path` | UI, resolver, indexer |
| tabla `photos` | tabla `media` | `catalog.py`, SQL, export/import, `filter_sql.py` |
| tabla `photo_tags` | tabla `media_tags` | `tags.py`, `catalog.py` |
| tabla `locations` (raíces) | tabla `media_libraries` | `catalog.py`, `sync.py`, panel |
| columna `files.photo_hash` | `files.media_hash` | `catalog.py`, todo el SQL |
| `photo_hash` (Python/JSON) | `media_hash` | core, storage, transfer, UI, thumbnails |
| `Photo` (modelo de UI) | `MediaItem` | `ui/models.py`, filtros, tests |
| `PhotoTag` | `MediaTag` | `ui/models.py` |
| `LibraryScanner` | `MediaLibraryScanner` | `core/scanner.py`, indexer, tests |
| `PhotoCanvas`, `PhotoViewer` | `MediaCanvas`, `MediaViewer` | `ui/canvas.py` |
| `PhotoGrid` | `MediaGrid` | `ui/grid.py` |
| `PhotoWindow` | `MediaWindow` | `ui/window.py` |
| `ui/locations.py` | `ui/libraries.py` | imports, panel, tests |
| `photos_total`, `duplicate_photos`, `pruned_photos` | `media_total`, `duplicate_media`, `pruned_media` | `core/indexing.py`, resumen JSON, CLI |
| campo `photo` / `photo_hash` del JSON de transfer | `media` / `media_hash` (formato v2) | `transfer/model.py`, exporter, importer, ADR 0007 |
| `docs/adr/0010-fototeca-distribuida.md` | `docs/adr/0010-bibliotecas-distribuidas.md` | README, AGENT, ADR, tests |
| variables de `scripts/bench_arranque.py` | familia `media_library_*` | bench |
| `LibraryError` | `MediaLibraryError` | `core/errors.py`, `storage/resolver.py`, `core/scanner.py`, `indexer/cli.py` |
| `ENVIRONMENT_LIBRARY` | `ENVIRONMENT_MEDIA_LIBRARY` | `storage/resolver.py` |
| módulo `storage/library.py` | `storage/media_library.py` | imports, resolver, tests |
| módulo `core/library.py` | `core/media_library.py` | imports, UI, tests |
| `CatalogPhoto` | `CatalogMedia` | `core/library.py`, UI, tests |
| `export_library` | `export_media_library` | `transfer/`, CLI |
| `LIBRARY_SECTION`, `LOCATIONS_KEY`, `_validate_library_section`, `_update_library_path`, `AppConfig.library_path` | sustituidos por el lector y el escritor de config v3 | `storage/config.py` |
| `load_library`, `load_library_phases`, `LibraryFirstPhase`, `LibraryLoadPhases`, `LibraryLoadWorker`, `LibraryLoadCancelled`, `set_library`, `set_library_loading`, `library_complete`, `_library_loading`, `_library_snapshot`, `_start_library_load`, `_on_library_*` | la misma familia con `media_library`: `load_media_library`, `MediaLibraryLoadWorker`, `MediaLibraryLoadCancelled`, … | `ui/app.py`, `core/library.py`, bench, tests |
| `Location` (`storage/config.py`), `LocationStatus` (`ui/models.py`), `AppConfig.locations` | `MediaLibrary`, `MediaLibraryStatus`, `AppConfig.media_libraries` | config, UI, tests |
| columna `files.location_id` e índice `files_location_idx` | `files.media_library_id` y `files_media_library_idx`, en el paso v8 | `catalog.py`, SQL |
| `resolve_locations`, `read_locations`, `sync_locations`, `declared_locations`, `_enforce_location_rules` | la misma familia: `resolve_media_libraries`, … | `core/library.py`, `storage/sync.py`, `catalog.py` |
| `insert_named_location`, `NamedLocationRow`, `mark_location_scanned`, `_scan_location`, `location_roots`, `frozen_locations`, `canonical_location`, `default_location`, `DEFAULT_LOCATION_NAME`, `DEFAULT_LOCATION_TIER`, … | la misma familia con `media_library` | `catalog.py`, `core/indexing.py`, `core/library.py` |
| `LocationsOverlay`, `LocationBanner`, `location_banner_text`, `set_locations`, `load_locations`, `render_locations`, … | familia con `librar`: `LibrariesOverlay`, `LibraryBanner`, `library_banner_text`, `set_libraries`, … | `ui/locations.py`, `ui/window.py`, `ui/presentation.py` |
| contadores del resumen `locations_total`, `pruned_locations`, `locations_scanned` | `media_libraries_total`, `pruned_media_libraries`, `media_libraries_scanned` | `core/indexing.py`, resumen JSON, CLI |
| auxiliares de tests con `library` (`_seeded_library`, `fake_load_library_phases`, `_with_library`, …) | renombrados con el identificador de producción que ejercitan | `tests/` |

**Congelado explícitamente:** `.foto/`, el nombre de la app `foto`,
`FOTO_CONFIG`, `FOTO_METADATA`, los nombres de producto de Apple
(`Apple Photos`, `Photos Library.photoslibrary`, `Photos.sqlite`,
`.photoslibrary`), `:sort location` y los nombres de etiquetas del sistema.

### 5. Migración

- **Configuración:** `version = 3` con `[[media_library]]` repetido, una
  entrada por biblioteca. Se leen v1 (`[library].path`) y v2
  (`[[library.locations]]`) con un aviso y se reescriben en v3.
  `FOTO_LIBRARY` pasa de error a lectura heredada con aviso;
  `FOTO_MEDIA_LIBRARY` manda si ambas están definidas. `--library` no existe.
- **Catálogo:** la migración avanza **un paso por ADR que toca el esquema**,
  siempre in situ y en una transacción única, conservando ids,
  `created_at`/`updated_at`, etiquetas, favoritos, lugares y estados
  `present`/`missing`: **v8** en ADR 0010 (tabla de raíces `locations` →
  `media_libraries`; columna `files.location_id` → `media_library_id` e
  índice), **v9** en ADR 0002 (`photos` → `media`; `files.photo_hash` →
  `files.media_hash`) y **v10** en ADR 0006 (`photo_tags` → `media_tags`).
  El catálogo no se descarta ni se regenera. Los pasos históricos
  `_migrate_to_v2`…`_migrate_to_v7` no se tocan.
- **Export/import:** `FORMAT_VERSION = 2`; el importador acepta v1 (`photo`,
  `photo_hash`) y v2 (`media`, `media_hash`); el exportador escribe solo v2.

### 6. Ítems y nombres de Apple

«Foto» nombra un ítem fotográfico, «vídeo» un ítem de vídeo y «medio/medios»
el conjunto cuando no interesa distinguir. Los nombres de producto de Apple no
se traducen ni se adaptan.

### 7. Comandos

El comando de bibliotecas es `:libraries`, descrito como «bibliotecas de medios
disponibles». `:sort location` sigue siendo la ordenación geográfica. No se
crean `:library`, `:location` ni `:locations`.

### 8. Alcance histórico

Los informes de `prompts/` son registros históricos y no se reescriben. Solo
las dos plantillas vivas se actualizan a «biblioteca del dueño».

### 9. Consecuencias sobre los ADR

Este ADR es el canónico en terminología. Los ADR 0001–0011 conservan su
numeración y sus decisiones y reciben una nota de adopción. El fichero
`0010-fototeca-distribuida.md` pasa a `0010-bibliotecas-distribuidas.md`. No se
crea ADR 0012.

## Consecuencias

- Positivas: un solo nombre para el directorio, una definición explícita y una
  tabla de renombrado única; las decisiones de los 11 ADR quedan intactas.
- Negativas: tres contratos versionados (config v3, esquema v8, formato v2)
  exigen lectura retrocompatible; el renombrado tiene coste en código y tests.
- Ejecutado: el plan por ADR de
  `prompts/media-library-terminologia-por-adr.md` (§ 8) se aplicó completo
  entre el 2026-12-05 y el 2026-12-06 — las fases ADR 0000 a 0011 con los
  prompts `prompts/ejecutar-media-library-adr-*.md` y el cierre con
  [`prompts/ejecutar-media-library-cierre.md`](../prompts/ejecutar-media-library-cierre.md).
  Verificación final: 0 apariciones del término prohibido fuera de este ADR,
  0 identificadores con `library` fuera de las excepciones que fija el test
  de regresión (`tests/test_media_library_terminology.py`), configuración
  v3, esquema v10 y formato de export/import v2; suite completa (1358 tests)
  y `ruff` en verde. Sin pendientes.
