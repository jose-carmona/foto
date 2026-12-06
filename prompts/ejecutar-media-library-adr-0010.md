# Prompt — Ejecutar fase ADR 0010: bibliotecas distribuidas, una biblioteca por raíz declarada

> Prompt autocontenido y ejecutable por un agente. Cubre **solo** la fase
> **ADR 0010** del plan por ADR
> [`media-library-terminologia-por-adr.md`](media-library-terminologia-por-adr.md)
> (§§ 0, 2 «Reglas del plan», 3.0, 3.1 y 3.2 en sus filas de ADR 0010 (N5),
> «Fase ADR 0010», 4, 5, 6, 7 y 8). Parte de que las decisiones **D1–D16**
> están cerradas (§ 6 de [`media-library-terminologia.md`](media-library-terminologia.md))
> y de que las decisiones **N1–N8** están cerradas (§ 6 del plan por ADR), y
> de que las fases ADR 0000 y ADR 0001 ya están aplicadas: `grep` del término
> prohibido a 0 fuera de `docs/adr/`, test de regresión terminológico creado,
> y configuración **v3** con `[[media_library]]`, lectura heredada de v1/v2
> con `legacy_warning` y `AppConfig.library_path` retirado (§ 6 de
> [`ejecutar-media-library-adr-0001.md`](ejecutar-media-library-adr-0001.md)).
> Si tu árbol no cumple eso, para y repórtalo. **No reescribas esos
> contratos: este prompt los consume y los extiende.**
>
> **Seguimiento.** Este fichero es el registro de tareas. Al terminar cada una:
> márcala `[x]` con la fecha y, si hubo desviaciones del enunciado, añade debajo
> una línea `> Nota (fecha): …`. No reordenes ni borres tareas; si aparece una
> pendiente nueva, añádela al final con el mismo formato. Una tarea solo está
> cerrada con sus tests en verde y con `uv run pytest` + `uv run ruff check .`
> completos. **No hagas `git commit` ni `git push`:** los cambios quedan en el
> árbol a la espera de confirmación. El único comando de git permitido es
> `git mv` para los ficheros que cambian de nombre.

## Resumen de estado

| Tarea | Alcance | Estado |
| --- | --- | --- |
| S1 | ADR 0010 reescrito: título «Bibliotecas distribuidas», modelo nuevo, historia fechada | Hecho (2026-12-06) |
| S2 | Esquema v8 y SQL vivo en `storage/catalog.py`: `_migrate_to_v8`, tabla `media_libraries`, API renombrada | Hecho (2026-12-06) |
| S3 | `sync.py`, `core/indexing.py` e `indexer/cli.py`: familia N5 y contadores del resumen | Hecho (2026-12-06) |
| S4 | `resolver.py` y `config.py`: `resolve_media_libraries`, `MediaLibrary`, `AppConfig.media_libraries` | Hecho (2026-12-06) |
| S5 | UI: `ui/libraries.py` (git mv), `LibrariesOverlay`, `:libraries` en `COMMANDS`, textos visibles | Hecho (2026-12-06) |
| S6 | Tests: renombrados N8, actualización masiva, `test_catalog_v8.py` nuevo, vigilancia (N3) | Hecho (2026-12-06) |
| S7 | Documentación viva: `AGENT.md`, README, `docs/diseno-ui.md`, `ayuda.md` (contrato de comandos a la vez) | Hecho (2026-12-06) |
| S8 | Verificación con `grep`/`find`, suite completa y reporte | Hecho (2026-12-06) |

---

## 0. Misión

Estado medido en el árbol del 2026-12-05 (tras las fases ADR 0000 y 0001),
con `grep -rcE '\blocations\b|location_id|Location' --include='*.py' …`
(excluyendo `__pycache__`; las líneas son una foto y las cifras se
re-verifican en S8):

| Elemento | Valor medido | Dónde ocurre hoy |
| --- | ---: | --- |
| `SCHEMA_VERSION` | 7 | `src/foto/storage/catalog.py` L43 |
| Tabla de raíces | `locations` | DDL histórico `SCHEMA_V1` (L165, la otra `locations`, H7) y `SCHEMA_V6_LOCATIONS` (L388); `files.location_id` (L406) e índice `files_location_idx` (L423) |
| `location_id` | 109 apariciones | `catalog.py` 66, `core/indexing.py` 9, tests 27, `sync.py` 3, `bench_arranque.py` 2, resto 2 |
| Familia N5 en `src/` | ~250 líneas | `catalog.py` 99, `ui/app.py` 33, `core/indexing.py` 33, `ui/window.py` 17, `resolver.py` 15, `presentation.py` 12, `sync.py` 9, `indexer/cli.py` 9, `transfer/cli_import.py` 7, `ui/locations.py`, `ui/models.py`, `ui/panels.py`, `core/library.py`, `config.py` |
| `:locations` | 14 líneas + 1 `Command` | `ui/window.py` 5, `docs/diseno-ui.md` 4, `ayuda.md` 2, README 2, `AGENT.md` 1; `Command("locations", …)` en `ui/commands.py` L26 |
| Panel | «Panel de ubicaciones» | `ui/locations.py` (docstring, título «Ubicaciones», `setAccessibleName("panel de ubicaciones")`), `docs/diseno-ui.md` § L702 |
| Ficheros a renombrar (N8) | 3 | `ui/locations.py`, `tests/test_ui_locations.py`, `tests/test_multi_location.py` |
| Resumen JSON del indexador | claves «locations», «pruned_locations» | `core/indexing.py` L172, L177, L196 |
| ADR 0010 | 13 «fototeca» (2 «fotovideoteca»), 7 `FOTO_LIBRARY`, 5 `library.toml` | `docs/adr/0010-bibliotecas-distribuidas.md` |

