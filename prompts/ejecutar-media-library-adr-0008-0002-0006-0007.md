# Prompt — Ejecutar fases ADR 0008, 0002, 0006 y 0007: resolución, indexado, etiquetas y exportación

> Prompt autocontenido y ejecutable por un agente. Cubre **solo** las cuatro
> fases **ADR 0008, 0002, 0006 y 0007** del plan por ADR
> [`media-library-terminologia-por-adr.md`](media-library-terminologia-por-adr.md)
> (§§ 0, 2 «Reglas del plan», 3.0, 3.1 y 3.2 en sus filas, «Fase ADR 0008»,
> «Fase ADR 0002», «Fase ADR 0006», «Fase ADR 0007», 4, 5, 6, 7 y 8), en ese
> orden y dentro de este único fichero (decisión del 2026-12-06; el § 8 del
> plan fijaba un prompt por ADR). Parte de que las decisiones **D1–D16** están
> cerradas (§ 6 de [`media-library-terminologia.md`](media-library-terminologia.md))
> y de que **N1–N8** están cerradas (§ 6 del plan por ADR), y de que las fases
> **ADR 0000, ADR 0001 y ADR 0010 ya están aplicadas**:
>
> - ADR 0000 (§ 6 de [`ejecutar-media-library-adr-0000.md`](ejecutar-media-library-adr-0000.md)):
>   término prohibido a 0 fuera de `docs/adr/`, test de regresión
>   terminológico creado con `RETIRED_IDENTIFIERS`/`RETIRED_PATTERNS`.
> - ADR 0001 (§ 6 de [`ejecutar-media-library-adr-0001.md`](ejecutar-media-library-adr-0001.md)):
>   configuración **v3** con `[[media_library]]`, lectura heredada de v1/v2
>   con `legacy_warning` y `AppConfig.library_path` retirado.
> - ADR 0010 (§ 6 de [`ejecutar-media-library-adr-0010.md`](ejecutar-media-library-adr-0010.md)):
>   esquema **v8** (`media_libraries`, `files.media_library_id`,
>   `files_media_library_idx`), `AppConfig.media_libraries` con `MediaLibrary`,
>   `resolve_media_libraries`/`sync_media_libraries`/`_enforce_media_library_rules`,
>   `ui/libraries.py`, `:libraries` en `COMMANDS`, ayuda y `docs/diseno-ui.md`,
>   contadores `media_libraries_total`/`pruned_media_libraries` y
>   `tests/test_catalog_v8.py`. `SCHEMA_VERSION` queda en **8**.
>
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
| S1 | Fase ADR 0008: ADR reescrito + documentación viva de la resolución | Ejecutada (2026-12-06) |
| S2 | Fase ADR 0008: `FOTO_MEDIA_LIBRARY` con lectura heredada en `resolver.py` | Ejecutada (2026-12-06) |
| S3 | Fase ADR 0008: `media_library_path`, `MediaLibraryError`, `storage/media_library.py`, binarios y UI | Ejecutada (2026-12-06) |
| S4 | Fase ADR 0008: tests (inversión del error, N8, nuevos) y vigilancia (N3) | Ejecutada (2026-12-06) |
| S5 | Verificación de la fase ADR 0008 | Ejecutada (2026-12-06) |
| S6 | Fase ADR 0002: ADR reescrito (trampa H7) | Ejecutada (2026-12-06) |
| S7 | Fase ADR 0002: esquema v9 y SQL vivo | Ejecutada (2026-12-06) |
| S8 | Fase ADR 0002: `media_hash` en Python, `MediaLibraryScanner`, contadores del resumen | Ejecutada (2026-12-06) |
| S9 | Fase ADR 0002: tests, `test_catalog_v9.py`, vigilancia y doc viva | Ejecutada (2026-12-06) |
| S10 | Verificación de la fase ADR 0002 | Ejecutada (2026-12-06) |
| S11 | Fase ADR 0006: ADR reescrito | Ejecutada (2026-12-06) |
| S12 | Fase ADR 0006: esquema v10, SQL de asignaciones y `MediaTag` | Ejecutada (2026-12-06) |
| S13 | Fase ADR 0006: tests, `test_catalog_v10.py`, vigilancia y doc viva | Ejecutada (2026-12-06) |
| S14 | Fase ADR 0007: ADR reescrito | Ejecutada (2026-12-06) |
| S15 | Fase ADR 0007: formato v2 con lectura de v1 y `export_media_library` | Ejecutada (2026-12-06) |
| S16 | Verificación global, suite, bench y reporte | Ejecutada (2026-12-06) |

---

## 0. Misión

Estado medido en el árbol `500b936` (2026-12-06, árbol limpio, **antes** de la
fase ADR 0010). Los nombres que la fase ADR 0010 renombra se presentan ya en
su forma post-0010; los contadores son los de `500b936` y se re-verifican en
cada verificación de fase.

| Elemento | Valor medido | Dónde ocurre hoy |
| --- | ---: | --- |
| `SCHEMA_VERSION` | 7 (8 tras ADR 0010) | `src/foto/storage/catalog.py` L43 |
| `FOTO_LIBRARY` | 43 líneas | `resolver.py` 4, docstrings de `--help` en los 4 binarios, 21 en tests |
| Rechazo explícito de `FOTO_LIBRARY` | 1 punto | `storage/resolver.py` L98–105 en `resolve_locations` (→ `resolve_media_libraries` tras 0010) |
| `library_path` | 28 en `src/` + 6 en tests | `ui/app.py` 25 (parámetro y `self.library_path`), `core/library.py` 3 (`list_images`), `test_config_persistence.py` 2, test de regresión 4 |
| `LibraryError` | 22 en `src/` + 21 en tests | `core/errors.py` (def), `resolver.py`, `scanner.py`, `indexer/cli.py`, `ui/app.py`, `transfer/` |
| `photo_hash` | 427 (src 178 / tests 243 / scripts 6) | `catalog.py` 64, `tags.py` 33, `core/indexing.py` 30, `ui/thumbnails.py` 21, `core/library.py` 9, resto; 29 ficheros de tests |
| `LibraryScanner` | 21 | `core/scanner.py` (def L131), `core/indexing.py` (uso en `_make_scanner`), 3 ficheros de tests |
| `photos_total`/`duplicate_photos`/`pruned_photos` | 16 + clave JSON «photos» | `core/indexing.py` L144/146/154 y `to_dict` L172/174/198, `indexer/cli.py` L197/198/207/211, `CatalogCounts.photos` |
| `photo_tags` | 100 | `catalog.py` 28 (DDL), `tags.py` 12, `filter_sql.py` 2, `transfer/` 3, tests 54 |
| `PhotoTag` | 38 | `ui/models.py` 4, `ui/prototype.py` 4, `ui/presentation.py` 2, tests 28 |
| Índices de `photo_tags` | 3 | `photo_tags_assign_unique_idx`, `photo_tags_photo_idx`, `photo_tags_tag_idx` |
| `FORMAT_VERSION` (transfer) | 1 | `transfer/model.py` L26; 6 usos, todos en `model.py` |
| Clave JSON «photo» del formato | 4 | `model.py` L137, L160, L406, L451; `counts.photos` de `places.json` en L157 |
| `export_library` | 5 | `exporter.py` (def), `cli_export.py` 2, tests 2; `import_library` no existe |
| Tests recogidos | 1338 | `uv run pytest -o addopts='' -q --co` |

**Objetivo de este prompt:** ejecutar en orden las cuatro fases, cada una
dejando el árbol coherente y la suite en verde antes de la siguiente:

1. **ADR 0008** — la resolución gana `FOTO_MEDIA_LIBRARY` (declara **una
   biblioteca** que se **añade** a las declaradas en config) y lee
   `FOTO_LIBRARY` como valor heredado **con aviso** (ya no es un error);
   `library_path` → `media_library_path`, `LibraryError` →
   `MediaLibraryError`, módulo `storage/library.py` →
   `storage/media_library.py`.
2. **ADR 0002** — esquema **v9** in situ (`photos` → `media`; columnas
   `photo_hash` → `media_hash` en `files` y en `photo_tags`; índices
   renombrados), `photo_hash` → `media_hash` en Python y SQL (427
   apariciones), `LibraryScanner` → `MediaLibraryScanner`, contadores
   `media_total`/`duplicate_media`/`pruned_media` y clave JSON «media».
3. **ADR 0006** — esquema **v10** (`photo_tags` → `media_tags` con índices
   recreados), SQL de asignaciones y `PhotoTag` → `MediaTag`.
4. **ADR 0007** — formato de export/import **v2** (claves `media` y
   `counts.media`, lectura de v1) y `export_library` →
   `export_media_library`.

Sin cambiar el comportamiento visible más allá de lo sancionado: mismos
filtros, orden, recuentos, teclas, comandos y rutas derivadas.

**Cifras de partida para comparar:** no hay bench de rendimiento por fase;
`scripts/bench_arranque.py` se ejecuta una vez al cerrar (S16, código de
salida 0, sin umbral). Antes de empezar, registra el número real de tests con
`uv run pytest -o addopts='' -q` y compáralo contra el último estado verde
registrado en § 6 de [`ejecutar-media-library-adr-0010.md`](ejecutar-media-library-adr-0010.md),
no contra las cifras citadas aquí (1338 es la foto de `500b936`, previa a la
fase ADR 0010).