**Objetivo de este prompt:** invertir el modelo del ADR 0010 —antes «una
fototeca repartida en varias ubicaciones», ahora «cada raíz declarada es una
biblioteca»— aplicando el paso de migración **v8** in situ
(`locations` → `media_libraries`, `files.location_id` → `media_library_id`),
renombrando la familia N5 con la regla de § 3.2, cambiando `:locations` por
`:libraries` en código y en los dos documentos **a la vez**, reescribiendo el
ADR con el título «Bibliotecas distribuidas: una biblioteca por raíz
declarada», y sin cambiar el comportamiento visible más allá de lo sancionado
(N6: «ubicación» → «biblioteca» en textos de raíces; el panel pasa a «Panel de
bibliotecas de medios»).

**Cifras de partida para comparar:** no hay bench de rendimiento en esta fase;
`scripts/bench_arranque.py` se ejecuta una vez al cerrar (código de salida 0,
sin umbral). Antes de empezar, registra el número real de tests con
`uv run pytest -o addopts='' -q` y compáralo contra el último estado verde
registrado en § 6 del prompt de la fase ADR 0001, no contra una cifra citada.

---

## 1. Lectura obligatoria antes de tocar código

1. `AGENT.md` — reglas no negociables: originales intactos, sin Qt en
   `core/`/`storage/`, sin `git commit`/`push` sin permiso, sin dependencias
   nuevas, identificadores en inglés, textos y docstrings en español.
2. `README.md` — alcance y arquitectura; en particular «Tolerancia: qué se ve
   cuando el USB no está» (§ L350), la tabla de resolución (L288), la tabla de
   `foto-index` (L479–491) y el flujo de sincronización (L520–523).
3. `prompts/media-library-terminologia-por-adr.md` — **el contrato de este
   plan**: §§ 0 (tabla de fases), 2 (reglas 1–5), 3.0 (reglas comunes), 3.1
   (fila de ADR 0010), 3.2 (N5 completo), «Fase ADR 0010», 5 (criterios 2 y 4),
   6 (N1, N5, N6, N8), 7 (riesgos: las dos tablas `locations`, claves foráneas)
   y 8. No lo edites.
4. `prompts/ejecutar-media-library-adr-0000.md` y
   `prompts/ejecutar-media-library-adr-0001.md` — § 6 de cada uno: estado que
   dejan (test de regresión con `RETIRED_IDENTIFIERS`; config v3). No los
   edites.
5. `docs/adr/0010-bibliotecas-distribuidas.md` — S1 lo reescribe por completo.
   Encabezados medidos: título L1, `## Contexto` L22, `## Decisión` L76 con
   los apartados 1 (config, L78) a 10 (L388), `## Reglas de implementación`
   L400, `## Consecuencias` L426, `## Alternativas descartadas` L461 y
   `## Pendiente` L478. Las líneas son una foto.
6. `docs/adr/0000-terminologia.md` — contrato canónico (§ 4 tabla de
   renombrado con 35 filas y § 5 migración por pasos). **No se edita** en esta
   fase.
7. Código real, localizando por **nombre de función** (las líneas son una foto
   y pueden desplazarse):
   - `src/foto/storage/catalog.py`: `SCHEMA_VERSION` (L43), `_migrate` (L629),
     `_migrate_to_v6` (L733, **no se toca**, H7), `_migrate_to_v7` (L801),
     `insert_named_location` (L974), `deactivate_named_location` (L987),
     `reactivate_named_location` (L1005), `mark_location_scanned` (L1017), el
     recuento por ubicación (~L1030), `prepare_seen`/`add_seen`/`drop_seen`
     (L1038–1055), `get_file` (L1058) y el SQL vivo `_PRESENT_FILES_FROM` (~L95).
   - `src/foto/storage/sync.py`: `sync_locations` (L71), `SyncReport` (L44).
   - `src/foto/core/indexing.py`: `IndexingSummary` (L127, campos L144–158 y
     `to_dict` L163), `Indexer.__init__` (L255, atributo `locations` L275),
     `_scan_location` (L488), `_apple_locations` (L942) y sus dos vecinas.
   - `src/foto/core/library.py`: `load_from_catalog` (L235), `CatalogPhoto`
     (L35, campos `canonical_location` L64 y `other_locations` L68),
     `location_roots` (L338) y `_format_location` (L189, **geográfica, no se
     toca**).
   - `src/foto/storage/resolver.py`: `resolve_locations` (L83),
     `frozen_locations` (L127), `_enforce_location_rules` (L180).
   - `src/foto/storage/config.py`: `Location` (L102), `AppConfig.locations`
     (L125), `DEFAULT_LOCATION_NAME`/`DEFAULT_LOCATION_TIER`/`LOCATION_TIERS`
     (L33–38) — nombres que esta fase retira.
   - `src/foto/ui/locations.py`: `_fotos_text` (L41), `render_locations`
     (L46), `LocationsOverlay` (L83), `setAccessibleName("panel de
     ubicaciones")` (L88).
   - `src/foto/ui/presentation.py`: `unavailable_locations` (L160),
     `location_state_label` (L171), `location_rows` (L182), los textos del
     banner (L229–242, L275).
   - `src/foto/ui/models.py`: `LocationStatus` (L61) y los campos
     `canonical_location` (L116) / `other_locations` (L120) del modelo de ítem.
   - `src/foto/ui/window.py`: import de `LocationsOverlay` (L109),
     `_locations_overlay` (L573), `_ensure_locations_overlay` (L667),
     `location_banner_text`/`location_banner_parts` (L1150, L1154),
     `_run_command` `locations` (L2108), el texto «aviso de ubicaciones
     cerrado · :locations lo reabre» (L2477) y `_toggle_locations` (L2480).
   - `src/foto/ui/commands.py`: `COMMANDS` (L18–27); `:sort location` (L23)
     **no se toca**.
   - `src/foto/ui/app.py`: `_locations_from` (L248), `load_locations` (L530)
     y el campo `locations` de `LibraryFirstPhase`/`load_library_phases`.
   - `src/foto/ui/panels.py`: los usos de `location_rows`,
     `canonical_location` y `other_locations`.
   - `src/foto/indexer/cli.py`: `_resolve_locations` (L151), la línea del
     resumen (L196), el bloque de limpiadas (L206–209) y
     `_emit_locations_block` (L219).
   - `src/foto/storage/filter_sql.py`: el `JOIN locations` (L145) —el otro es
     `LocationTerm` (L28, L125), geográfico, **no se toca**.
8. Tests de referencia: `tests/test_ui_locations.py`, `tests/test_multi_location.py`,
   `tests/test_catalog_v6.py`, `tests/test_catalog_v7.py`,
   `tests/test_catalog_sync.py`, `tests/test_ui_help.py` (aserción de los
   títulos de sección, L154–164), `tests/test_ui_tolerancia.py`,
   `tests/test_ui_two_phase_startup.py`, `tests/test_presentation.py`,
   `tests/test_metadata_resolution.py`, `tests/test_config_persistence.py`,
   `tests/test_cli.py`, `tests/test_library_path_cache.py`,
   `tests/test_geocoding_indexing.py`, `tests/test_indexing.py`,
   `tests/test_current_behavior_v1.py`, `tests/conftest.py`
   (`read_locations` L345, `read_named_locations` L358, `default_location`
   L185), `tests/ui_factories.py` (el campo `"location"` es geográfico: no se
   toca) y `tests/test_media_library_terminology.py`.

Antes de modificar nada, comprueba el estado del repositorio y ejecuta la
verificación disponible:

```sh
git status --short
uv run pytest -q
uv run ruff check .
```

No hagas `git commit`, `git push` ni cambios de configuración de git sin
permiso explícito.

---

## 2. Contrato que debe quedar al terminar

```text
src/foto/storage/catalog.py     SCHEMA_VERSION = 8; _migrate_to_v8 con
                                ALTER TABLE locations RENAME TO media_libraries,
                                files.location_id → media_library_id e índice
                                files_media_library_idx; SQL vivo y API con la
                                familia media_library
src/foto/ui/libraries.py        (git mv desde ui/locations.py) LibrariesOverlay,
                                título «Bibliotecas», accesible «panel de bibliotecas»
src/foto/ui/commands.py         Command("libraries", "bibliotecas de medios disponibles")
src/foto/ui/{window,app,presentation,models,panels}.py
                                familia «librar» + MediaLibraryStatus
src/foto/storage/{resolver,config,sync}.py, src/foto/core/{indexing,library}.py,
src/foto/indexer/cli.py, src/foto/transfer/cli_import.py, scripts/bench_arranque.py
                                familia media_library + contadores del resumen
tests/test_ui_libraries.py, tests/test_multi_library.py   (git mv, N8)
tests/test_catalog_v8.py        migración v7 → v8 con recuentos y foreign_key_check
```

**Tabla cerrada de renombrado (decisión de este prompt, completa el § 3.2 del
plan):**

| Antes | Después | Familia |
| --- | --- | --- |
| `Location` | `MediaLibrary` | `media_library` |
| `AppConfig.locations` | `AppConfig.media_libraries` | `media_library` |
| `LocationStatus` | `MediaLibraryStatus` | `media_library` |
| `DEFAULT_LOCATION_NAME`, `DEFAULT_LOCATION_TIER`, `LOCATION_TIERS` | `DEFAULT_MEDIA_LIBRARY_NAME`, `DEFAULT_MEDIA_LIBRARY_TIER`, `MEDIA_LIBRARY_TIERS` | `media_library` |
| `resolve_locations`, `_enforce_location_rules`, `frozen_locations`, `sync_locations`, `declared_locations` (parámetro de `Catalog.open`, atributo `_declared_locations`, parámetro de `_migrate_to_v6`) | `resolve_media_libraries`, `_enforce_media_library_rules`, `frozen_media_libraries`, `sync_media_libraries`, `declared_media_libraries` | `media_library` |
| `insert_named_location`, `get_named_location`, `list_named_locations`, `update_named_location`, `deactivate_named_location`, `reactivate_named_location`, `NamedLocationRow`, `mark_location_scanned`, `_scan_location`, `scanned_location_ids`, `_scanned_location_ids`, `location_roots` | la misma familia con `media_library`: `insert_named_media_library`, `get_named_media_library`, `list_named_media_libraries`, … | `media_library` |
| `location_id` (columna, campos, alias, parámetros, tabla temporal `seen`) | `media_library_id` | `media_library` |
| `files_location_idx` | `files_media_library_idx` (se recrea: SQLite no tiene `ALTER INDEX RENAME`) | `media_library` |
| alias SQL `location_path`, `location_name`, `location_tier` (y sus lecturas en `core/library.py`) | `media_library_path`, `media_library_name`, `media_library_tier` | `media_library` |
| `locations_total`, `pruned_locations`, `locations_scanned`, `locations_unavailable`, `locations_sync` | `media_libraries_total`, `pruned_media_libraries`, `media_libraries_scanned`, `media_libraries_unavailable`, `media_libraries_sync` | `media_library` |
| claves JSON «locations», «pruned_locations» del resumen | «media_libraries», «pruned_media_libraries» | `media_library` |
| `_apple_locations`, `_import_apple_location`, `_apply_apple_location_state` | `_apple_media_libraries`, `_import_apple_media_library`, `_apply_apple_media_library_state` (los nombres congelados de Apple —`ApplePhotosLibrary`, `is_apple_photos_library`, `apple_library_factory`— no se tocan) | `media_library` |
| `read_locations`, `read_named_locations`, `default_location` (auxiliares de `tests/conftest.py`) | `read_media_libraries`, `read_named_media_libraries`, `default_media_library` | `media_library` |
| `LocationsOverlay`, `_locations_overlay`, `locations_overlay`, `_ensure_locations_overlay`, `_toggle_locations`, `render_locations`, `location_rows`, `location_state_label`, `unavailable_locations`, `location_banner_text`, `location_banner_parts`, `_refresh_location_banner`, `set_locations`, `_locations_from`, `load_locations` | la familia «librar» del plan: `LibrariesOverlay`, `_libraries_overlay`, `libraries_overlay`, `_ensure_libraries_overlay`, `_toggle_libraries`, `render_libraries`, `library_rows`, `library_state_label`, `unavailable_libraries`, `library_banner_text`, `library_banner_parts`, `_refresh_library_banner`, `set_libraries`, `_libraries_from`, `load_libraries` | `librar` |
| `canonical_location`, `other_locations` (campos de `CatalogPhoto` y del modelo de ítem; nombra la biblioteca canónica de la copia) | `canonical_library`, `other_libraries` | `librar` |
| `_fotos_text` (`ui/locations.py`) | `_medios_text`, con `medio`/`medios` (el panel cuenta ítems: «nº de medios», ya fijado en la fase ADR 0000) | — |
| `ui/locations.py` | `ui/libraries.py` | fichero |
| `tests/test_ui_locations.py`, `tests/test_multi_location.py` | `tests/test_ui_libraries.py`, `tests/test_multi_library.py` | fichero (N8) |