> **Dos correcciones al plan, medidas y que este prompt fija:**
>
> 1. **El plan dice que el formato de ADR 0007 lleva los campos `photo` y
>    `photo_hash` del JSON.** Medido: el JSON solo lleva la clave **`photo`**
>    (asignaciones y lugares); `photo_hash` es nombre de columna SQL y de la
>    validadora `validate_photo_hash` (que pertenece al renombrado de ADR
>    0002). Y `counts: {"photos": …}` vive **solo** en `places.json`.
>    El formato v2 renombra por tanto `photo` → `media` y
>    `counts.photos` → `counts.media`; no existe `import_library`.
> 2. **La migración v9 también renombra la columna de `photo_tags`.** Si v9
>    solo tocara `files.photo_hash`, el SQL de `tags.py`, `filter_sql.py` y
>    `transfer/` quedaría roto hasta la fase ADR 0006. `_migrate_to_v9`
>    renombra la columna en **ambas** tablas; el renombrado de la tabla
>    `photo_tags` sigue siendo v10 (ADR 0006), como fija ADR-0000 § 5.

---

## 1. Lectura obligatoria antes de tocar código

1. `AGENT.md` — reglas no negociables: originales intactos, sin Qt en
   `core/`/`storage/`, sin `git commit`/`push` sin permiso, sin dependencias
   nuevas, identificadores en inglés, textos y docstrings en español.
2. `README.md` — alcance y arquitectura; en particular la tabla de resolución
   (L288–293), «Tolerancia: qué se ve cuando el USB no está», la sección
   «Exportar e importar» (L590–646) y la lista de ADR (L225–226).
3. `prompts/media-library-terminologia-por-adr.md` — **el contrato de este
   plan**: §§ 0 (tabla de fases), 2 (reglas 1–5), 3.0 (reglas comunes), 3.1
   (filas de ADR 0008, 0002, 0006 y 0007), 3.2 (N4), «Fase ADR 0008», «Fase
   ADR 0002», «Fase ADR 0006», «Fase ADR 0007», 5 (criterios), 6 (N1, N2, N3,
   N4, N7, N8), 7 (riesgos: claves foráneas, renombrado a medias) y 8. No lo
   edites.
4. `prompts/ejecutar-media-library-adr-0000.md`,
   `ejecutar-media-library-adr-0001.md` y `ejecutar-media-library-adr-0010.md`
   — § 6 de cada uno: el estado que dejan (test de regresión, config v3,
   esquema v8). No los edites.
5. `docs/adr/0000-terminologia.md` — § 4 (tabla de renombrado) y § 5
   (migración por pasos v8/v9/v10). **No se edita** en este prompt.
6. Los cuatro ADR que se reescriben (los encabezados son una foto):
   - `docs/adr/0008-resolucion-de-ubicaciones.md` (234 líneas, 24 «fototeca»):
     título L1 «Resolución de ubicaciones…», `## Contexto` L17, `## Decisión`
     L48, «Cadena 1 — Configuración» L54, «Cadena 2 — Fototeca (sin cambios)»
     L65, «Cadena 3 — Metainformación» L76, `## Reglas de implementación`
     L153, `## Consecuencias` L174, `## Alternativas descartadas` L203,
     `## Pendiente` L213, «Nota de corrección» L225.
   - `docs/adr/0002-indexado.md` (6 «fototeca»): `## Contexto` L12, `##
     Decisión` L56, «### 1. Una foto es su contenido» L58, «### 2. Tabla de
     fotos y tabla de ubicaciones» L79, «### 3. Esquema SQLite» L94, «### 4»
     L176, «### 5» L208, «### 6» L230, «### 7» L246, «### 8» L271, «### 9»
     L291, «### 10» L359, `## Consecuencias` L371, `## Alternativas
     descartadas` L398, `## Decisiones pendientes y riesgos` L415.
   - `docs/adr/0006-etiquetas.md` (0 «fototeca»): § 3 «Esquema `tags` +
     `photo_tags`» L115, § 4 «`fav`» L187, § 9 «Migración v4 idempotente»
     L293, § 13 «Visor: panel de etiquetas» L397, «Consecuencias» L433,
     «Alternativas descartadas» L483, «Decisiones pendientes y riesgos» L499.
   - `docs/adr/0007-exportar-importar-metadatos.md` (2 «fototeca»: L169 y
     L296): § 3 «Formato de los ficheros (v1, congelado)» L75 con los dos
     bloques JSON de ejemplo, § 8 «Enmienda del ADR 0006… migración v5» L241,
     «Consecuencias» L301, «Alternativas descartadas» L341.
7. Código real, localizando por **nombre de función** (las líneas son una
   foto y pueden desplazarse):
   - `src/foto/storage/resolver.py`: `ENVIRONMENT_LIBRARY` (~L37),
     `MediaLibraryResolution` no existe aún, `resolve_media_libraries`
     (~L84, bloque de rechazo ~L98–105), `resolve_metadata_dir` (~L108),
     `_resolve_metadata_origin` (~L136), `_enforce_media_library_rules`
     (~L182).
   - `src/foto/storage/library.py`: `FOTO_DIR_NAME`, `THUMBS_DIR_NAME`,
     `foto_dir`, `thumbs_dir` (29 líneas).
   - `src/foto/ui/app.py`: los 25 usos de `library_path` (~L188–1228,
     incluido `self.library_path` y `_metadata_dir_for(library_path, …)`),
     el docstring de `--help` (~L62) y la emisión de `legacy_warning`
     (~L779–784, `QTimer.singleShot`).
   - `src/foto/core/errors.py`: `LibraryError` (L14, `IndexingError`).
   - `src/foto/indexer/cli.py`: capturas de `LibraryError` (~L313, L323,
     L447), `_check_apple_package` (~L174), docstring de `--help` (~L36).
   - `src/foto/transfer/cli_export.py` y `cli_import.py`: capturas de
     `LibraryError` y docstrings de `--help` (L35/L46); `print(config.legacy_warning, file=sys.stderr)`.
   - `src/foto/core/scanner.py`: `LibraryScanner` (L131), `_initial_pending`
     (~L174), `is_apple_photos_library` (L115, **no se toca**).
   - `src/foto/storage/catalog.py`: `SCHEMA_VERSION` (L43), `_migrate`
     (~L629–670), `_migrate_to_v8` (creada por la fase ADR 0010), el DDL
     vigente de `files` (SCHEMA_V6_FILES, ~L404–424) y de `photo_tags`
     (SCHEMA_V5_PHOTO_TAGS_REBUILD, ~L333–380), `CatalogCounts` (~L475),
     `insert_photo` (~L1088), `prune` (~L1614) y el SQL vivo
     (`_PRESENT_FILES_*` ~L95, `get_file`, recuento por biblioteca).
   - `src/foto/storage/tags.py`: `TagAssignment` (L48), `assignments_by_hash`
     (L177), `connect_read_write` (L235), `assign_tag` (L259),
     `unassign_tag` (L296), `toggle_favorite` (L316), `_assert_not_rejected`
     (L383).
   - `src/foto/storage/filter_sql.py`: `TagTerm` (L116–124) y `TextTerm`
     (L151–159).
   - `src/foto/core/indexing.py`: `IndexingSummary` (L127, campos y
     `to_dict`), `_make_scanner` (L552–567), `_apple_media_libraries`.
   - `src/foto/ui/models.py`: `PhotoTag` (L41–57) y `Photo.tags` (L112).
   - `src/foto/ui/prototype.py` y `ui/presentation.py`: usos de `PhotoTag`.
   - `src/foto/transfer/model.py`: `FORMAT_VERSION` (L26), `TAGS_FORMAT`/
     `PLACES_FORMAT` (L21–22), `validate_photo_hash` (L188),
     `tags_file_to_dict` (L118–148), `places_file_to_dict` (L151–172),
     `_check_file_header` (L300–326).
   - `src/foto/transfer/exporter.py`: `export_library` (L204), `read_tags_file`
     (L71), `read_places_file` (L132), SQL de `tags.json` (L93–101) y de
     `places.json` (L144).
   - `src/foto/transfer/importer.py`: `read_tags_file`/`read_places_file`
     (L116/121), `apply_tags_file` (L148), `apply_places_file` (L261), el
     `INSERT OR IGNORE` (L223–236) y `SELECT 1 FROM photos` (L211).
   - `scripts/bench_arranque.py`: `UPDATE photos SET` (L125 y L536),
     `insert_file(... photo_hash=…)` (~L150–159), `row["photo_hash"]`
     (~L566–567), `from foto.core.library import load_from_catalog` (L529).
8. Tests de referencia: `tests/test_media_library_terminology.py`,
   `tests/test_library_resolution.py`, `tests/test_metadata_resolution.py`,
   `tests/test_library_path_cache.py`, `tests/test_ui_arguments.py`,
   `tests/test_cli.py`, `tests/test_current_behavior_v1.py`,
   `tests/test_tags.py`, `tests/test_catalog.py`,
   `tests/test_catalog_v8.py`, `tests/test_ui_tags.py`,
   `tests/test_ui_tag_regions.py`, `tests/test_transfer_export.py`,
   `tests/test_transfer_import.py`, `tests/test_scanner.py`,
   `tests/test_apple_library.py`, `tests/test_apple_import.py`,
   `tests/test_thumbnails.py`, `tests/test_config_persistence.py`,
   `tests/conftest.py` y `tests/ui_factories.py`.

Antes de modificar nada, comprueba el estado del repositorio y ejecuta la
verificación disponible:

```sh
git status --short
uv run pytest -o addopts='' -q
uv run ruff check .
```