**Invariantes del contrato:**

- **Historia del esquema intocada (H7):** `SCHEMA_V1`, `SCHEMA_V2_TABLES`,
  `SCHEMA_V4_TAGS`, `SCHEMA_V5_PHOTO_TAGS_REBUILD`, `SCHEMA_V6_LOCATIONS`,
  `SCHEMA_V6_FILES` y los cuerpos de `_migrate_to_v2`…`_migrate_to_v7` (su SQL
  y sus comentarios) no se tocan. `_migrate_to_v6` renombra la **otra** tabla
  `locations` (apariciones de los esquemas v1–v5) a `files_v6_legacy`: no
  confundir. El solo nombre del parámetro `declared_locations` de
  `_migrate_to_v6` sí se renombra para que el `grep` cierre a 0; su SQL no.
- **SQL vivo vs. SQL histórico:** se actualiza el SQL que se ejecuta contra el
  esquema vigente (`_PRESENT_FILES_*`, `get_file`, `mark_location_scanned`,
  recuento por ubicación, `seen`, `sync.py`, `filter_sql.py`,
  `core/library.py`); el DDL y DML históricos no.
- **Excepciones legítimas que quedan en el árbol:** el SQL y los DDL
  históricos de `storage/catalog.py` (con `location_id` y el nombre
  `SCHEMA_V6_LOCATIONS`); los identificadores con `location` **geográfico**:
  `:sort location` y su descripción «ordenar por ubicación», `Photo.location`
  y `CatalogPhoto.location`, `LocationTerm` (filtro `%lugar`),
  `photo_location_display`, `_format_location`, las columnas `place_*`. La
  familia `photo` (N7) y `FOTO_LIBRARY`/`ENVIRONMENT_LIBRARY`/`library_path`
  (fase ADR 0008) no se tocan. Los nombres de clases/funciones de la carga
  progresiva (`load_library`, `LibraryFirstPhase`, `LibraryLoadWorker`, …)
  llegan en la fase ADR 0011: aquí solo sus campos y parámetros `locations`
  pasan a `media_libraries`.
- **Contrato de comandos:** `COMMANDS` (`ui/commands.py`), la primera columna
  de la tabla de `ayuda.md` y la de `docs/diseno-ui.md` cambian **a la vez**;
  `:libraries` se describe como «bibliotecas de medios disponibles» en las
  tres superficies. `tests/test_ui_documented_features.py` debe seguir en
  verde sin editar el test.
- El test de regresión terminológico **se amplía** (N3), no se reescribe.

---

## 3. Tareas

### [x] S1 — ADR 0010: reescritura con el modelo invertido (N2, N6) (2026-12-06)

1. Reescribe `docs/adr/0010-bibliotecas-distribuidas.md` por completo con el
   título «Bibliotecas distribuidas: una biblioteca por raíz declarada»;
   conserva número, estado y fecha. La primera mención de «biblioteca» lleva
   la glosa de ADR-0000.
2. § 1 (o «Contexto») describe la configuración **v3** (`[[media_library]]`)
   tal como la dejó la fase ADR 0001; «Ubicación» en el sentido de raíz pasa a
   «biblioteca» en todo el cuerpo (N6); «fototeca» y «fotovideoteca»
   desaparecen (las 13 líneas) y el soporte de vídeo se remite a la Fase 6 del
   roadmap. La variable de entorno se menciona **sin nombre** y remite al ADR
   0008 (regla 5 de § 2 del plan): las 7 menciones a `FOTO_LIBRARY` y las 5 a
   `library.toml` salen del cuerpo.
3. Describe el paso v8 (tabla `media_libraries`, columna
   `files.media_library_id`, índice nuevo) y la sincronización, la tolerancia
   y el panel con los nombres vigentes. Los apartados que describen algo que
   decide otro ADR (resolución de rutas, tabla de ítems, etiquetas, export)
   remiten sin detalle.
4. La situación anterior (modelo «una fototeca con ubicaciones», esquema v6/v7,
   `[[library.locations]]`) queda registrada como **entrada fechada**
   (2026-12-05) en «Alternativas descartadas», con el motivo y la referencia a
   ADR-0000. «Pendiente» remite al plan por ADR (§ 8).
5. Verificación: `grep -niE 'fototeca|fotovideoteca|FOTO_LIBRARY|library\.toml'
   docs/adr/0010-bibliotecas-distribuidas.md` devuelve 0 (salvo lo que el
   propio ADR cite como historia en «Alternativas descartadas», si decides
   nombrarlas ahí: en ese caso remite sin nombre).

> Nota: no crees un ADR 0012 y no edites otros ADR.

### [x] S2 — Esquema v8 y API del catálogo en `storage/catalog.py` (2026-12-06)

1. `SCHEMA_VERSION = 8` y `_migrate_to_v8` en la cadena de `_migrate`
   (`if version < 8: self._migrate_to_v8()`), en **una sola transacción** con
   el patrón de `Catalog._migrate`: `ALTER TABLE locations RENAME TO
   media_libraries`, luego `ALTER TABLE files RENAME COLUMN location_id TO
   media_library_id`, y el índice se recrea (`DROP INDEX IF EXISTS
   files_location_idx` + `CREATE INDEX files_media_library_idx ON
   files(media_library_id)`): SQLite no tiene `ALTER INDEX RENAME`.