No hagas `git commit`, `git push` ni cambios de configuración de git sin
permiso explícito.

---

## 2. Contrato que debe quedar al terminar

```text
docs/adr/0008…, 0002…, 0006…, 0007…   reescritos por completo (N2), cada uno
                                      con su historia fechada en «Alternativas
                                      descartadas»; número/estado/fecha intactos
src/foto/storage/resolver.py          ENVIRONMENT_MEDIA_LIBRARY = "FOTO_MEDIA_LIBRARY";
                                      LEGACY_ENVIRONMENT_LIBRARY = "FOTO_LIBRARY";
                                      MediaLibraryResolution; lectura heredada con aviso
src/foto/core/errors.py               MediaLibraryError
src/foto/storage/media_library.py     (git mv desde storage/library.py)
src/foto/ui/app.py                    media_library_path (25 líneas), aviso en la barra
src/foto/storage/catalog.py           SCHEMA_VERSION = 10; _migrate_to_v9 (media +
                                      media_hash) y _migrate_to_v10 (media_tags)
src/foto/core/scanner.py              MediaLibraryScanner
src/foto/core/indexing.py             media_total, duplicate_media, pruned_media; «media»
src/foto/storage/tags.py              SQL con media_tags.media_hash
src/foto/ui/models.py                 MediaTag
src/foto/transfer/model.py            FORMAT_VERSION = 2; claves "media"; lectura de v1
src/foto/transfer/exporter.py         export_media_library; escribe v2
tests/test_media_library_resolution.py, test_media_library_path_cache.py  (git mv, N8)
tests/test_catalog_v9.py, tests/test_catalog_v10.py, test de transfer v1→v2  (nuevos)
```

**Renombrados cerrados por fase** (el resto de la tabla de ADR-0000 § 4 queda
para ADR 0003, 0011 y el cierre):

| Antes | Después | Fase |
| --- | --- | --- |
| `FOTO_LIBRARY` (variable de entorno) | `FOTO_MEDIA_LIBRARY`; `FOTO_LIBRARY` se lee con aviso | ADR 0008 |
| `ENVIRONMENT_LIBRARY` | `ENVIRONMENT_MEDIA_LIBRARY` (+ `LEGACY_ENVIRONMENT_LIBRARY`) | ADR 0008 |
| `library_path` | `media_library_path` | ADR 0008 |
| `LibraryError` | `MediaLibraryError` | ADR 0008 |
| módulo `storage/library.py` | `storage/media_library.py` | ADR 0008 |
| Tabla `photos` | Tabla `media` | ADR 0002 |
| Columna `photo_hash` (en `files` **y** en `photo_tags`) | `media_hash` | ADR 0002 |
| `photo_hash` en Python y SQL (incluida `validate_photo_hash`) | `media_hash` / `validate_media_hash` | ADR 0002 |
| `LibraryScanner` | `MediaLibraryScanner` | ADR 0002 |
| `photos_total`, `duplicate_photos`, `pruned_photos` | `media_total`, `duplicate_media`, `pruned_media` | ADR 0002 |
| Clave JSON «photos» del resumen (y «duplicate_photos», «pruned_photos») | «media», «duplicate_media», «pruned_media» | ADR 0002 |
| `files_photo_hash_idx`, `photos_apple_uuid_idx` | `files_media_hash_idx`, `media_apple_uuid_idx` | ADR 0002 |
| Tabla `photo_tags` | Tabla `media_tags` | ADR 0006 |
| `photo_tags_assign_unique_idx`, `photo_tags_photo_idx`, `photo_tags_tag_idx` | `media_tags_assign_unique_idx`, `media_tags_media_hash_idx`, `media_tags_tag_idx` | ADR 0006 |
| `PhotoTag` | `MediaTag` | ADR 0006 |
| `FORMAT_VERSION = 1`, claves «photo» y `counts.photos` | `FORMAT_VERSION = 2`, «media» y `counts.media`, lectura de v1 | ADR 0007 |
| `export_library` | `export_media_library` | ADR 0007 |
| `tests/test_library_resolution.py`, `tests/test_library_path_cache.py` | `tests/test_media_library_resolution.py`, `tests/test_media_library_path_cache.py` | ADR 0008 (N8) |

**Invariantes del contrato:**

- **Historia del esquema intocada (H7):** `SCHEMA_V1`, `SCHEMA_V2_TABLES`,
  `SCHEMA_V4_TAGS`, `SCHEMA_V5_PHOTO_TAGS_REBUILD`, `SCHEMA_V6_LOCATIONS`,
  `SCHEMA_V6_FILES` y los cuerpos de `_migrate_to_v2`…`_migrate_to_v8` (SQL,
  comentarios y nombres temporales `photo_tags_v5_old`) no se tocan. Las
  migraciones nuevas (_v9, _v10) siguen el patrón de `Catalog._migrate`.
- **SQL vivo vs. SQL histórico:** se actualiza solo el SQL que se ejecuta
  contra el esquema vigente; el DDL de las constantes históricas no (las
  cadenas de migración ejecutan esas constantes sobre catálogos nuevos y
  luego renombran, que es el patrón v6/v7/v8).
- **Lectores de formatos antiguos, legítimos y con aviso** (criterio 2 de § 5
  del plan): `FOTO_LIBRARY` en `resolver.py` (constante
  `LEGACY_ENVIRONMENT_LIBRARY` y sus mensajes), el lector de v1 en
  `transfer/model.py` (clave «photo» al leer), los lectores v1/v2 de
  `storage/config.py` y el DDL histórico de `catalog.py`.
- **Lo geográfico y la familia `photo` que no se toca (N7):** `:sort
  location`, `LocationTerm`, `photo_location_display`, `_format_location`,
  `place_*`; `Photo`, `PhotoWindow`, `PhotoGrid`, `PhotoViewer`,
  `PhotoCanvas`, `PHOTO_ROLE`, `PhotoMetadata`, `Photo.tags`,
  `window.photos`, `set_photos`, `_after_set_photos`, `load_photos`,
  `prepare_photos`, `sorted_photos`, `make_photos`, `ui_factories.py`; todo
  el mundo Apple (`ApplePhotosLibrary`, `is_apple_photos_library`,
  `apple_library_factory`, `Photos.sqlite`, `.photoslibrary`,
  `photos.apple_uuid` como columna vigente, `apple_photos_scan_policy`).
  Las etiquetas visibles del CLI con «fotos» (`fotos=…`, «… y {m} fotos») se
  conservan tal como las dejó la fase ADR 0010 (N7).
- **Congelados:** `.foto/`, `foto`, `FOTO_CONFIG`, `FOTO_METADATA`,
  `foto-export`/`foto-import` (entry points de `pyproject.toml`), `fav` y
  `tags_system_singleton_idx`, `tags.json`/`places.json`, los formatos
  «foto/tags» y «foto/places», los nombres de fichero de la caché de
  miniaturas (`core/thumbnails.py` clave por valor del hash, no por nombre de
  columna).
- **Contrato de comandos:** ni `COMMANDS` ni las tablas de `ayuda.md` ni las
  de `docs/diseno-ui.md` cambian en este prompt;
  `tests/test_ui_documented_features.py` debe seguir en verde sin editar.
- **El test de regresión terminológico se amplía (N3), no se reescribe:** cada
  fase añade sus identificadores retirados y sus excepciones documentadas; la
  exclusión `docs/adr` de `EXCLUDED_DIRECTORIES` no se retoca (la retira el
  cierre).
- **Cada fase cierra en verde** (suite completa + ruff) antes de empezar la
  siguiente.

---

## 3. Tareas

### [x] S1 — Fase ADR 0008: ADR reescrito y documentación viva de la resolución (N2, N6) (2026-12-06)

1. Reescribe `docs/adr/0008-resolucion-de-ubicaciones.md` por completo con el
   título «Resolución de rutas: configuración, biblioteca y metainformación»;
   conserva número, estado y fecha. La primera mención de «biblioteca» lleva
   la glosa de ADR-0000. Las 24 líneas con «fototeca» desaparecen.
2. «Cadena 2 — Fototeca (sin cambios)» pasa a «Cadena 2 — Biblioteca» y
   describe el estado **tras la enmienda**: la biblioteca se declara en
   `[[media_library]]` (config v3); `FOTO_MEDIA_LIBRARY` declara **una**
   biblioteca que se **añade** a las declaradas (S2); `FOTO_LIBRARY` se lee
   como valor heredado con aviso; `--library` sigue sin existir. Las 4
   menciones a `resolve_library_path` (L27, L74, L87, L156) pasan a
   `resolve_media_libraries`.
3. La enmienda queda registrada como **entrada fechada (2026-12-06)** en
   «Alternativas descartadas»: «este ADR decidió (y su nota de corrección
   de 2026-11-13 mantuvo) que definir `FOTO_LIBRARY` era un error explícito;
   ADR 0010 retiró la variable y la fase de 2026-12-06 la reintroduce como
   `FOTO_MEDIA_LIBRARY` con lectura heredada de `FOTO_LIBRARY`». «Pendiente»
   remite al plan por ADR (§ 8). La «Nota de corrección» histórica se
   conserva como parte de la historia (sin nombres retirados en el cuerpo).
4. Documentación viva (solo los pasajes del tema): README L263–268, L277–284,
   la tabla de resolución (L288–293) y L521–523, y `AGENT.md` L202–238 (en
   particular la precedencia de L228–231): «`FOTO_MEDIA_LIBRARY` declara una
   biblioteca adicional (se añade a las de config); `FOTO_LIBRARY` se lee
   con aviso; `--library` no existe». Los cuatro docstrings de `--help`
   («No existe --library: si FOTO_LIBRARY está definida, error explícito.»)
   cambian en S3, a la vez que el código.

### [x] S2 — Fase ADR 0008: `FOTO_MEDIA_LIBRARY` con lectura heredada en `resolver.py` (2026-12-06)

1. Constantes: `ENVIRONMENT_MEDIA_LIBRARY = "FOTO_MEDIA_LIBRARY"` y
   `LEGACY_ENVIRONMENT_LIBRARY = "FOTO_LIBRARY"`; retira
   `ENVIRONMENT_LIBRARY` del `__all__` y añade las dos nuevas.
2. **Decisión fijada por este prompt (completa el § 3 «Fase ADR 0008» del
   plan):** `FOTO_MEDIA_LIBRARY` declara **una única biblioteca que se
   añade** a las declaradas en config (no la sustituye). Motivo: el catálogo
   sincroniza la lista declarada; sustituirla por una sola entrada poda
   (`pruned_media_libraries`) las demás y borra su estado. Semántica:
   construye una `MediaLibrary` con el nombre derivado del basename de la
   ruta, `tier` por defecto (`DEFAULT_MEDIA_LIBRARY_TIER`) y la ruta
   expandida y absoluta, con **las mismas validaciones** que una entrada de
   config (nombre único, ruta absoluta); si la ruta coincide con una ya
   declarada, no se añade nada y no hay aviso; si el nombre colisiona,
   `ConfigError` con el mensaje de config.
3. **Lectura heredada:** si solo está `FOTO_LIBRARY`, se lee con la misma
   semántica y un aviso. Si están las dos, manda `FOTO_MEDIA_LIBRARY` y el
   aviso menciona la heredada ignorada. El aviso es una línea única, estilo
   del `legacy_warning` de config.
4. API de resultado: `MediaLibraryResolution`, dataclass congelada con
   `libraries: tuple[MediaLibrary, ...]` y `warning: str | None = None`;
   `resolve_media_libraries(config_path=None, *, environment=None)` devuelve
   `MediaLibraryResolution` (antes una tupla). Actualiza todos los
   consumidores: `indexer/cli.py`, `transfer/cli_export.py`,
   `transfer/cli_import.py`, `ui/app.py` (`load_libraries`) y sus tests.
5. Emisión del aviso, espejo del `legacy_warning`: los tres CLIs lo imprimen
   una vez a stderr sin cambiar el código de salida; la UI lo muestra en la
   barra de estado al arrancar (mismo `QTimer.singleShot` que el de config,
   concatenado si los dos avisos existen).
6. `resolve_metadata_dir` y `_resolve_metadata_origin` no cambian de
   contrato; solo consumen la lista ampliada. `_enforce_media_library_rules`
   aplica sus reglas a la lista resultante.

> Nota: no reintroduzcas una opción `--library` ni un aviso por cada
> llamada: un aviso por proceso, una sola línea.

### [x] S3 — Fase ADR 0008: renombrado de `media_library_path`, `MediaLibraryError` y `storage/media_library.py` (2026-12-06)

1. `library_path` → `media_library_path` (28 líneas en `src/`): los 25 usos
   de `ui/app.py` (parámetros, `self.library_path` de la ventana,
   `_metadata_dir_for`, `MainWindow(library_path, …)` y `load_photos`) y los
   3 de `core/library.py` (`list_images(library_path)` y su `os.walk`).
   Los 2 nombres de test de `test_config_persistence.py`
   (`test_load_v2_rejects_bare_library_path` y
   `test_load_v2_rejects_bare_library_path_even_with_the_list`) pasan a
   `…_rejects_the_bare_path_form` / `…_even_with_the_list` (la clave TOML
   `[library].path` del lector antiguo se conserva).
2. `LibraryError` → `MediaLibraryError` (22 líneas en `src/`, 21 en tests):
   `core/errors.py` (definición), y lanzamiento/captura/import en
   `resolver.py`, `core/scanner.py`, `core/indexing.py` (docstring),
   `indexer/cli.py`, `ui/app.py`, `transfer/cli_export.py` y
   `transfer/cli_import.py`. Sin cambios de mensajes ni de lógica.
3. `git mv src/foto/storage/library.py src/foto/storage/media_library.py`
   (N4): actualiza los imports en `ui/app.py`, `storage/resolver.py`,
   `tests/conftest.py` y `tests/test_metadata_coherence.py`. Los contenidos
   (`FOTO_DIR_NAME`, `THUMBS_DIR_NAME`, `foto_dir`, `thumbs_dir`) no cambian:
   los rutas `.foto/` y `thumbs/` están congeladas.
4. Los cuatro docstrings de `--help` (los CLIs y la UI) pasan a describir el
   estado nuevo: «`FOTO_MEDIA_LIBRARY` declara una biblioteca adicional;
   `FOTO_LIBRARY` se lee con aviso.» Igual que en S1, en README y `AGENT.md`
   el texto ya lo describe.
5. `tests/test_library_path_cache.py` ejercita `core/library.py`
   (`load_from_catalog`), no el resolver: en S4 se renombra el fichero (N8),
   pero el import `from foto.core.library import …` **no cambia** (el módulo
   se renombra en la fase ADR 0003).

### [x] S4 — Fase ADR 0008: tests y vigilancia (N3, N8) (2026-12-06)

1. `git mv tests/test_library_resolution.py
   tests/test_media_library_resolution.py` y `git mv
   tests/test_library_path_cache.py tests/test_media_library_path_cache.py`.
2. **Invierte los tests que hoy esperan el error de `FOTO_LIBRARY`:**
   `test_media_library_resolution.py` (los dos `setenv` de ~L128 y ~L135),
   `test_ui_arguments.py` (~L228), `test_cli.py` (~L258, hoy espera código 2
   y que no se cree `.foto`) y `test_current_behavior_v1.py` (~L72). Pasan a
   esperar: lectura con la biblioteca añadida, aviso en stderr (CLI) o en la
   barra de estado (UI), código de salida 0 y `.foto` creado cuando
   proceda. Los `delenv` de limpieza de `conftest.py`,
   `test_apple_library.py` y `test_current_behavior_v1.py` se actualizan a
   las dos variables.
3. Aserciones de los docstrings de `--help`: `test_ui_arguments.py` (~L183)
   y `test_cli.py` (~L19) pasan de exigir «FOTO_LIBRARY» a exigir
   «FOTO_MEDIA_LIBRARY».
4. Tests nuevos en `test_media_library_resolution.py`: la biblioteca de
   entorno se añade a las de config (dos declaradas → catálogo con dos);
   ruta ya declarada → no se añade; nombre colisionado → `ConfigError`;
   legacy con aviso; las dos variables a la vez → manda la nueva con aviso;
   y el aviso no cambia el código de salida.
5. Amplía `tests/test_media_library_terminology.py` (N3): añade a
   `RETIRED_IDENTIFIERS` los «Antes» de la tabla de § 2 de esta fase
   (`LibraryError`, `ENVIRONMENT_LIBRARY`); añade a
   `RETIRED_PATTERNS` `\blibrary_path\b` y **retira** el patrón
   `(?<!self)\.library_path` (el atributo ya no existe). Excepciones
   documentadas en el test: `LEGACY_ENVIRONMENT_LIBRARY = "FOTO_LIBRARY"` y
   sus mensajes en `resolver.py`, y la mención de `FOTO_LIBRARY` como
   historia en los docstrings de ayuda. Verifica una vez a mano que el test
   falla si reintroduces un identificador vigilado (edita y revierte).

### [x] S5 — Verificación de la fase ADR 0008 (2026-12-06)

> Nota (2026-12-06): el `grep` del grupo `library_path`/`LibraryError`/
> `ENVIRONMENT_LIBRARY` devuelve 10 líneas de `LEGACY_ENVIRONMENT_LIBRARY`
> (resolver.py, test de regresión y los dos tests de la lectura heredada): la
> vigilancia es por identificador completo con `\b`, y `LEGACY_` + `Media_`
> no colisionan. El `grep` de `FOTO_LIBRARY` devuelve, además de resolver.py y
> README/AGENT.md, los docstrings de `--help` de los tres CLIs y los tests que
> ejercitan la lectura heredada (`delenv` de limpieza y aserciones del aviso):
> son las excepciones documentadas en S4.5. El `find` devuelve, además de
> `core/library.py` y los dos tests renombrados, `test_multi_library.py`
> (renombrado en ADR 0010), `test_apple_library.py` (congelado por N8) y
> `test_library_taken_format.py` (fase ADR 0003): el veredicto del enunciado
> no los enumeraba. Segfault intermitente reproducido también en HEAD pristine
> (código 139, `QObjectWrapper` destructor en `tests/test_ui_tags.py`);
> suite en verde con `offscreen` + GC desactivado al tercer intento (1348
> passed). Suite completa: 1348 passed (los 1343 previos + 5 nuevos).

1. Ejecuta y registra:

   ```sh
   git status --short
   grep -rnE '\blibrary_path\b|\bLibraryError\b|ENVIRONMENT_LIBRARY\b' \
     --include='*.py' --include='*.md' src tests scripts
   grep -rn 'FOTO_LIBRARY' --include='*.py' --include='*.md' src tests scripts README.md AGENT.md
   find src tests -name '*library*.py' | grep -vE 'media_library'
   uv run pytest -o addopts='' -q
   uv run ruff check .
   ```