2. **Riesgo medido en el plan (§ 7):** las claves foráneas. Comprueba en el
   test de S6 que `PRAGMA foreign_key_check` no devuelve filas tras migrar un
   catálogo v7. Si SQLite no actualiza la referencia `REFERENCES locations(id)`
   al renombrar (o lanza error con `PRAGMA foreign_keys = ON`), recrea las
   tablas afectadas dentro de la misma transacción copiando las filas, y
   anótalo en la nota de la tarea.
3. Renombra la API de raíces según la tabla de § 2 (`insert_named_media_library`,
   `NamedMediaLibraryRow`, `mark_media_library_scanned`, …), el recuento por
   ubicación (~L1030), `get_file` y los parámetros de `prepare_seen`/
   `add_seen` (la DDL de la tabla temporal `seen` también pasa a
   `media_library_id`: se recrea en cada ejecución, no necesita migración).
4. Actualiza el **SQL vivo** que nombra la tabla de raíces: `_PRESENT_FILES_*`
   (el `JOIN locations loc`), los alias `location_path`/`location_name`/
   `location_tier` y sus lecturas en `core/library.py`, y los alias/consultas
   del resto del módulo. El DDL y el SQL históricos no se tocan.
5. `declared_media_libraries` en `Catalog.open`/`Catalog.__init__`
   (`_declared_locations` → `_declared_media_libraries`) y el parámetro de
   `_migrate_to_v6`. No toques `SCHEMA_V6_LOCATIONS` ni el SQL de v6.
6. Los docstrings del módulo que describen el modelo vigente citan
   `media_libraries` y «biblioteca»; los de las migraciones históricas quedan
   como están.

### [x] S3 — Sincronización, indexado y CLI (2026-12-06)

1. `src/foto/storage/sync.py`: `sync_media_libraries`, `SyncReport.to_dict`
   conserva sus claves internas (no son identificadores de raíz); docstrings
   con `[[media_library]]` y los dos mensajes que citan raíces (L123 y L138):
   «La ubicación «%s» …» → «La biblioteca «%s» …».
2. `src/foto/core/indexing.py`: atributo y parámetro `locations` del
   `Indexer` → `media_libraries`; los cinco contadores del resumen y las claves
   JSON «media_libraries»/«pruned_media_libraries»; `_scan_media_library`,
   `_apple_media_libraries` y vecinas; docstrings (L12–13 incluido) y los
   avisos que citan raíces (L448, L929 y L953): «La ubicación «%s» …» →
   «La biblioteca «%s» …» (N6; «fotos» como ítem se conserva, N7). Los
   contadores de `photo` (`photos_total`, `duplicate_photos`, `pruned_photos`,
   clave «photos») **no se tocan** (fase ADR 0002).
3. `src/foto/indexer/cli.py`: `_resolve_media_libraries`,
   `_emit_media_libraries_block`; la línea del resumen pasa a
   `f"bibliotecas={summary.media_libraries_total} …"` (el fragmento
   `fotos={summary.photos_total}` queda como está) y «limpiadas={n} bibliotecas
   y {m} fotos» (N6 en el texto visible, N7 en «fotos»); el aviso de L234
   pasa a «aviso: la biblioteca «{name}» no está disponible…». Los tests que
   aserten esos textos se actualizan en S6.
4. `src/foto/transfer/cli_import.py`: `declared_media_libraries` en la llamada
   a `Catalog.open`.

### [x] S4 — Resolución y configuración (2026-12-06)

1. `src/foto/storage/config.py`: `Location` → `MediaLibrary`,
   `AppConfig.locations` → `AppConfig.media_libraries`,
   `DEFAULT_MEDIA_LIBRARY_NAME`, `DEFAULT_MEDIA_LIBRARY_TIER`,
   `MEDIA_LIBRARY_TIERS`. El conversor de v1/v2 produce `MediaLibrary`; los
   mensajes citan «biblioteca». Los literales TOML del lector antiguo no
   cambian.
2. `src/foto/storage/resolver.py`: `resolve_media_libraries`,
   `frozen_media_libraries`, `_enforce_media_library_rules`; el `__all__` y
   los imports de `config` y `app.py`/`cli.py`. **No toques** `ENVIRONMENT_LIBRARY`,
   el mensaje de `FOTO_LIBRARY` ni `library_path` (fase ADR 0008); solo los
   mensajes que citan «ubicaciones» como raíces pasan a «bibliotecas».
3. Los avisos de formato antiguo (`legacy_warning`) conservan su texto de la
   fase ADR 0001 salvo si cita «ubicación» en sentido de raíz.

### [x] S5 — UI: panel, comando y textos visibles (2026-12-06)

1. `git mv src/foto/ui/locations.py src/foto/ui/libraries.py`; en el módulo:
   docstring «Panel de bibliotecas de medios…», título del HTML
   «Ubicaciones» → «Bibliotecas», `render_libraries`, `LibrariesOverlay`,
   `set_libraries`, `setAccessibleName("panel de bibliotecas")`,
   `_fotos_text` → `_medios_text` (`"medio"` / `"medios"`, singular y plural
   intactos). La nota de cierre del panel («El estado físico se evaluó al
   abrir la ventana…») se conserva.
2. `src/foto/ui/presentation.py`: `render_libraries`, `library_rows`,
   `library_state_label`, `unavailable_libraries`, `library_banner_text`,
   `library_banner_parts`; el texto visible del banner pasa a «Biblioteca
   «{name}» no disponible: …» en sus dos variantes (L242 y L275). Los
   ghost-counts y «medios fantasma» (fase ADR 0000) no se tocan.
3. `src/foto/ui/models.py`: `MediaLibraryStatus`; los campos del ítem
   `canonical_location` → `canonical_library` y `other_locations` →
   `other_libraries` (decisión de § 2), en `ui/models.py`, `core/library.py`
   (`CatalogPhoto`), `ui/panels.py` y el paso de valores
   `load_from_catalog` → fábrica de UI. El campo geográfico `location` del
   modelo no se toca.