2. Veredictos esperados: el primer `grep` devuelve 0; el segundo devuelve
   solo `resolver.py` (constante legacy, mensajes y docstrings que describen
   la lectura heredada) y las líneas de README/`AGENT.md` que la documentan;
   `find` devuelve solo `core/library.py` (fase ADR 0003) y los dos tests
   renombrados; suite en verde y ruff limpio. Si aparece el segfault
   intermitente conocido, repite con `QT_QPA_PLATFORM=offscreen` y el
   recolector de basura desactivado, como documenta
   `prompts/indicador-actividad-ui.md` § 10; no añadas scripts al repo.

### [x] S6 — Fase ADR 0002: ADR reescrito (N2, H7) (2026-12-06)

1. Reescribe `docs/adr/0002-indexado.md` por completo con el título
   «Indexado de la biblioteca»; conserva número, estado y fecha. Las 6
   líneas con «fototeca» desaparecen y la primera mención de «biblioteca»
   lleva la glosa.
2. § 2 («Tabla de fotos y tabla de ubicaciones») se reescribe con los
   nombres vigentes: la tabla de ítems es `media` (desde v9) y la tabla de
   apariciones es `files`; **indica explícitamente** que la tabla que este
   ADR llamó `locations` es la que desde el esquema v6 se llama `files`
   (H7) — no confundirla con la tabla de raíces, hoy `media_libraries`.
   § 3 describe el esquema con los nombres vigentes y remite a ADR-0000 § 5
   para la cadena de migraciones.
3. La situación anterior (tabla `photos`, columna `photo_hash`, la
   `locations` histórica) queda como **entrada fechada (2026-12-06)** en
   «Alternativas descartadas», con el motivo y la referencia a ADR-0000.
   «Decisiones pendientes y riesgos» remite al plan por ADR.
4. Verificación: `grep -niE 'fototeca|photo_hash' docs/adr/0002-indexado.md`
   devuelve 0 fuera de la entrada fechada de «Alternativas descartadas».

### [x] S7 — Fase ADR 0002: esquema v9 y SQL vivo en `storage/catalog.py` (2026-12-06)

> Nota (2026-12-06): `_migrate_to_v9` renombra la columna en las dos tablas
> (`files` y `photo_tags`) y recrea `files_media_hash_idx` y
> `media_apple_uuid_idx`; `PRAGMA foreign_key_check` no devuelve filas
> (test_catalog_v9.py, verificado también en la cadena completa desde v6).
> Los fixtures históricos de test_catalog_v6/v7/v8/test_geocoding_indexing
> conservan los nombres de la época; las aserciones que consultan el esquema
> final pasan a los nombres v9 (test_catalog_v7: `media_apple_uuid_idx`;
> test_catalog_v8: `SCHEMA_VERSION` y rechazo de `user_version =
> SCHEMA_VERSION + 1`). El fixture v5 de test_catalog_v6 se completa con las
> tablas de etiquetas (un catálogo v5 real las lleva y la migración v9 toca
> `photo_tags`). La aserción byte a byte de los índices de la v5
> (test_catalog.py) aplica el único cambio que SQLite reescribe al renombrar
> la columna (`photo_hash` → `media_hash` en el SQL del índice).

1. `SCHEMA_VERSION = 9` y `_migrate_to_v9` encadenada tras
   `_migrate_to_v8` (`if version < 9: self._migrate_to_v9()`), con el patrón
   de `Catalog._migrate`: `ALTER TABLE photos RENAME TO media`;
   `ALTER TABLE files RENAME COLUMN photo_hash TO media_hash`;
   `ALTER TABLE photo_tags RENAME COLUMN photo_hash TO media_hash`
   (**decisión fijada en § 0, corrección 2**).
2. Índices: SQLite actualiza las definiciones de índices y claves foráneas
   al renombrar tabla/columna, pero no sus nombres. En la misma migración
   recrea `DROP INDEX IF EXISTS files_photo_hash_idx` + `CREATE INDEX
   files_media_hash_idx ON files(media_hash)`, y `DROP INDEX IF EXISTS
   photos_apple_uuid_idx` + `CREATE UNIQUE INDEX media_apple_uuid_idx ON
   media(apple_uuid) WHERE …` (misma cláusula parcial que la v7). Los
   índices de `photo_tags` conservan su nombre hasta v10.
3. **Claves foráneas (riesgo § 7 del plan):** con `PRAGMA foreign_keys = ON`
   (ya en `_configure`), el `RENAME` reescribe las referencias
   `REFERENCES photos(hash)` de `files` y `photo_tags` a `media(hash)`.
   Comprueba en el test de S9 con `PRAGMA foreign_key_check` (primer uso en
   el repo) que no devuelve filas tras migrar un catálogo v8 con hashes,
   ficheros, etiquetas y columnas de Apple. Si SQLite no actualiza las
   referencias (o lanza error), recrea las tablas afectadas copiando las
   filas dentro de la misma migración y anótalo en la nota.
4. SQL vivo del módulo: `INSERT OR IGNORE INTO photos` (~L1088), `UPDATE
   photos` (6 sitios), `FROM photos`/`JOIN photos p` del SQL vivo
   (`_PRESENT_FILES_*`, `get_file`, recuento por biblioteca, `prune`),
   `CatalogCounts` (campos `photos`/`duplicate_photos` → `media`/
   `duplicate_media`) y las asignaciones del resumen. **No toques** el DDL de
   `SCHEMA_V1`, `SCHEMA_V4_TAGS`, `SCHEMA_V5_PHOTO_TAGS_REBUILD`,
   `SCHEMA_V6_FILES` ni los cuerpos de `_migrate_to_v2`…`_migrate_to_v8`.
5. `tests/test_catalog_v8.py` sigue en verde: es un test de la migración v8,
   no del esquema vigente; si consulta el esquema final, actualízalo a los
   nombres v9 sin alterar lo que comprueba.

### [x] S8 — Fase ADR 0002: `media_hash` en Python, `MediaLibraryScanner` y contadores (2026-12-06)

> Nota (2026-12-06): el renombrado de `photo_tags` → `media_tags` no se
> anticipa (es de la fase ADR 0006): los intentos de renombrar el SQL vivo de
> asignaciones se revirtieron; solo la columna pasa a `media_hash`. Los
> contadores y las claves JSON del resumen (`totals.media`,
> `duplicate_media`, `pruned_media`) cambian con los atributos; los textos
> visibles del CLI (`fotos=…`, «… y {m} fotos») se conservan (N7).

1. `photo_hash` → `media_hash` en Python (427 apariciones: `src/` 178,
   `tests/` 243, `scripts/` 6): parámetros, atributos, claves de dict,
   literales SQL de `tags.py` (`pt.media_hash`), `filter_sql.py`
   (`p.hash`/`media_hash`), `core/indexing.py`, `ui/thumbnails.py`,
   `core/thumbnails.py`, `core/library.py`, `ui/window.py`,
   `ui/presentation.py`, `ui/models.py`, `transfer/model.py`
   (`validate_photo_hash` → `validate_media_hash` y sus llamadas),
   `transfer/exporter.py`, `transfer/importer.py` y `scripts/bench_arranque.py`
   (incluidos los `UPDATE photos SET` crudos de L125 y L536 → `UPDATE media`,
   `insert_file(... media_hash=…)` y `row["media_hash"]`).
2. `LibraryScanner` → `MediaLibraryScanner` (21 apariciones): `core/scanner.py`
   (clase y docstring de L44), `core/indexing.py` (`_make_scanner`, firma de
   L265, import), `tests/test_scanner.py`, `tests/test_apple_library.py` y
   `tests/test_apple_import.py`. `is_apple_photos_library` y todo lo Apple no
   se toca.
3. Contadores del resumen: `photos_total`/`duplicate_photos`/`pruned_photos`
   → `media_total`/`duplicate_media`/`pruned_media` en `IndexingSummary`
   (campos, `to_dict` con las claves JSON «media», «duplicate_media»,
   «pruned_media»), en `CatalogCounts`, en `indexer/cli.py` (L197, L198,
   L207, L211: **los textos visibles `fotos=…` y «… y {m} fotos» se
   conservan**, N7; solo cambian los atributos) y en `Catalog.prune`.
4. La caché de miniaturas no cambia de nombres de fichero: su clave es el
   valor del hash (`_cache_key`), no el nombre de la columna. Comprueba con
   `tests/test_thumbnails.py` que no se invalida nada.

### [x] S9 — Fase ADR 0002: tests, migración v9, vigilancia y doc viva (2026-12-06)

> Nota (2026-12-06): `tests/test_catalog_v9.py` nuevo con 4 tests (esquema,
> migración v8→v9 con recuentos/marcas de tiempo/asignaciones/Apple y
> `foreign_key_check` vacío, cadena desde v6 y rechazo de versión futura).
> La vigilancia (N3) se amplía con `LibraryScanner`, `photos_total`,
> `duplicate_photos`, `pruned_photos`, `validate_photo_hash` y el patrón
> `\bphoto_hash\b`, con los DDL/migraciones históricos como excepción
> documentada; verificado que falla al reintroducir `photos_total` (editar y
> revertir).

1. Actualiza los 29 ficheros de tests con `photo_hash` (243 apariciones) y
   las aserciones de las claves JSON: `test_cli.py` (L53, L117:
   `summary["totals"]["media"]`), `test_apple_library.py` (L241, L243),
   `test_current_behavior_v1.py` (L294), `test_multi_location.py`,
   `test_indexing.py` (11), `test_catalog_v6.py` (L251). Las aserciones de
   textos visibles del CLI (`fotos=`, «limpiadas=… fotos») no cambian.