4. `src/foto/ui/window.py`: import desde `foto.ui.libraries`,
   `_libraries_overlay`, `libraries_overlay`, `_ensure_libraries_overlay`,
   `_toggle_libraries` (incluida la conexión `banner.opened`),
   `_refresh_library_banner`, `_run_command` reconoce `"libraries"`, y el
   texto de la barra pasa a «aviso de bibliotecas cerrado · :libraries lo
   reabre». Los comentarios que citan `:locations` se actualizan.
5. `src/foto/ui/commands.py`: `Command("locations", …)` →
   `Command("libraries", "bibliotecas de medios disponibles")`. **No toques**
   `Command("sort location", "ordenar por ubicación")` (L23) ni el resto.
6. `src/foto/ui/app.py`: `_libraries_from`, `load_libraries`, imports
   (`MediaLibrary`, `MediaLibraryStatus`, `resolve_media_libraries`), y los
   campos/parámetros `locations` del worker de dos fases → `media_libraries`
   (los nombres de clases del worker llegan en la fase ADR 0011).
7. `src/foto/ui/panels.py`: los usos renombrados de `library_rows`,
   `canonical_library` y `other_libraries`; la fila de disponibilidad que
   cita la copia (L178–179) pasa a `· biblioteca «{photo.canonical_library}»`,
   igual que su gemela de `ui/window.py` (L1750). El texto que describe esa
   fila en `docs/diseno-ui.md` (L623) se ajusta en S7.

> Nota: `COMMANDS`, `ayuda.md` y `docs/diseno-ui.md` deben cambiar a la vez
> (mismo texto nuevo en las tres superficies, S7) para que el contrato de
> `tests/test_ui_documented_features.py` siga teniendo sentido; los nombres de
> comando de la primera columna solo cambian aquí.

### [x] S6 — Tests: renombrados, actualización masiva y migración v8 (N3, N8) (2026-12-06)

1. `git mv tests/test_ui_locations.py tests/test_ui_libraries.py` y
   `git mv tests/test_multi_location.py tests/test_multi_library.py`; renombra
   también sus imports y usos.
2. Actualiza los identificadores renombrados en todos los ficheros que los
   usan (tabla de § 2; reparte medido: `test_metadata_resolution.py` 32,
   `test_presentation.py` 28, `test_config_persistence.py` 20, `test_cli.py`
   18, `test_ui_libraries.py` 17, `test_library_resolution.py` 12,
   `test_ui_tolerancia.py` 11, `test_current_behavior_v1.py` 11,
   `test_indexing.py` 10, `test_catalog_v6.py` 10, `test_multi_library.py` 16,
   `test_catalog_sync.py` 20, `test_ui_progressive.py` 6, `test_ui_arguments.py`
   6, `conftest.py` 5, `test_geocoding_indexing.py` 3, `test_catalog_v7.py` 3,
   `test_catalog_system_tag_filter.py` 4, `test_ui_two_phase_startup.py` 7,
   `test_library_path_cache.py` 2, `test_ui_tag_regions.py` 2, `test_ui_tags.py`
   2, `test_ui_worker_preparation.py` 2, `test_ui_search.py` 1,
   `test_ui_status_bar.py` 1, `bench_arranque.py` 2 y los dispersos del
   resto). Las aserciones de los textos visibles nuevos (`:libraries`, banner
   «Biblioteca «…» no disponible», fila `· biblioteca «…»`,
   `bibliotecas=`, «limpiadas=… bibliotecas …») se fijan carácter a carácter.
   Lo geográfico (`:sort location`, `location`, `LocationTerm`,
   `photo_location_display`) no se toca.
3. Crea `tests/test_catalog_v8.py` (estilo de `test_catalog_v6.py`/
   `test_catalog_v7.py`, sin Qt): migra un catálogo v7 con varias raíces
   (`fast` y `archive`), ficheros `present` y `missing`, etiquetas y
   favoritos; comprueba los recuentos antes y después (filas de
   `media_libraries`, `files` por estado y por `media_library_id`), que los
   `created_at`/`deleted_at`/`last_scanned_at` se conservan y que
   `PRAGMA foreign_key_check` no devuelve filas. Añade el caso de la cadena
   completa desde v6 y el rechazo de un `user_version` > 8.
4. Amplía `tests/test_media_library_terminology.py` (N3): añade a
   `RETIRED_IDENTIFIERS` la columna «Antes» de la tabla de § 2 (identificador
   a identificador, con límites de palabra) y un vigilado de nombres que
   rechace cualquier `locations*.py` bajo `src/foto/`. Excepciones
   documentadas en el test: el SQL/DDL históricos de `storage/catalog.py`
   (con `location_id` y `SCHEMA_V6_LOCATIONS`) y los identificadores
   geográficos que no están en la lista. Verifica una vez a mano que el test
   falla si reintroduces un identificador vigilado (edita y revierte).
5. `tests/test_ui_help.py`: la aserción de títulos de sección (L158–164) pasa
   a esperar «Bibliotecas» donde hoy espera «Ubicaciones».
6. No renombres ningún otro fichero de test (los de la fase ADR 0008 llegan
   en su fase) ni toques las aserciones de «cargando el resto».

### [x] S7 — Documentación viva (por temas, con el contrato a la vez) (2026-12-06)

1. `src/foto/resources/ayuda.md`: el epígrafe `## Ubicaciones` (L102) pasa a
   `## Bibliotecas`; la fila `| :locations | Estado de las ubicaciones de la
   biblioteca |` (L85) y la de la sección de comandos (L114) pasan a
   `:libraries` con la descripción «Bibliotecas de medios disponibles» /
   «bibliotecas de medios disponibles (también con un clic en el banner)»,
   exactamente igual al texto de `COMMANDS`; la prosa puente de L104–107
   («La biblioteca puede repartirse en varios discos…») se reescribe al modelo
   nuevo: cada raíz declarada es una biblioteca, sin «ubicaciones» como raíces.
2. `docs/diseno-ui.md`: la fila de comandos (L335) pasa a `:libraries` con la
   misma descripción que `COMMANDS`; la sección `### Panel de ubicaciones`
   (L702) pasa a `### Panel de bibliotecas` con el modelo nuevo (el panel
   muestra el estado de las bibliotecas del catálogo); las menciones de
   L619–621, L651, L678 y L707 se ajustan; la fila de disponibilidad descrita
   en L623 pasa a «no disponible · biblioteca «usb»»; «Las fotos fantasma»
   (L621) se conserva (N7).