2. Crea `tests/test_catalog_v9.py` (estilo de `test_catalog_v8.py`, sin Qt):
   migra un catálogo v8 con hashes, ficheros `present`/`missing`, la columna
   `apple_uuid`, etiquetas y regiones; comprueba recuentos antes y después
   (filas de `media`, `files` por estado y por `media_library_id`,
   asignaciones intactas), que `created_at`/`updated_at` se conservan, que
   `PRAGMA foreign_key_check` no devuelve filas, la cadena completa desde v6
   y el rechazo de un `user_version` > 9.
3. Amplía `tests/test_media_library_terminology.py` (N3): añade a
   `RETIRED_IDENTIFIERS` `LibraryScanner`, `photos_total`,
   `duplicate_photos`, `pruned_photos` y `validate_photo_hash`; añade a
   `RETIRED_PATTERNS` `\bphoto_hash\b`. Excepciones documentadas: el DDL y
   las migraciones históricas de `storage/catalog.py` (incluidos
   `photos_apple_uuid_idx` en la v7 y `files_photo_hash_idx` en la v6) y la
   aserción histórica de índices de `tests/test_catalog.py`
   (`photo_tags_%_idx` de la v5). Verifica el fallo manual (edita y revierte).
4. Documentación viva: `AGENT.md` «Indexador y catálogo» (Estado actual e
   Identidad): el esquema pasa a citar **v9** y la tabla de ítems **`media`**
   (la mención a `photo_tags` de esa viñeta se ajusta en S13). README no
   nombra claves del resumen JSON ni la tabla de ítems: no cambia en esta
   fase.

### [x] S10 — Verificación de la fase ADR 0002 (2026-12-06)

> Nota (2026-12-06): el primer `grep` devuelve 60 líneas, todas en las
> excepciones documentadas (DDL/migraciones históricas y SQL de la migración
> v9 de `storage/catalog.py`, fixtures históricos de catálogos v1–v8 en
> test_catalog_v6/v7/v8/v9/test_geocoding_indexing, la aserción histórica de
> índices v5 de test_catalog.py y el propio test de regresión). El `grep` de
> `\bphotos\b` fuera de Apple devuelve solo la familia N7 (locales y
> atributos de la UI, `load_photos`/`set_photos`/…). Suite: 1352 passed con
> `offscreen` + GC desactivado (segfault intermitente reproducido en
> `test_ui_tags.py`, preexistente en pristine; protocolo aplicado). Ruff
> limpio.

1. Ejecuta y registra:

   ```sh
   git status --short
   grep -rnE '\bphoto_hash\b|\bLibraryScanner\b|photos_total|duplicate_photos|pruned_photos' \
     --include='*.py' --include='*.md' src tests scripts README.md AGENT.md
   grep -rnE '\bphotos\b' --include='*.py' src scripts | grep -vE 'apple|Apple|Photos'
   uv run pytest -o addopts='' -q
   uv run ruff check .
   ```

2. Veredictos esperados: el primer `grep` devuelve líneas **solo** en el DDL
   y las migraciones históricas de `storage/catalog.py`, la aserción
   histórica de `tests/test_catalog.py` y las excepciones documentadas del
   test de regresión; el segundo devuelve solo la familia Apple y los usos
   de N7 (`window.photos`, `set_photos`, `load_photos`, `prepare_photos`,
   `sorted_photos`, `make_photos`, la variable local de `ui/prototype.py`);
   suite en verde (con `test_catalog_v9.py`) y ruff limpio; `PRAGMA
   foreign_key_check` sin filas registrado en el reporte.

### [x] S11 — Fase ADR 0006: ADR reescrito (N2) (2026-12-06)

1. Reescribe `docs/adr/0006-etiquetas.md` por completo; conserva número,
   estado y fecha (y las fechas de revisión como historia). No lleva
   «fototeca» (0 líneas): el cambio es del modelo.
2. § 3 pasa a describir `tags` y `media_tags` (desde v10), con la columna
   `media_hash` y la referencia a `media(hash)`. § 13 («Visor: panel de
   etiquetas») cita `MediaTag`. Los apartados que describen la migración v4
   y la reconstrucción v5 quedan como **entrada fechada (2026-12-06)** en
   «Alternativas descartadas», con sus nombres de la época (`photo_tags`,
   `photo_tags_v5_old`, `photo_tags_assign_unique_idx`) y la referencia a
   ADR-0000 § 5.
3. Lo que describe otro ADR (la tabla de ítems, el formato de export) se
   menciona sin detalle y remite. «Decisiones pendientes y riesgos» remite
   al plan por ADR.
4. Verificación: `grep -niE 'photo_tags|PhotoTag' docs/adr/0006-etiquetas.md`
   devuelve 0 fuera de la entrada fechada de «Alternativas descartadas».

### [x] S12 — Fase ADR 0006: esquema v10, SQL de asignaciones y `MediaTag` (2026-12-06)

> Nota (2026-12-06): `_migrate_to_v10` renombra `photo_tags` → `media_tags` y
> recrea los tres índices con la misma forma textual que los del esquema v5
> salvo los nombres (precedente de la reconstrucción v5). El fixture
> histórico de test_catalog_v8 y el v5 de test_catalog_v6 se completan con
> las columnas de región (un catálogo real v5+ las lleva y el índice único
> de v10 las usa); la aserción byte a byte de test_catalog.py aplica los dos
> cambios que SQLite reescribe (columna en v9, tabla/índices en v10). Los
> docstrings del módulo `catalog.py` citan v10 y `media_tags`; los de las
> migraciones históricas quedan como están.

1. `SCHEMA_VERSION = 10` y `_migrate_to_v10` encadenada tras `_migrate_to_v9`:
   `ALTER TABLE photo_tags RENAME TO media_tags`, y en la misma migración
   recrea los tres índices con nombre nuevo (SQLite no tiene `ALTER INDEX
   RENAME`): `DROP INDEX IF EXISTS photo_tags_assign_unique_idx` +
   `CREATE UNIQUE INDEX media_tags_assign_unique_idx ON media_tags
   (media_hash, tag_id, COALESCE(region_x, -1.0), COALESCE(region_y, -1.0),
   COALESCE(region_w, -1.0), COALESCE(region_h, -1.0))`;
   `media_tags_media_hash_idx ON media_tags(media_hash)`; y
   `media_tags_tag_idx ON media_tags(tag_id)`. Una sola migración, patrón de
   `Catalog._migrate`, sin reconstruir filas (el `RENAME` conserva los
   datos; `foreign_key_check` en el test de S13).
2. SQL vivo de asignaciones: `storage/tags.py` (12 apariciones:
   `assignments_by_hash`, `assign_tag`, `unassign_tag`, `toggle_favorite`,
   `_assert_not_rejected`, `connect_read_write` docstring), `storage/filter_sql.py`
   (`TagTerm` y el bloque de etiquetas de `TextTerm`), `transfer/exporter.py`
   (el `SELECT … FROM photo_tags pt` de tags.json), `transfer/importer.py`
   (el `INSERT OR IGNORE INTO photo_tags`) y `storage/apple_photos.py` (la
   mención al `CHECK` en el docstring de `ApplePerson`). La taxonomía `tags`
   no cambia de nombre; `tags_system_singleton_idx` tampoco (congelado).
3. `PhotoTag` → `MediaTag` (38 apariciones): `ui/models.py` (clase, docstring
   y el campo `Photo.tags: tuple[MediaTag, …]` — **el campo `tags` se
   conserva**, N7), `ui/prototype.py`, `ui/presentation.py` y sus tests.
   Los docstrings de `tags.py` que dicen «foto» como ítem concreto se
   conservan (N7).
4. Los docstrings del módulo `catalog.py` que describen el esquema vigente
   citan v10 y `media_tags`; los de las migraciones históricas quedan como
   están.

### [x] S13 — Fase ADR 0006: tests, migración v10, vigilancia y doc viva (2026-12-06)

> Nota (2026-12-06): la vigilancia (N3) se amplía con `photo_tags`,
> `PhotoTag` y los tres índices retirados, con el DDL y las migraciones
> históricas de `storage/catalog.py` y la aserción de índices de la v5 de
> `tests/test_catalog.py` como excepciones documentadas; verificado que
> falla al reintroducir `PhotoTag` (editar y revertir). AGENT.md cita el
> esquema v10 con `tags`/`media_tags` y `media_tags.source`; README describe
> el ADR 0006 con el esquema vigente. Suite: 1352 passed. Los fixtures
> históricos de test_catalog_v10.py (v9 y v6) quedan exentos del vigilado de
> los identificadores de la época, igual que los de v6–v9.

1. Actualiza los tests con `photo_tags`/`PhotoTag` (54 + 28 apariciones):
   `test_tags.py` (18; ojo a la aserción `{"tags", "photo_tags"} <= tables`
   y a `test_prune_cascades_photo_tags_and_keeps_orphan_tags`), `test_catalog.py`
   (10; las aserciones históricas de la v5 — `photo_tags_%_idx` — se
   conservan tal cual, son del esquema v5), `test_ui_tags.py`,
   `test_ui_tag_regions.py`, `test_apple_import.py`,
   `test_catalog_system_tag_filter.py`, `test_transfer_import.py`,
   `test_transfer_export.py`, `test_catalog_v7.py` (su fixture
   `SCHEMA_V6_MINIMAL` construye un catálogo v6 **histórico** con
   `photo_tags`: se conserva; solo lo que consulta el esquema vigente se
   actualiza), `test_ui_progressive.py`, `test_presentation.py` y
   `test_ui_two_phase_startup.py`.