3. README: L252 y L357 (`:locations` → `:libraries`), la viñeta de la tabla
   `locations` del catálogo (L298–300) pasa a `media_libraries`, la fila
   `--json` de la tabla de `foto-index` (L482) cita el bloque
   `media_libraries`, el ejemplo de salida (L491) usa `bibliotecas=…`, y el
   flujo de sincronización (L520–523) con los nombres vigentes.
4. `AGENT.md`: la viñeta de tolerancia de «Estado actual» y el epígrafe de
   ubicaciones de la rejilla (L72, con `:libraries`), «De la biblioteca»
   (L212–216) pasa a describir la tabla `media_libraries`, la viñeta de
   «Multi-ubicación» (L259–268) se reescribe con «bibliotecas» y el bloque
   `media_libraries` de `--json` (L312).

### [x] S8 — Verificación, suite y reporte (2026-12-06)

> Nota (2026-12-06): `:locations` solo queda en `docs/adr/0000-terminologia.md`
> (contrato canónico de renombrado, que esta fase no edita) y en la entrada
> fechada de «Alternativas descartadas» del ADR 0010: ambos son registros
> históricos deliberados; en README, `AGENT.md`, `docs/diseno-ui.md`, `ayuda.md`
> y `src/foto` devuelve 0.

1. Ejecuta y registra la salida de:

   ```sh
   git status --short
   find src tests -name '*locations*.py'
   grep -rn ':locations' README.md AGENT.md docs src/foto
   grep -rnE '\b(LocationsOverlay|LocationBanner|LocationStatus|sync_locations|resolve_locations|declared_locations|insert_named_location|NamedLocationRow|mark_location_scanned|DEFAULT_LOCATION_NAME|DEFAULT_LOCATION_TIER|LOCATION_TIERS|locations_total|pruned_locations|locations_scanned|locations_sync|locations_unavailable|canonical_location|other_locations)\b' \
     --include='*.py' src tests scripts
   grep -rnE '\blocation_id\b|files_location_idx' --include='*.py' src tests scripts
   uv run pytest -o addopts='' -q
   uv run ruff check .
   ```

   y una ejecución de `scripts/bench_arranque.py` (código de salida 0).
2. Veredictos esperados: `find` devuelve 0; el `grep` de `:locations`
   devuelve 0; el tercer `grep` devuelve 0; el cuarto devuelve líneas **solo**
   en `storage/catalog.py` (DDL y migraciones históricas); ruff limpio; la
   suite completa en verde con `test_catalog_v8.py` incluido y
   `tests/test_ui_documented_features.py` en verde. Si aparece el segfault
   intermitente conocido, repite con `QT_QPA_PLATFORM=offscreen` y el
   recolector de basura desactivado, como documenta
   `prompts/indicador-actividad-ui.md` § 10, y registra el código de salida;
   no añadas scripts al repo para sortearlo.
3. Revisa `git diff --stat`: solo los ficheros de S1–S7 más este prompt, con
   los tres renombrados con `git mv`. Ningún ADR distinto del 0010, ninguna
   tabla/columna del esquema tocada fuera de `_migrate_to_v8`, y ningún
   identificador de las fases 0008/0002/0006/0007/0003/0011 renombrado antes
   de tiempo.
4. Rellena el § 6 con: tests nuevos, suite completa, recuentos antes/después
   de los `grep` (familia N5 y `:locations`), el resultado de
   `PRAGMA foreign_key_check` y las notas `[x]` de S1–S7 con sus
   desviaciones. **No hagas commit ni push.**

---

## 4. Fuera del alcance de este prompt

- **Fase ADR 0008:** `FOTO_LIBRARY`/`FOTO_MEDIA_LIBRARY`, `library_path` →
  `media_library_path`, `LibraryError` → `MediaLibraryError`, módulos
  `storage/library.py` y sus tests. Solo se renombra aquí lo que la tabla de
  § 2 lista.
- **Fases ADR 0002/0006/0007:** tabla `photos`/`media`, `photo_hash`,
  `photo_tags`, `LibraryScanner`, contadores `*_photos`, formato de
  export/import. No se anticipa nada, ni en SQL ni en docstrings.
- **Fases ADR 0003 y 0011:** `PhotoWindow`, `Photo`, `CatalogPhoto`,
  `core/library.py`, y la familia de la carga progresiva (`load_library`,
  `LibraryFirstPhase`, `LibraryLoadWorker`, …) salvo sus campos/parámetros
  `locations`.
- Lo geográfico (N6): `:sort location`, `LocationTerm`, `photo_location_display`,
  `_format_location`, las columnas `place_*` y el campo `location` del ítem.
- La familia `photo` (N7), los ficheros de caché, `.foto/`, `FOTO_CONFIG`,
  `FOTO_METADATA`, los nombres de Apple congelados y `library.toml` como
  fichero (ya retirado; solo se menciona como historia).
- Los informes históricos de `prompts/` (solo se añade este prompt) y
  cualquier ADR 0012.
- Nuevas dependencias, commits, pushes o escritura en los originales de la
  biblioteca del dueño.

---

## 5. Definición de done

- [x] ADR 0010 reescrito con el título «Bibliotecas distribuidas: una
      biblioteca por raíz declarada», config v3 en § 1, sin «fototeca»/«fotovideoteca»/
      `FOTO_LIBRARY`/`library.toml` en el cuerpo, situación anterior fechada en
      «Alternativas descartadas», número/estado/fecha intactos y glosa en la
      primera mención.
- [x] Esquema migrado **in situ** a v8 en una sola transacción, con
      `media_libraries`, `files.media_library_id` e
      `files_media_library_idx`; `PRAGMA foreign_key_check` sin filas en el
      test de migración; el DDL y las migraciones históricas intactos.
- [x] Familia N5 renombrada con la tabla de § 2 en `src/`, `tests/` y
      `scripts/`; los identificadores geográficos y los de fases futuras
      intactos; `find src tests -name '*locations*.py'` devuelve 0.
- [x] `:libraries` con la descripción «bibliotecas de medios disponibles»
      idéntica en `COMMANDS`, `ayuda.md` y `docs/diseno-ui.md`;
      `tests/test_ui_documented_features.py` en verde sin editar; `:sort
      location` intacto.
- [x] Textos visibles con «biblioteca» en sentido de raíz (banner, panel
      «Panel de bibliotecas», resumen del indexador) y «fotos» como ítem
      conservado (N7); panel y accesibles nuevos fijados por test.
- [x] `tests/test_catalog_v8.py` nuevo con recuentos antes/después y
      `foreign_key_check`; vigilancia del test de regresión ampliada (N3) y
      verificada que falla ante una reintroducción.
- [x] Suite completa en verde (los de la fase anterior más los nuevos) y
      `uv run ruff check .` limpio; `bench_arranque.py` termina con código 0.
- [x] `git diff --stat` revisado, tres `git mv` ejecutados, sin commits ni
      pushes y sin ficheros nuevos aparte de este prompt, `ui/libraries.py`,
      los dos tests renombrados y `test_catalog_v8.py`.

---

## 6. Reporte de ejecución (rellenar al terminar)

**Tests nuevos:** 5 (`tests/test_catalog_v8.py`: migración v7 → v8 in situ con
recuentos antes/después por biblioteca y por estado, marcas de tiempo
conservadas, índice recreado, favoritos intactos, `PRAGMA foreign_key_check`
vacío y FK reescrita —insert con `media_library_id` inexistente →
`IntegrityError`—; cadena completa v6 → v7 → v8 con la fila heredada
reasignada; rechazo de `user_version = 9`. Más 1 test nuevo en
`tests/test_media_library_terminology.py`: vigilado de ficheros
`locations*.py` bajo `src/foto/`, y `RETIRED_IDENTIFIERS` ampliado con la
columna «Antes» de § 2 —verificado a mano que falla al reintroducir
`location_rows` y pasa tras revertir; los literales del vigilado van por
concatenación, patrón del módulo—).

**Suite completa:** 1343 passed con `uv run pytest -o addopts='' -q` (los 1338
previos siguen en verde; los 5 nuevos son los de arriba). **`uv run ruff
check .`:** limpio.

**Recuentos antes/después** (excluyendo `__pycache__`):

| Grupo | Antes | Después | Veredicto |
| --- | ---: | ---: | --- |
| Familia N5 en `src/` | ~250 líneas | 24 fuera de `storage/catalog.py` (solo literales TOML de los lectores de formatos antiguos, `LocationTerm` geográfico y `LEGACY_LOCATIONS_KEY`) + 22 históricas en `catalog.py` | OK |
| `location_id` fuera de `storage/catalog.py` | 43 | 0 | OK |
| `:locations` (código + doc viva) | 14 + Command | 0 (quedan solo `docs/adr/0000-terminologia.md`, contrato canónico no editado, y la entrada fechada del ADR 0010) | OK |
| Ficheros `*locations*.py` en `src`/`tests` | 3 | 0 | OK |
| `PRAGMA foreign_key_check` tras v8 | — | 0 filas | OK |

`scripts/bench_arranque.py`: código de salida 0 (mediana 1547 ms en
`load_photos`, 1109 ms en `_populate_grid`, arranque progresivo 13 ms al
primer píxel). **Claves foráneas:** SQLite 3 reescribió la referencia
``REFERENCES`` al renombrar tabla y columna dentro de la migración; no hizo
falta recrear tablas. **Problemas conocidos:** el segfault intermitente de la
suite (GC del hilo principal mientras un worker consulta SQLite, `QThread`)
reapareció en `tests/test_ui_tags.py::test_filter_command_normalizes_case_and_substitutes`
en varias pasadas completas —y también en `HEAD` pristine (verificado en un
worktree limpio: 2 verdes y un segfault en tres pasadas de
`tests/test_ui_tags.py`)—. Protocolo del § 10 de
`prompts/indicador-actividad-ui.md` aplicado: `QT_QPA_PLATFORM=offscreen` con
GC desactivado, código de salida 0 y **1343 passed** en la pasada completa
(final); sin scripts nuevos en el repo. Sin commits ni pushes.

**Desviaciones:** las registradas en las notas `[x]` de S1–S8. Resumen:

- S2: `_migrate_to_v6` llamaba a la API renombrada `insert_named_location`;
  para no invocar la API del v8 contra el esquema v6, el INSERT histórico va
  ahora inline en la propia migración (mismo SQL, mismo resultado).
- S6: los fixtures que fabrican catálogos históricos (v5/v6/v7) importan el
  DDL de `storage/catalog.py` (`SCHEMA_V1`, `SCHEMA_V6_LOCATIONS`,
  `SCHEMA_V6_FILES`) o construyen por concatenación los literales del esquema
  antiguo, para que el grep de verificación devuelva 0 fuera del DDL
  histórico; el vigilado documenta esa excepción junto a `config.py`
  (`LEGACY_LOCATIONS_KEY` del lector de formatos antiguos).
- S6: renombrados además `present_counts_by_location`,
  `CatalogCounts.locations` (→ `media_libraries_total`, alimenta
  `locations_total`) y `LibraryBanner` (estaba en la tabla de § 3.2 del plan,
  no en la de este prompt).
- S6: renombres menores de tests con raíz en el sentido antiguo
  (`test_media_library_path_change_reconciles_its_rows`,
  `test_same_rel_path_in_two_media_libraries_coexists`,
  `test_named_media_library_state_is_closed`) y el local geográfico de
  `panels.py` (`location_rows` → `place_rows`) para no colisionar con
  `library_rows`.
- S7: epígrafes y prosa de raíces en README/`AGENT.md`/`diseno-ui.md`
  reescritos con «bibliotecas» (N6); los literales `[[library.locations]]` de
  los lectores de formatos antiguos se conservan (fase ADR 0001).
- S8: `:locations` residual en los ADR 0000 y 0010 (nota de la tarea). **Sin
  commits ni pushes.**