2. Crea `tests/test_catalog_v10.py` (sin Qt): migra un catálogo v9 que
   conserva todas las asignaciones, incluidas las `rejected` y las con
   región; comprueba recuentos antes/después, los tres índices nuevos, que
   `created_at`/`updated_at` y los `region_*` se conservan, que
   `PRAGMA foreign_key_check` no devuelve filas, la cadena completa desde v6
   y el rechazo de un `user_version` > 10.
3. Amplía `tests/test_media_library_terminology.py` (N3): añade a
   `RETIRED_IDENTIFIERS` `photo_tags`, `PhotoTag` y los tres índices
   (`photo_tags_assign_unique_idx`, `photo_tags_photo_idx`,
   `photo_tags_tag_idx`). Excepciones documentadas: el DDL y las migraciones
   históricas de `storage/catalog.py` (con `photo_tags_v5_old`) y la
   aserción histórica de `tests/test_catalog.py`. Verifica el fallo manual.
4. Documentación viva: `AGENT.md` L30–33 (la viñeta del catálogo pasa a
   «esquema v10, con las tablas `tags` y `media_tags`» y la referencia
   `photo_tags.source` → `media_tags.source`); README L225–226 (la
   descripción del ADR 0006 en la lista de ADR: «esquema
   `tags`/`media_tags`»).

### [x] S14 — Fase ADR 0007: ADR reescrito (N2) (2026-12-06)

1. Reescribe `docs/adr/0007-exportar-importar-metadatos.md` por completo;
   conserva número, estado y fecha. Las 2 líneas con «fototeca» (L169, L296)
   pasan a `<biblioteca>/.foto/exports/`, y la primera mención de
   «biblioteca» lleva la glosa.
2. § 3 pasa a «Formato de los ficheros (v2)» y declara la lectura de v1: los
   dos bloques JSON de ejemplo usan `"media"` en las entradas y
   `"counts": {"media": …}` en `places.json`; los identificadores de formato
   «foto/tags» y «foto/places» y los nombres `tags.json`/`places.json` se
   conservan. La frase de L160–162 («la versión del formato es 1 y queda
   congelada…») se reescribe: la versión vigente es 2 y el lector acepta la
   1 con aviso (mismo criterio de versionado que el catálogo).
3. § 8 (la enmienda del ADR 0006 con la migración a esquema v5) queda como
   **entrada fechada (2026-12-06)** en «Alternativas descartadas», con sus
   nombres históricos (`photo_tags`, `user_version = 5`) y la referencia a
   ADR-0000 § 5; el cuerpo describe el estado vigente (esquema v10,
   `media_tags`). «Decisiones pendientes y riesgos» remite al plan por ADR.
4. Verificación: `grep -niE 'fototeca' docs/adr/0007-exportar-importar-metadatos.md`
   devuelve 0; `grep -n '"photo"' docs/adr/0007-exportar-importar-metadatos.md`
   devuelve 0 fuera de la entrada fechada.

### [x] S15 — Fase ADR 0007: formato v2 con lectura de v1 y `export_media_library` (2026-12-06)

> Nota (2026-12-06): la vía del aviso de formato antiguo (S15.2) es un campo
> `format_version` en los dataclasses `TagsFile`/`PlacesFile`, que el lector
> rellena desde la cabecera; `cli_import.py` lo compara con `FORMAT_VERSION`
> e imprime una línea por fichero a stderr sin cambiar el código de salida
> (espejo del aviso del entorno de S2). El validador
> `test_from_dict_rejects_unknown_format_and_version` pasa a usar v3 como
> caso «más nueva» y hay lectura de v1 a nivel de modelo y de CLI (mismos
> contadores y filas, aviso en stderr). El exportador sigue determinista
> byte a byte y escribe v2.

1. `src/foto/transfer/model.py`: `FORMAT_VERSION = 2`; en la serialización,
   la clave de las entradas pasa de `"photo"` a `"media"` (L137 asignaciones,
   L160 lugares) y `counts` de `places.json` pasa a `{"media": …}` (L157);
   en la lectura (`_required_text(raw, "photo")` L406/L451 y `_check_file_header`
   L300–326) acepta **v1 y v2**: v1 usa `"photo"` y `counts.photos`, v2 usa
   `"media"` y `counts.media`; version > 2 sigue abortando con «más nueva
   que la soportada». Los validadores (`validate_media_hash`,
   `validate_tags_file`, `validate_places_file`, `validate_tags_references`)
   conservan su contrato: solo cambian la clave aceptada y el mensaje que la
   cite. El docstring del módulo describe «los dos formatos, versión 2
   vigente, se lee la 1».
2. Aviso de formato antiguo, espejo de `legacy_warning`: si algún fichero
   importado es v1, `cli_import.py` imprime una línea única a stderr (por
   fichero o agregada, sin cambiar el código de salida) del estilo «El
   fichero X usa el formato v1 ("photo"); se lee igual (vigente: v2,
   "media").». Propón la vía más sencilla consistente con el patrón de S2
   (un campo en el resumen del import o en el resultado de lectura) y
   anótala en la nota.
3. `export_library` → `export_media_library` (5 apariciones): `exporter.py`
   (def y docstring), `cli_export.py` (import y llamada) y los dos usos de
   `test_transfer_export.py`. Los entry points `foto-export`/`foto-import`
   y los nombres de fichero no cambian.
4. Los SQL de `exporter.py`/`importer.py` ya usan `media` y `media_tags`
   desde S7/S12; solo toca aquí el formato JSON. El exportador sigue
   determinista byte a byte: `test_export_is_deterministic_byte_to_byte` se
   actualiza a v2 y sigue pasando.
5. Tests: actualiza las aserciones de claves de `test_transfer_export.py`
   (L131–134, L175–176, L190–202, L233–235, L249–256, L417–420, L452, L536)
   a `"media"`, `version == 2` y `counts == {"media": …}`; y en
   `test_transfer_import.py` ojo al test de cabeceras (L532–544, hoy
   hardcodea «version 2 → más nueva»): pasa a usar **v3** como caso «más
   nueva» y añade el caso v1 aceptado. Tests nuevos: un fichero **v1**
   (`"photo"`, `counts.photos`) se importa con los mismos contadores y filas
   que su equivalente v2, y la exportación escribe v2; el aviso de v1
   aparece en stderr y no cambia el código de salida; un fichero v3 aborta
   sin escrituras.

### [x] S16 — Verificación global, suite, bench y reporte (2026-12-06)

> Nota (2026-12-06): los tres primeros `grep` devuelven líneas solo en las
> excepciones documentadas (el detalle por fichero está en el § 6); el
> cuarto devuelve `FORMAT_VERSION` con valor **2**; `find` de `*photo*`
> devuelve solo `tests/test_ui_load_photos.py` (N7); `find` de `*locations*`
> devuelve 0; `ls docs/adr/` no muestra ningún ADR 0012; suite completa en
> verde con `test_catalog_v9.py`, `test_catalog_v10.py` y los tests de
> transfer nuevos (1358 passed); ruff limpio; bench con código de salida 0.
> `git diff --stat` revisado: 72 ficheros modificados más este prompt y los
> tres `git mv` (dos tests y `storage/media_library.py`) más los dos tests
> de migración nuevos; sin commits ni pushes.

1. Ejecuta y registra la salida de:

   ```sh
   git status --short
   grep -rnE '\blibrary_path\b|\bLibraryError\b|ENVIRONMENT_LIBRARY\b|\blibrary\.toml\b' \
     --include='*.py' --include='*.md' src tests scripts README.md AGENT.md
   grep -rnE '\bphoto_hash\b|\bLibraryScanner\b|photos_total|duplicate_photos|pruned_photos' \
     --include='*.py' --include='*.md' src tests scripts README.md AGENT.md
   grep -rnE '\bphoto_tags\b|\bPhotoTag\b|photo_tags_assign_unique_idx|photo_tags_photo_idx|photo_tags_tag_idx' \
     --include='*.py' --include='*.md' src tests scripts README.md AGENT.md
   grep -rnE '\bexport_library\b|FORMAT_VERSION' --include='*.py' src tests scripts
   find src tests -name '*photo*.py' | grep -vE 'apple|thumbnails'
   find src tests -name '*locations*.py'
   ls docs/adr/
   uv run pytest -o addopts='' -q
   uv run ruff check .
   ```

2. Veredictos esperados: los tres primeros `grep` devuelven líneas solo en
   las excepciones documentadas (DDL/migraciones históricas de
   `storage/catalog.py`, `LEGACY_ENVIRONMENT_LIBRARY` y sus mensajes, el
   lector de v1 de `transfer/model.py`, la aserción histórica de
   `tests/test_catalog.py` y el propio test de regresión); el cuarto
   devuelve `FORMAT_VERSION` con valor 2; `find` de `*photo*` devuelve solo
   `tests/test_ui_load_photos.py` (conservado por N7) y los ficheros Apple;
   `find` de `*locations*`
   devuelve 0; `ls docs/adr/` no muestra ningún ADR 0012; suite completa en
   verde con `test_catalog_v9.py`, `test_catalog_v10.py` y los tests de
   transfer nuevos; ruff limpio. Si aparece el segfault intermitente,
   protocolo de `prompts/indicador-actividad-ui.md` § 10.
3. Ejecuta `scripts/bench_arranque.py` una vez (código de salida 0, sin
   umbral) y `tests/test_ui_documented_features.py` en verde sin editar.
4. Revisa `git diff --stat`: solo los ficheros de S1–S15 más este prompt, con
   los tres `git mv` (dos tests en S4 y `storage/media_library.py` en S3).
   Ningún ADR distinto de 0008/0002/0006/0007, ninguna tabla/columna tocada
   fuera de `_migrate_to_v9`/`_migrate_to_v10`, y ningún identificador de
   ADR 0003/0011 (`PhotoWindow`, `Photo`, `CatalogPhoto`, `core/library.py`,
   `load_library`…) renombrado antes de tiempo.
5. Rellena el § 6 con: tests nuevos por fase, suite completa, recuentos
   antes/después de cada `grep`, el resultado de `PRAGMA foreign_key_check`
   en v9 y v10, el bench y las notas `[x]` de S1–S15 con sus desviaciones.
   **No hagas commit ni push.**

---

## 4. Fuera del alcance de este prompt

- **Fases ADR 0003 y 0011:** `PhotoWindow`, `Photo`, `CatalogPhoto`,
  `PhotoGrid`, `PhotoCanvas`, `PhotoViewer`, `core/library.py` (y su import
  en el bench), la familia de la carga progresiva (`load_library`,
  `LibraryFirstPhase`, `LibraryLoadWorker`…) y las variables del bench de la
  familia `media_library_*`.
- **La familia `photo` fuera de la tabla (N7)** y todo lo geográfico (N6):
  ver invariantes de § 2.
- **El cierre del plan:** retirar la exclusión `docs/adr` del test de
  regresión, actualizar «Pendientes» de ADR-0000 y la verificación final
  (`prompts/ejecutar-media-library-cierre.md`).
- Los ADR 0009, 0004 y 0005 (solo texto, fases siguientes) y cualquier ADR
  0012.
- La prosa histórica de `prompts/` (los informes no se reescriben; solo se
  añade este prompt).
- Cambios de teclas, comandos `:`, textos de encabezados de ayuda
  (`## Globales`, `## Rejilla`, `## Comandos`…), apariencia, dependencias,
  entry points de `pyproject.toml` y `uv.lock`.
- Soporte de vídeo y la Fase 6 del roadmap; las etiquetas visibles del CLI
  con «fotos» (decisión de la fase ADR 0010, N7).
- Nuevas dependencias, commits, pushes o escritura en los originales de la
  biblioteca del dueño.

---

## 5. Definición de done

- [x] ADR 0008 reescrito («Resolución de rutas…»), con la enmienda fechada;
      README y `AGENT.md` describen `FOTO_MEDIA_LIBRARY` (añade una
      biblioteca) y `FOTO_LIBRARY` heredada con aviso; `--library` sigue sin
      existir.
- [x] `FOTO_MEDIA_LIBRARY` y lectura heredada vivas con
      `MediaLibraryResolution`; los tests que hoy esperan el error invertidos
      y los nuevos en verde; aviso por proceso sin cambiar códigos de salida.
- [x] `media_library_path` (incluido `self.library_path`), `MediaLibraryError`
      y `storage/media_library.py` renombrados; los dos tests N8 con `git mv`;
      vigilancia (N3) ampliada y verificada que falla ante una
      reintroducción.
- [x] Esquema migrado **in situ** a v9 y v10 en transacciones del patrón
      `Catalog._migrate`; `PRAGMA foreign_key_check` sin filas en ambas; DDL
      y migraciones históricas intactos; `tests/test_catalog_v8.py` sigue en
      verde.
- [x] `media`/`media_hash`/`MediaLibraryScanner`/contadores y claves JSON
      «media» en verde; `media_tags`/`MediaTag`/índices nuevos; los textos
      visibles con «fotos» conservados (N7).
- [x] Formato de export/import v2 con lectura de v1 y aviso;
      `export_media_library`; exportación determinista byte a byte; el test
      de cabeceras actualizado (v1 aceptada, v3 rechazada).
- [x] Suite completa en verde al cerrar cada fase y `uv run ruff check .`
      limpio; `bench_arranque.py` termina con código 0;
      `tests/test_ui_documented_features.py` en verde sin editar.
- [x] `git diff --stat` revisado, tres `git mv` ejecutados, sin commits ni
      pushes y sin ficheros nuevos aparte de este prompt, los dos tests
      renombrados, `test_catalog_v9.py`, `test_catalog_v10.py` y los tests de
      transfer nuevos.

---

## 6. Reporte de ejecución (2026-12-06)

**Tests nuevos:** 15 (test_catalog_v9.py: 4; test_catalog_v10.py: 4;
test_media_library_resolution.py: 7 nuevos sobre el fichero renombrado —el
resto actualizados—; test_transfer_import.py: 2 — lectura de v1 a nivel de
modelo y CLI con contadores idénticos y aviso—; inversión y actualización de
los tests que esperaban el error de `FOTO_LIBRARY` en
test_media_library_resolution/test_ui_arguments/test_cli/test_current_behavior_v1).

**Suite completa:** 1358 passed con `uv run pytest -o addopts='' -q` (los 1343
previos siguen en verde). **`uv run ruff check .`:** limpio.

**Recuentos antes/después** (medidos con `git grep -cE` sobre HEAD y
`grep -rcE` sobre el árbol; líneas de coincidencia, excluyendo
`__pycache__`; los «después» incluyen solo las excepciones documentadas en
el test de regresión):

| Grupo | Antes | Después | Veredicto |
| --- | ---: | ---: | --- |
| `FOTO_LIBRARY` fuera de las excepciones | 37 | 0 (el resto: `LEGACY_ENVIRONMENT_LIBRARY` y sus mensajes en resolver.py, docstrings de `--help`, README/AGENT.md y los tests de la lectura heredada) | OK |
| `library_path` + `LibraryError` + `ENVIRONMENT_LIBRARY` | 76 | 10 (todas `LEGACY_ENVIRONMENT_LIBRARY` en resolver.py + 1 docstring del test de regresión) | OK |
| `photo_hash` fuera de las excepciones | 405 | 0 (68 en las excepciones: DDL/migraciones históricas y de la v9 de catalog.py, fixtures de catálogos históricos v5–v9 y el test de regresión) | OK |
| `photo_tags` + `PhotoTag` fuera de las excepciones | 133 | 0 (47 en las excepciones: catalog.py histórico y v10, fixtures históricos y el test de regresión) | OK |
| `export_library` / `FORMAT_VERSION` | 5 / 1 (valor 1) | 0 / valor **2** | OK |
| `PRAGMA foreign_key_check` tras v9 y v10 | — | 0 filas (asertado en test_catalog_v9.py y test_catalog_v10.py, con la cadena completa desde v6 en ambos) | OK |

SQLite actualizó las referencias `REFERENCES photos(hash)` → `media(hash)` y
`photo_tags(hash)` al renombrar tabla y columna: el test de cada migración
comprueba `foreign_key_check` vacío y que la violación de clave foránea se
mantiene. Los fixtures históricos que fabrican catálogos v5/v6/v7/v8/v9
necesitaron las columnas de región (un catálogo real v5+ las lleva y el
índice único de v10 las usa) y conservan los nombres de su época; las
aserciones que consultan el esquema final se actualizaron a los nombres
vigentes (v7: `media_apple_uuid_idx`; v8: `SCHEMA_VERSION`; la aserción byte
a byte de los índices de la v5 aplica los dos cambios que SQLite reescribe:
columna en v9 y tabla/índices en v10).

**Bench:** `scripts/bench_arranque.py` ejecutado una vez, código de salida 0
(sin umbral). **`tests/test_ui_documented_features.py`:** 77 passed sin
editar.

**Segfault intermitente:** reproducido en `test_ui_tags.py`/`test_ui_two_phase_startup.py`
(`QObjectWrapper` destructor, PySide6 sobre CPython 3.15) y **reproducido en
HEAD pristine** (código 139) para descartar que fuera de estos cambios;
protocolo de `prompts/indicador-actividad-ui.md` § 10 aplicado
(`QT_QPA_PLATFORM=offscreen` + GC desactivado, reintentos hasta verde).
No se añadió ningún script ni cambio de código para «arreglarlo».

**Desviaciones:** las registradas en las notas `[x]` de S1–S15. Resumen de
las principales: (1) el fixture v5 de `test_catalog_v6.py` se completó con
las tablas de etiquetas y columnas de región — la migración v9 toca
`photo_tags` y un catálogo v5 real las lleva; (2) el `grep` de verificación
de S5 sobre `library_path`/`LibraryError` devuelve las líneas de
`LEGACY_ENVIRONMENT_LIBRARY` (la vigilancia es por identificador completo
con `\b`); (3) el `find` de S5 devuelve, además de lo previsto,
`test_multi_library.py` (N8 de ADR 0010), `test_apple_library.py`
(congelado) y `test_library_taken_format.py` (fase ADR 0003); (4) el
renombre de la columna de identidad se aplicó a las **dos** tablas (`files`
y `photo_tags`) como fija la corrección 2 de § 0, y el SQL vivo de
asignaciones conservó la tabla `photo_tags` hasta la fase ADR 0006; (5) el
aviso del formato v1 de export usa un campo `format_version` en los
dataclasses del lector (nota de S15). **Sin commits ni pushes.**
