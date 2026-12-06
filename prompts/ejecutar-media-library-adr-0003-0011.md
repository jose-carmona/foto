# Prompt — Ejecutar fases ADR 0003 y 0011: el visor consume el índice y su arranque progresivo

> Prompt autocontenido y ejecutable por un agente. Cubre **solo** las dos fases
> **ADR 0003 y ADR 0011** del plan por ADR
> [`media-library-terminologia-por-adr.md`](media-library-terminologia-por-adr.md)
> (§§ 0, 2 «Reglas del plan», 3.0, 3.1 y 3.2 en sus filas, «Fase ADR 0003»,
> «Fase ADR 0011», 4, 5, 6, 7 y 8), en ese orden y dentro de este único fichero
> (misma decisión de agrupación del 2026-12-06 que los prompts de 0008–0007 y
> 0009–0005; el § 8 del plan fijaba un prompt por ADR). Parte de que las
> decisiones **D1–D16** están cerradas (§ 6 de
> [`media-library-terminologia.md`](media-library-terminologia.md)) y de que
> **N1–N8** están cerradas (§ 6 del plan por ADR), y de que **todas las fases
> anteriores ya están aplicadas**:
>
> - ADR 0000 (§ 6 de [`ejecutar-media-library-adr-0000.md`](ejecutar-media-library-adr-0000.md)):
>   término prohibido a 0 fuera de `docs/adr/` y test de regresión terminológico
>   creado (`RETIRED_IDENTIFIERS`/`RETIRED_PATTERNS`).
> - ADR 0001 (§ 6 de [`ejecutar-media-library-adr-0001.md`](ejecutar-media-library-adr-0001.md)):
>   configuración **v3** con `[[media_library]]`, lectura heredada de v1/v2 con
>   `legacy_warning`.
> - ADR 0010 (§ 6 de [`ejecutar-media-library-adr-0010.md`](ejecutar-media-library-adr-0010.md)):
>   esquema **v8**, `AppConfig.media_libraries`, `ui/libraries.py`, `:libraries`,
>   familia N5 con `media_library`/«librar».
> - ADR 0008, 0002, 0006 y 0007 (§ 6 de
>   [`ejecutar-media-library-adr-0008-0002-0006-0007.md`](ejecutar-media-library-adr-0008-0002-0006-0007.md)):
>   `FOTO_MEDIA_LIBRARY` con lectura heredada, `media_library_path`,
>   `MediaLibraryError`, `storage/media_library.py`; esquemas **v9** (`media`,
>   `media_hash`) y **v10** (`media_tags`); `MediaLibraryScanner`; formato de
>   export/import **v2** con `export_media_library`.
> - ADR 0009, 0004 y 0005 (§ 6 de
>   [`ejecutar-media-library-adr-0009-0004-0005.md`](ejecutar-media-library-adr-0009-0004-0005.md)):
>   solo ADRs reescritos y verificaciones de lectura; `SCHEMA_VERSION` queda en
>   **10** y no hay cambios de código de producción.
>
> Tras este prompt solo queda el **Cierre** (§ 8 paso 6 del plan). Si tu árbol
> no cumple lo anterior, para y repórtalo. **No reescribas esos contratos: este
> prompt los consume y los extiende.**
>
> **Seguimiento.** Este fichero es el registro de tareas. Al terminar cada una:
> márcala `[x]` con la fecha y, si hubo desviaciones del enunciado, añade debajo
> una línea `> Nota (fecha): …`. No reordenes ni borres tareas; si aparece una
> pendiente nueva, añádela al final con el mismo formato. Una tarea solo está
> cerrada con sus tests en verde y con `uv run pytest` + `uv run ruff check .`
> completos. **No hagas `git commit` ni `git push`:** los cambios quedan en el
> árbol a la espera de confirmación. El único comando de git permitido es
> `git mv` para los ficheros que cambian de nombre (aquí: `core/library.py` y
> `tests/test_library_taken_format.py`).

## Resumen de estado

| Tarea | Alcance | Estado |
| --- | --- | --- |
| S1 | Fase ADR 0003: ADR reescrito (N2, N6, H7) y documentación viva | Pendiente |
| S2 | Fase ADR 0003: código — `core/media_library.py`, `CatalogMedia`, `MediaItem`, `MediaCanvas`/`MediaViewer`, `MediaGrid`, `MediaWindow`, factorías, bench | Pendiente |
| S3 | Fase ADR 0003: vigilancia (N3) y verificación de la fase | Pendiente |
| S4 | Fase ADR 0011: ADR reescrito y documentación viva | Pendiente |
| S5 | Fase ADR 0011: familia de la carga progresiva y barrido final N4 | Pendiente |
| S6 | Fase ADR 0011: vigilancia (N3) y verificación de la fase | Pendiente |
| S7 | Verificación global, suite, bench y reporte | Pendiente |

---

## 0. Misión

Estado medido en el árbol `4f7d2df` (2026-12-06, árbol limpio, commit que aplica
las fases ADR 0009, 0004 y 0005):

| Elemento | Valor medido | Dónde ocurre hoy |
| --- | ---: | --- |
| `PhotoWindow` | 156 apariciones | `ui/window.py` (def ~L382), `ui/app.py` (`MainWindow(PhotoWindow)` ~L714), `scripts/bench_arranque.py` (~L363–407, L677–682), 21 ficheros de tests (73 líneas en `test_ui_documented_features.py`) |
| `Photo` (modelo de UI) | 110 | `ui/models.py` (def ~L89), `ui/window.py`, `ui/presentation.py`, `ui/app.py` (`load_photos` ~L204, `_photos_from`), `ui/prototype.py`, 2 docstrings de `core/library.py`, tests |
| `PhotoGrid` / `PhotoCanvas` / `PhotoViewer` | 19 / 12 / 6 | `ui/grid.py` (def ~L192), `ui/canvas.py` (defs ~L98 y ~L394), literales de `test_ui_module_graph.py`, tests |
| `CatalogPhoto` | 4 | `core/library.py` (def ~L35, fábrica por defecto de `load_from_catalog` ~L237) |
| `make_photo` / `make_photos` | 70 / 4 | `tests/ui_factories.py` (def ~L8), `ui/prototype.py` (def ~L35) |
| **Total familia renombrable de ADR 0003** | **377** | src 95 (12 ficheros: window, presentation, app, prototype, canvas, grid, models, panels, theme, keybindings, commands, core/library), tests 274, scripts 8 |
| Módulo `core/library.py` | 12 importadores | `ui/app.py` L28, `core/scanner.py` L15, `scripts/bench_arranque.py` L529 y 9 ficheros de tests; exporta `load_from_catalog`, `LibraryLoadCancelled`, `CatalogPhoto`, `IMAGE_EXTENSIONS`, `list_images` |
| Familia de la carga progresiva (N4) | 188 | src 76, tests 112, scripts 0: `ui/app.py` (`load_library` ~L322, `load_library_phases` ~L403, `LibraryLoadWorker`, señales `library_complete` ~L631, `_library_loading`, `_library_snapshot`, `_start_library_load`, `_on_library_*` ~L881), `core/library.py` (`LibraryLoadCancelled` ~L22, `should_continue`), 8 ficheros de tests |
| Auxiliares de tests con `library` (N4, última fila) | 17 + 14 + 4 | `_seeded_library` (`test_transfer_export.py` ~L382), `fake_load_library_phases`, `slow_load_library_phases` |
| Variables locales `library` en `src/` | 75 líneas en 11 ficheros | `ui/presentation.py` 17, `storage/config.py` 16, `storage/resolver.py` 13, `storage/sync.py` 9, `indexer/cli.py` 6, `transfer/cli_*.py` 6, `core/indexing.py` 3, `ui/app.py` 3, `core/scanner.py` 1, `core/filter_query.py` 1 — parte son literales de formatos antiguos (legítimas, ver S5.4) |
| ADR 0003 (161 líneas) | 2 «fototeca» (L12, L29); 13 `\bphotos\b`; 4 `\blocations\b`; `photo_hash` L121; `photo_tags` L136; `library_path` L62; `foto.core.library` L84–85; `Photo`/`PhotoCanvas` L45/L64; «galería» L85 | se reescribe en S1 |
| ADR 0011 (145 líneas) | 0 «fototeca»; `MainWindow` L15/L24; `LibraryLoadWorker` L42; `Photo`/`LocationStatus` L51; `load_library` L69/L124; `LibraryLoadCancelled` L71; `core/library.py` L72/L103 | se reescribe en S4 |
| Test de regresión terminológico | ADR 0003 en `EXCLUDED_FILES` | `tests/test_media_library_terminology.py` ~L36–39 (último ADR con el término pendiente) |
| `SCHEMA_VERSION` | 10 | `storage/catalog.py` — **ninguna migración en este prompt** |
| Tests | 1358 | `uv run pytest -o addopts='' -q --co` |

**Objetivo de este prompt:** ejecutar en orden las dos fases, cada una dejando
el árbol coherente y la suite en verde antes de la siguiente:

1. **ADR 0003** — el visor consume el índice: `core/library.py` pasa a
   `core/media_library.py` y las clases de la UI con `Photo` pasan a sus nombres
   con `Media` (`MediaItem`, `MediaCanvas`, `MediaViewer`, `MediaGrid`,
   `MediaWindow`), más `CatalogMedia` y las factorías. Sin cambio de
   comportamiento: mismos filtros, orden, recuentos, teclas, comandos y rutas
   derivadas.
2. **ADR 0011** — arranque progresivo: la familia de la carga progresiva
   (`load_library_phases`, `LibraryLoadWorker`, `LibraryLoadCancelled`, …) pasa
   a la familia `media_library_*` de § 3.2 (N4), y se cierra el **barrido
   final** de identificadores con `library` que ninguna fase anterior cubrió
   (auxiliares de tests y variables locales en `src/`).

Sin cambiar el comportamiento visible más allá de lo sancionado.

**Cifras de partida para comparar:** no hay bench de rendimiento por fase;
`scripts/bench_arranque.py` se ejecuta una vez al cerrar (S7, código de salida
0, sin umbral). Antes de empezar, registra el número real de tests con
`uv run pytest -o addopts='' -q` y compáralo contra el último estado verde
registrado (§ 6 de
[`ejecutar-media-library-adr-0009-0004-0005.md`](ejecutar-media-library-adr-0009-0004-0005.md),
**1358 passed**), no contra las cifras citadas aquí si tu árbol difiere.

> **Cuatro correcciones al plan, medidas y que este prompt fija:**
>
> 1. **La fila de § 3.1 «Variables de `scripts/bench_arranque.py` → familia
>    `media_library_*` (ADR 0011)» ya está satisfecha.** Medido en `4f7d2df`:
>    el bench usa `MediaLibrary`, `media_library_id`, `media_libraries` y
>    `media_libraries=(…)` (fases ADR 0008 y 0010). Lo único que le queda de
>    estas dos fases es el import de `foto.core.library` (L529) y los usos de
>    `PhotoWindow`/`Photo` de su docstring y de los modos (b)/(f) — se corrigen
>    en S2, no en S5. La fase ADR 0011 solo ejecuta el bench (S7).
> 2. **Las menciones a `locations` del ADR 0003 nombran la tabla de apariciones
>    de los esquemas v1–v5, que desde v6 se llama `files`** (trampa H7). La
>    reescritura usa `files.status = 'present'`, no `media_libraries`.
>    Igual con «ubicación canónica»: el concepto de ADR 0010 es hoy
>    «biblioteca canónica» (`canonical_library`, N6).
> 3. **`make_photos` (`ui/prototype.py` L35, `list[Photo]`) sigue al tipo que
>    devuelve:** pasa a `make_media_items` junto con `make_photo` →
>    `make_media_item` (el plan solo lista `make_photo`; el tipo `Photo`
>    desaparece y el fichero no compilaría).
> 4. **El barrido final de N4 entra en este prompt** (S5.3–S5.4): es la última
>    fase con código del plan y el Cierre es de verificación. Afecta a
>    `_seeded_library`, `fake_load_library_phases`, `slow_load_library_phases`
>    y a las variables locales `library` de `src/`; las excepciones del
>    criterio 2 de § 5 (literales de formatos antiguos, `LEGACY_*`, Apple) se
>    conservan.

---

## 1. Lectura obligatoria antes de tocar código

1. `AGENT.md` — reglas no negociables: originales intactos, sin Qt en
   `core/`/`storage/`, sin `git commit`/`push` sin permiso, sin dependencias
   nuevas, identificadores en inglés, textos y docstrings en español.
2. `README.md` — alcance y arquitectura. No nombra las clases de esta fase ni la
   familia progresiva: **no cambia en este prompt** (verificado con `grep`).
3. `prompts/media-library-terminologia-por-adr.md` — **el contrato de este
   plan**: §§ 0 (tabla de fases), 2 (reglas 1–5), 3.0 (reglas comunes), 3.1
   (filas de ADR 0003 y 0011) y 3.2 (N4: módulo `core/library.py`,
   `CatalogPhoto`, la familia progresiva y la última fila de auxiliares),
   «Fase ADR 0003», «Fase ADR 0011», 5 (criterios), 6 (N2, N3, N4, N6, N7, N8),
   7 (riesgos: renombrado a medias) y 8 (paso 5). No lo edites.
4. `prompts/media-library-terminologia.md` — § 6 (D1–D16). No lo edites.
5. Los cinco prompts anteriores del plan — § 6 de cada uno: el estado que dejan
   (test de regresión, config v3, esquemas v8/v9/v10, formato v2, vigilancia
   N3). No los edites.
6. `docs/adr/0000-terminologia.md` — § 4 (tabla de renombrado: filas de
   `Photo`/`PhotoCanvas`/… y de la familia progresiva) y § 5 (migración por
   pasos; el esquema no cambia aquí). **No se edita** en este prompt.
7. Los dos ADR que se reescriben (los encabezados son una foto):
   - `docs/adr/0003-consumo-del-indice-desde-el-visor.md` (161 líneas,
     2 «fototeca»): `## Contexto` L10, `## Decisión` L23, «### 1» L25,
     «### 2. Fuente de datos» L36 con la tabla Campo UI ↔ origen (L47–62),
     «### 3» L66, «### 4» L75, «### 5. Arquitectura» L81, `## Consecuencias`
     L88, `## Alternativas descartadas` L107, `## Notas de implementación`
     L116, `## Relación con otros ADR` L126 y `## Enmiendas` L131 con las tres
     entradas fechadas (2026-11-10, 2026-11-03 ×2).
   - `docs/adr/0011-arranque-progresivo.md` (145 líneas, 0 «fototeca»):
     «Ámbito» L6, `## Contexto` L12, `## Decisión` L20 con los siete puntos
     (§§ 1–7), `## Consecuencias` L105, `## Alternativas descartadas` L127,
     `## Relación con otros ADR` L137.
8. Código real, localizando por **nombre de función** (las líneas son una foto
   y pueden desplazarse):
   - `src/foto/core/library.py`: `LibraryLoadCancelled` (~L22), `CatalogPhoto`
     (~L35), `list_images` (~L89), `load_from_catalog[T]` (~L235, fábrica
     ~L237), `IMAGE_EXTENSIONS`, `should_continue` (parámetro de
     cancelación, ADR 0011 § 5).
   - `src/foto/ui/models.py`: `Photo` (~L89, dataclass congelada con `tags`,
     `media_hash`, `canonical_library`, `favorite`).
   - `src/foto/ui/window.py`: `PhotoWindow` (~L382; `self.photos`,
     `set_photos`, `PHOTO_ROLE`, `_run_command`).
   - `src/foto/ui/canvas.py`: `PhotoCanvas` (~L98), `PhotoViewer` (~L394);
     `ui/grid.py`: `PhotoGrid` (~L192).
   - `src/foto/ui/app.py`: `MainWindow(PhotoWindow)` (~L714), `load_photos`
     (~L204), `load_library` (~L322), `load_library_phases` (~L403),
     `LibraryLoadWorker` (señales `loaded`/`library_complete`/`failed`
     ~L628–633), `_on_library_loaded` (~L881), `_library_loading`,
     `_library_snapshot`, `_start_library_load`.
   - `src/foto/ui/presentation.py` (20 apariciones de la familia `photo` y 17
     variables locales `library`), `ui/prototype.py` (`make_photos` ~L35),
     `ui/commands.py`, `ui/theme.py`, `ui/keybindings.py`, `ui/panels.py`
     (1–2 menciones cada uno).
   - `src/foto/core/scanner.py` L15 (`from foto.core.library import
     IMAGE_EXTENSIONS`), `storage/sync.py` (~L85–99), `indexer/cli.py`,
     `transfer/cli_export.py`, `transfer/cli_import.py`, `core/indexing.py`,
     `core/filter_query.py` (variables locales `library` del barrido S5.4).
   - `scripts/bench_arranque.py`: docstring L8–9, `PhotoWindow` ~L363–407 y
     ~L677–682, `from foto.core.library import load_from_catalog` L529.
9. Tests de referencia: `tests/test_media_library_terminology.py` (puntos de
   extensión), `tests/test_ui_module_graph.py` (literales «class PhotoGrid»,
   «class PhotoCanvas», «class PhotoViewer», «class PhotoWindow»),
   `tests/test_ui_documented_features.py`, `tests/ui_factories.py`
   (`make_photo`), `tests/test_library_taken_format.py` (importa
   `foto.core.library`), `tests/test_transfer_export.py` (`_seeded_library`),
   `tests/test_ui_progressive.py`, `tests/test_ui_two_phase_startup.py`,
   `tests/test_ui_worker_preparation.py`, `tests/test_ui_load_photos.py`,
   `tests/test_multi_library.py`, `tests/test_ui_libraries.py`,
   `tests/test_ui_tags.py`, `tests/test_catalog_system_tag_filter.py` y
   `tests/test_ui_tolerancia.py`.

Antes de modificar nada, comprueba el estado del repositorio y ejecuta la
verificación disponible:

```sh
git status --short
uv run pytest -q
uv run ruff check .
```

No hagas `git commit`, `git push` ni cambios de configuración de git sin
permiso explícito. Los dos `git mv` permitidos se ejecutan en S2.

---

## 2. Contrato que debe quedar al terminar

```text
docs/adr/0003…, 0011…        reescritos por completo (N2), cada uno con su
                             situación anterior fechada en «Alternativas
                             descartadas»; número/estado/fecha intactos;
                             0 «fototeca» en los dos
src/foto/core/media_library.py   (git mv desde core/library.py); CatalogMedia;
                                 LibraryLoadCancelled → MediaLibraryLoadCancelled
src/foto/ui/models.py        MediaItem (antes Photo)
src/foto/ui/canvas.py        MediaCanvas, MediaViewer
src/foto/ui/grid.py          MediaGrid
src/foto/ui/window.py        MediaWindow
src/foto/ui/app.py           familia media_library_* de la carga progresiva;
                             MainWindow intacta
src/foto/ui/prototype.py     make_media_items
tests/ui_factories.py        make_media_item
tests/test_media_library_taken_format.py   (git mv, N8)
tests/test_media_library_terminology.py    sin ADR 0003 en EXCLUDED_FILES;
                                           familia photo y progresiva retiradas
```

**Renombrados cerrados por fase** (al cerrar S6 la tabla de renombrado de
ADR-0000 § 4 queda agotada; el Cierre la verifica, no la ejecuta):

| Antes | Después | Fase |
| --- | --- | --- |
| Módulo `core/library.py` | `core/media_library.py` | ADR 0003 |
| `CatalogPhoto` | `CatalogMedia` | ADR 0003 |
| `Photo` (modelo de UI) | `MediaItem` | ADR 0003 |
| `PhotoCanvas`, `PhotoViewer` | `MediaCanvas`, `MediaViewer` | ADR 0003 |
| `PhotoGrid` | `MediaGrid` | ADR 0003 |
| `PhotoWindow` | `MediaWindow` | ADR 0003 |
| `make_photo` (`ui_factories.py`), `make_photos` (`prototype.py`) | `make_media_item`, `make_media_items` | ADR 0003 (corrección 3 de § 0) |
| `tests/test_library_taken_format.py` | `tests/test_media_library_taken_format.py` | ADR 0003 (N8) |
| `load_library`, `load_library_phases` | `load_media_library`, `load_media_library_phases` | ADR 0011 |
| `LibraryFirstPhase`, `LibraryLoadPhases`, `LibraryLoadWorker`, `LibraryLoadCancelled` | `MediaLibraryFirstPhase`, `MediaLibraryLoadPhases`, `MediaLibraryLoadWorker`, `MediaLibraryLoadCancelled` | ADR 0011 |
| `set_library`, `set_library_loading`, `library_complete` | `set_media_library`, `set_media_library_loading`, `media_library_complete` | ADR 0011 |
| `_library_loading`, `_library_snapshot`, `_start_library_load`, `_on_library_*` | `_media_library_loading`, `_media_library_snapshot`, `_start_media_library_load`, `_on_media_library_*` | ADR 0011 |
| `fake_load_library_phases`, `slow_load_library_phases` | `fake_load_media_library_phases`, `slow_load_media_library_phases` | ADR 0011 (N4, barrido) |
| `_seeded_library` | `_seeded_media_library` (ejercita `export_media_library`, ADR 0007) | ADR 0011 (N4, barrido) |
| Variables locales `library` de `src/` (11 ficheros, 75 líneas) | `media_library` u otro nombre contextual | ADR 0011 (N4, barrido) |

**Invariantes del contrato:**

- **Sin esquema ni migraciones:** `SCHEMA_VERSION` queda en **10**; el DDL
  histórico y `_migrate_to_v2`…`_migrate_to_v9` de `storage/catalog.py` no se
  tocan; no hay pasos de migración nuevos (ninguna de las dos fases toca el
  esquema, N1).
- **La familia `photo` que se conserva (N7):** `window.photos`/`self.photos`
  (el **atributo** se llama igual; solo cambian sus tipos a `MediaItem`),
  `set_photos`, `_after_set_photos`, `load_photos` (conserva su nombre; su
  anotación pasa a `list[MediaItem]`), `prepare_photos`, `sorted_photos`,
  `_photos_from`, `PhotoMetadata` (`core/metadata.py`), `PHOTO_ROLE`, las
  funciones/patrones `photo_*` de presentación y SQL (`photo_row`,
  `photo_group`, `photo_search_text`, `photo_by_name`, `photo_sort_value`,
  `photo_location_display`…), `tests/test_ui_load_photos.py` (nombre intacto,
  N8) y los textos visibles con «fotos» que dejaron las fases ADR 0000/0010.
- **Lo geográfico (N6):** `:sort location`, `LocationTerm`, `_format_location`,
  las columnas `place_*`. En la prosa de los ADR, «ubicación» solo geográfico;
  la raíz declarada es «biblioteca» y la de duplicados es «biblioteca
  canónica».
- **Apple y congelados:** `ApplePhotosLibrary`, `is_apple_photos_library`,
  `apple_library_factory`, `Photos.sqlite`, `.photoslibrary`, `photos.apple_uuid`
  como columna vigente; `.foto/`, `foto`, `FOTO_CONFIG`, `FOTO_METADATA`,
  `--library` (sigue sin existir) y los literales de formatos antiguos
  (`[library].path`, `[[library.locations]]`, `library.toml`,
  `LEGACY_LIBRARY_SECTION`, `LEGACY_ENVIRONMENT_LIBRARY`).
- **`MainWindow` no se renombra** (app.py ~L714): no lleva `photo` ni
  `library`; solo su base pasa a `MediaWindow`.
- **Sin cambio de comportamiento:** mismas señales (`loaded`,
  `media_library_complete`, `failed`), mismo hilo worker, misma cancelación
  cooperativa (`should_continue`), mismos lotes de 500, mismos filtros, orden,
  recuentos, teclas y rutas de ficheros derivados. `COMMANDS`, `ayuda.md` y
  `docs/diseno-ui.md` no cambian en este prompt:
  `tests/test_ui_documented_features.py` debe seguir en verde (se actualizan
  solo sus literales de clase si los tiene).
- **El test de regresión terminológico se amplía (N3), no se reescribe:** cada
  fase añade sus identificadores retirados **por concatenación** (para que el
  `grep` de verificación devuelva 0 en `tests/`) y retira ADR 0003 de
  `EXCLUDED_FILES` (queda solo ADR-0000); documenta sus excepciones en el
  docstring. No se retira ninguna exclusión anterior.
- **Cada fase cierra en verde** (suite completa + ruff) antes de empezar la
  siguiente: S1–S3 son la fase ADR 0003; S4–S6, la fase ADR 0011.

---

## 3. Tareas

### [x] S1 — Fase ADR 0003: ADR reescrito (N2, N6, H7) y documentación viva (2026-12-06)

1. Reescribe `docs/adr/0003-consumo-del-indice-desde-el-visor.md` por completo
   con el vocabulario y el modelo vigentes; conserva número (0003), estado
   («aceptada»), fecha (2026-10-31), «Decide» y «Ámbito», el título («El visor
   consume el índice, no el sistema de ficheros») y la nota de vocabulario
   (L8). La primera mención de «biblioteca» lleva la glosa de ADR-0000. Las 2
   líneas con el término prohibido desaparecen: `<fototeca>/.foto/…` →
   `<biblioteca>/.foto/…`.
2. Vocabulario del cuerpo: las 13 menciones a `photos` (tabla del catálogo)
   pasan a `media` (esquema v9); las menciones a `locations` nombran la tabla
   de apariciones que desde v6 se llama `files` (H7): `files.status =
   'present'`; `photo_hash` → `media_hash` (L121); `photo_tags` → `media_tags`
   (L136); `library_path` → `media_library_path` (L62); `foto.ui.window.Photo`
   → `foto.ui.window.MediaItem` (L45); `PhotoCanvas` → `MediaCanvas` (L64);
   `foto.core.library.load_from_catalog`/`list_images` →
   `foto.core.media_library.load_from_catalog`/`list_images` (L84–85);
   «mostrar la galería» → «mostrar la biblioteca» (L85); «ubicación canónica»
   → «biblioteca canónica» (N6; las réplicas se muestran junto a la
   canónica). Conserva la estructura de secciones y las tablas.
3. Las tres enmiendas fechadas (2026-11-10, 2026-11-03 ×2) se conservan con su
   fecha y su contenido; los nombres de tablas que citan se ponen al día
   porque describen el catálogo vigente (`media`, `files`, `media_tags`), no
   la situación anterior.
4. La situación anterior queda registrada como **entrada fechada (2026-12-06)**
   en «Alternativas descartadas»: el ADR original se redactó cuando el visor
   podía leer el filesystem (`list_images`) y nombraba `Photo`, la tabla
   `photos` y la de `locations` (hoy `media` y `files`); remite a ADR-0000.
   No crees un ADR 0012.
5. Documentación viva (solo el tema): `AGENT.md` «Estado actual» (~L22, «El
   modelo de UI (`Photo`) vive en `ui/models.py`») → `MediaItem`;
   `docs/diseno-ui.md` ~L234 («Es la misma `PhotoGrid` que la vista
   principal») → `MediaGrid`. README no nombra estas clases: sin cambios.

### [x] S2 — Fase ADR 0003: código — módulo, clases y factorías (2026-12-06)

1. `git mv src/foto/core/library.py src/foto/core/media_library.py`. Actualiza
   los 12 importadores: `ui/app.py` (~L28), `core/scanner.py` (~L15),
   `scripts/bench_arranque.py` (~L529) y los 9 ficheros de tests
   (`foto.core.library` → `foto.core.media_library`; comprueba si alguna usa
   la forma `from foto.core import library`).
2. `CatalogPhoto` → `CatalogMedia` (4 apariciones, todas en el módulo movido:
   def ~L35, fábrica por defecto de `load_from_catalog` ~L237 y dos
   docstrings). La UI sigue inyectando su constructor al llamar:
   `load_from_catalog(catalog, factory=MediaItem.from_catalog, …)` conserva
   el patrón (hoy es `factory=Photo.from_catalog`).
3. `ui/models.py` ~L89: `Photo` → `MediaItem` (110 apariciones en 12 ficheros
   de `src/` y 274 en tests). Renombra la definición, los usos y las
   anotaciones `list[Photo]`/`tuple[Photo, …]`; el atributo `photos` de la
   ventana y el resto de la lista N7 se conservan (ver § 2).
4. `ui/canvas.py`: `PhotoCanvas` → `MediaCanvas` (~L98) y `PhotoViewer` →
   `MediaViewer` (~L394); `ui/grid.py`: `PhotoGrid` → `MediaGrid` (~L192);
   `ui/window.py`: `PhotoWindow` → `MediaWindow` (~L382; 156 apariciones).
   `MainWindow(PhotoWindow)` (~L714 de `ui/app.py`) pasa a
   `MainWindow(MediaWindow)`; **`MainWindow` no cambia**.
5. `tests/ui_factories.py` ~L8: `make_photo` → `make_media_item` (70 usos en
   tests). `ui/prototype.py` ~L35: `make_photos` → `make_media_items`
   (devuelve `list[MediaItem]`). Revisa `theme.py`, `keybindings.py`,
   `commands.py` y `panels.py` (1–2 menciones: docstrings, comentarios o
   type hints).
6. `scripts/bench_arranque.py`: docstring (~L8–9), los usos de `PhotoWindow`
   (~L363–407: parcheo de `_apply_filter`; ~L677–682: ventana vacía) y el
   import de S2.1. Nada más: el bench no usa la familia progresiva (medido).
7. `tests/test_ui_module_graph.py`: los literales de símbolos canónicos
   («class PhotoGrid», «class PhotoCanvas», «class PhotoViewer», «class
   PhotoWindow») pasan a sus `Media*`, incluidas las ausencias simétricas de
   `_NOT_IN_WINDOW`. El grafo de módulos no cambia (el `git mv` es de `core/`,
   fuera del grafo de UI).
8. Actualiza todos los tests que importan o usan las clases renombradas (los
   de § 1.9; 274 apariciones en 21+ ficheros). `git mv
   tests/test_library_taken_format.py tests/test_media_library_taken_format.py`
   (N8) y actualiza su import (`foto.core.media_library`). Nada del
   comportamiento de los tests cambia: solo identificadores y literales.

> Nota: no renombres `self.photos`, `set_photos`, `load_photos`,
> `prepare_photos`, `sorted_photos`, `_photos_from`, `PhotoMetadata`,
> `PHOTO_ROLE` ni ninguna función `photo_*` (N7): la suite debe seguir
> ejercitando los mismos puntos con los mismos nombres. Solo sus tipos pasan a
> `MediaItem`.

### [x] S3 — Fase ADR 0003: vigilancia (N3) y verificación de la fase (2026-12-06)

> Nota (2026-12-06): durante la verificación apareció el segfault intermitente
> conocido; con el protocolo de `prompts/indicador-actividad-ui.md` § 10
> (`QT_QPA_PLATFORM=offscreen` + GC desactivado) la suite completa pasa: 1358
> passed. Comprobación manual del test de regresión: una línea `# Photo` en
> `src/foto/ui/models.py` hace fallar
> `test_retired_identifiers_are_absent_from_source_and_tests`; revertida y en
> verde. El importador 13 del módulo era un comentario docstring de
> `core/filter_query.py` (``core.library``), no un import: actualizado igual.

1. En `tests/test_media_library_terminology.py`:
   - Retira `docs/adr/0003-consumo-del-indice-desde-el-visor.md` de
     `EXCLUDED_FILES` (queda solo `docs/adr/0000-terminologia.md`) y actualiza
     el comentario del módulo (ya no queda ningún ADR pendiente del término).
   - Añade a `RETIRED_IDENTIFIERS`, siguiendo el patrón de concatenación del
     módulo (por ejemplo `"Ph" + "oto"`, para que el `grep` de verificación
     devuelva 0 en `tests/`): `Photo`, `PhotoWindow`, `PhotoCanvas`,
     `PhotoViewer`, `PhotoGrid`, `CatalogPhoto`, `make_photo`. El límite de
     palabra de la regex del test evita falsos positivos con `PhotoMetadata`,
     `Photos Library.photoslibrary` y `photos` (verificado: ninguno matchea
     `\bPhoto\b`).
   - Añade a `RETIRED_PATTERNS`, con la misma concatenación: `foto\.core\.library\b`
     y `foto\.core import library`.
   - Documenta en el docstring la excepción N7 (los `photo_*` y `photos` que
     se conservan no están en la lista).
2. Verificación de la fase ADR 0003:

   ```sh
   git status --short
   grep -rniE 'fototeca|fotovideoteca' docs/adr/0003-consumo-del-indice-desde-el-visor.md   # 0
   grep -rnE 'PhotoWindow|CatalogPhoto|PhotoGrid|PhotoCanvas|PhotoViewer|\bPhoto\b|\bmake_photo\b' \
     src tests scripts --include='*.py' --exclude-dir=__pycache__                            # 0
   grep -rn 'core\.library\|core import library' src tests scripts --include='*.py'          # 0
   uv run pytest -o addopts='' -q
   uv run ruff check .
   ```

3. Revisa `git diff --stat`: solo los ficheros de S1–S2, el test de
   terminología y este prompt. `tests/test_ui_documented_features.py` en verde
   sin editar documentos de comandos. Comprueba una vez a mano que el test de
   regresión falla ante una reaparición (edita y revierte) y anótalo.

### [x] S4 — Fase ADR 0011: ADR reescrito y documentación viva (2026-12-06)

1. Reescribe `docs/adr/0011-arranque-progresivo.md` por completo; conserva
   número (0011), estado («aceptada»), fecha (2026-11-19), «Decide», «Ámbito»,
   el título y la nota de vocabulario (L10). Cero líneas con el término
   prohibido (ya lo está: verificar).
2. Vocabulario del cuerpo: `core/library.py` → `core/media_library.py` (L72,
   L103); `load_library` → `load_media_library` (L69, L124);
   `LibraryLoadCancelled` → `MediaLibraryLoadCancelled` (L71);
   `LibraryLoadWorker` → `MediaLibraryLoadWorker` (L42); `Photo` → `MediaItem`
   y `LocationStatus` → `MediaLibraryStatus` (L51: los dataclasses puros que
   viajan por la señal; `Tag` sin cambio); `MainWindow` se conserva (no lleva
   el término). Las menciones a la tabla de raíces y al banner siguen el
   modelo de ADR 0010 («bibliotecas», «banner de bibliotecas no disponibles»).
3. «Fotos» como conjunto pasa a «medios» según la regla 6 de ADR-0000 (25k+
   medios, «la lista completa de medios», «la señal entrega la lista completa
   de medios»); se conserva «foto» solo como ítem concreto («por foto y entre
   fases» pasa a «por medio…» con el mismo criterio).
4. La historia del diseño (referencia al «paso 3 del prompt», las alternativas
   descartadas y las relaciones con ADR 0003/0004/0006/0010) se conserva con
   el vocabulario al día. No añadas secciones nuevas.
5. Documentación viva: `AGENT.md` «Estado actual», la viñeta del arranque
   progresivo (~L66–73): `LibraryLoadCancelled` → `MediaLibraryLoadCancelled`.
   `docs/diseno-ui.md` (~L669) y README (~L83–85) no nombran identificadores:
   sin cambios.

### [x] S5 — Fase ADR 0011: código — familia de la carga progresiva y barrido final N4 (2026-12-06)

> Nota (2026-12-06): además de los auxiliares listados, el barrido alcanzó los
> nombres de test que llevan el identificador (`test_load_media_library_phases_*`,
> `test_load_media_library_opens_…`, auxiliar local
> `failing_load_media_library_phases`), como fija S5.2. En
> `core/indexing.py` la variable local del lector de Apple pasó a
> `apple_library` (nombre contextual; fábrica `apple_library_factory`).

1. En `ui/app.py` y `core/media_library.py`, la fila de la carga progresiva de
   § 3.2 (N4): `load_library` → `load_media_library`,
   `load_library_phases` → `load_media_library_phases`, `LibraryFirstPhase` →
   `MediaLibraryFirstPhase`, `LibraryLoadPhases` → `MediaLibraryLoadPhases`,
   `LibraryLoadWorker` → `MediaLibraryLoadWorker`, `LibraryLoadCancelled` →
   `MediaLibraryLoadCancelled`, `set_library` → `set_media_library`,
   `set_library_loading` → `set_media_library_loading`, `library_complete` →
   `media_library_complete`, `_library_loading` → `_media_library_loading`,
   `_library_snapshot` → `_media_library_snapshot`, `_start_library_load` →
   `_start_media_library_load`, `_on_library_loaded`/`_on_library_complete`/
   `_on_library_failed` → `_on_media_library_*` (76 apariciones en `src/`).
   Las señales Qt cambian de nombre con la misma semántica (firma y orden de
   argumentos intactos).
2. Tests: los 112 usos en 8 ficheros (`test_ui_progressive.py`,
   `test_ui_two_phase_startup.py`, `test_ui_worker_preparation.py`,
   `test_ui_tags.py`, `test_ui_load_photos.py`, `test_multi_library.py`,
   `test_ui_libraries.py`, `test_catalog_system_tag_filter.py`). Los nombres
   de test que llevan el identificador siguen al identificador
   (`test_load_library_phases_splits_favorites_and_remaining` →
   `test_load_media_library_phases_…`).
3. Auxiliares de tests (N4, última fila): `fake_load_library_phases` →
   `fake_load_media_library_phases` (14), `slow_load_library_phases` →
   `slow_load_media_library_phases` (4), `_seeded_library` →
   `_seeded_media_library` (`tests/test_transfer_export.py` ~L382; ejercita
   `export_media_library`, renombrado en la fase ADR 0007).
4. Barrido final de variables locales `library` en `src/` (regla de familia
   N4): `ui/presentation.py` (17), `storage/sync.py` (9), `indexer/cli.py`
   (6), `transfer/cli_export.py` y `cli_import.py` (3+3),
   `core/indexing.py` (3), `ui/app.py` (3), `core/scanner.py` (1),
   `core/filter_query.py` (1): `for library in …` → `media_library` u otro
   nombre contextual claro (`declared`, `entry`), sin cambiar lógica. En
   `storage/config.py` (16) y `storage/resolver.py` (13) **solo** las
   variables locales: los literales de formatos antiguos (`[library].path`,
   `[[library.locations]]`, `library.toml`) y las constantes
   `LEGACY_LIBRARY_SECTION`/`LEGACY_ENVIRONMENT_LIBRARY` se conservan
   (criterio 2 de § 5 del plan; los docstrings que citan esos literales y
   «No existe `--library`» se conservan tal cual).
5. `scripts/bench_arranque.py`: verificado en S2 que no le queda nada de esta
   familia (medido: 0 apariciones). Nada que hacer aquí; se ejecuta en S7.
6. Sin cambio de comportamiento: mismas señales, mismo hilo, mismos lotes,
   misma cancelación; solo nombres. La suite completa debe quedar en verde
   sin tocar lógica.

> Nota: el límite de palabra de la regex del test evita que los nombres
> nuevos (`load_media_library`, `media_library_complete`,
> `_media_library_loading`) matcheen los identificadores retirados: no hace
> falta ningún lookbehind. Compruébalo con la suite antes de dar S6 por
> cerrada.

### [x] S6 — Fase ADR 0011: vigilancia (N3) y verificación de la fase (2026-12-06)

> Nota (2026-12-06): el primer grep de S6.2 tal como está escrito en el prompt
> (sin límites de palabra) matchea por subcadena los nombres NUEVOS
> (`MediaLibraryLoad*` contiene `LibraryLoad`; `media_library_complete`
> contiene `library_complete`; `_media_library_loading` contiene
> `_library_loading`). Con límites de palabra —el criterio real— devuelve 0.
> La variante anotada en el reporte usa `\b` en cada alternativa. El segundo
> grep (barrido `\blibrary\b`) deja solo las 5 líneas de literales heredados
> `[[library.locations]]` en los mensajes del lector de v2
> (`storage/config.py` ×4, `storage/resolver.py` ×1). Suite: 1358 passed con
> el protocolo offscreen + GC desactivado (un segfault intermitente en un
> reintento); ruff limpio.

1. En `tests/test_media_library_terminology.py`, añade a
   `RETIRED_IDENTIFIERS` con la concatenación del módulo la familia
   progresiva: `load_library`, `load_library_phases`, `LibraryFirstPhase`,
   `LibraryLoadPhases`, `LibraryLoadWorker`, `LibraryLoadCancelled`,
   `set_library`, `set_library_loading`, `library_complete`,
   `_library_loading`, `_library_snapshot`, `_start_library_load`,
   `_on_library_loaded`, `_on_library_complete`, `_on_library_failed`, y los
   auxiliares `fake_load_library_phases`, `slow_load_library_phases` y
   `_seeded_library`. Documenta en el docstring que las variables
   locales y los literales de formatos antiguos son excepciones del grep de
   verificación (la definición operativa completa la fija el Cierre, § 8
   paso 6 del plan).
2. Verificación de la fase ADR 0011:

   ```sh
   git status --short
   grep -rnE 'load_library|LibraryLoad|LibraryFirstPhase|library_complete|_library_loading|_library_snapshot|_start_library_load|_on_library_|_seeded_library|fake_load_library_phases|slow_load_library_phases' \
     src tests scripts --include='*.py' --exclude-dir=__pycache__   # 0
   grep -rnE '\blibrary\b' src/foto --include='*.py' | grep -vE 'media_library|\[library\]|library\.toml|--library|LEGACY_'   # 0
   uv run pytest -o addopts='' -q
   uv run ruff check .
   ```

   El segundo grep es el barrido final: cualquier línea que quede debe ser
   una de las excepciones documentadas; revísala a mano y anótala en el
   reporte.

### [x] S7 — Verificación global, suite, bench y reporte (2026-12-06)

> Nota (2026-12-06): verificación completa registrada en § 6. Bench con código
> de salida 0. Sin commits ni pushes.

1. Ejecuta y registra la salida de:

   ```sh
   git status --short
   grep -rniE 'fototeca|fotovideoteca' --exclude-dir=__pycache__ \
     --exclude-dir=.venv README.md AGENT.md pyproject.toml docs src tests
   grep -rnE 'PhotoWindow|CatalogPhoto|PhotoGrid|PhotoCanvas|PhotoViewer|\bPhoto\b|\bmake_photo\b' \
     src tests scripts --include='*.py' --exclude-dir=__pycache__    # 0
   grep -rnE 'load_library|LibraryLoad|library_complete|_library_loading|_library_snapshot|_start_library_load|_on_library_' \
     src tests scripts --include='*.py' --exclude-dir=__pycache__    # 0
   ls src/foto/core/library.py tests/test_library_taken_format.py    # no existen
   QT_QPA_PLATFORM=offscreen uv run python scripts/bench_arranque.py
   uv run pytest -o addopts='' -q
   uv run ruff check .
   ```

2. Veredictos esperados: el `grep` de «fototeca» devuelve 0 fuera de
   `docs/adr/` y solo deja las 5 líneas legítimas de ADR-0000 (las que citan
   el término prohibido; los ADR 0001–0011 quedan a 0 con este prompt); los
   dos `grep` de identificadores devuelven 0; `ls` falla (ficheros
   renombrados); el bench termina con
   código de salida 0 (sin umbral; cambia solo por el renombrado, no hay
   cifras que comparar); la suite completa en verde con el mismo número de
   tests que al empezar (1358; este prompt no añade tests, solo amplía el de
   terminología); ruff limpio. Si aparece el segfault intermitente conocido,
   repite con `QT_QPA_PLATFORM=offscreen` y el recolector de basura
   desactivado, como documenta `prompts/indicador-actividad-ui.md` § 10, y
   registra el código de salida; no añadas scripts al repo para sortearlo.
3. Revisa `git diff --stat`: solo los ficheros de S1–S6 (más los dos
   renombrados por `git mv`), el test de terminología y este prompt. Ningún
   fichero de `scripts/` aparte del bench, ningún ADR 0000–0010 retocado,
   ningún ADR 0012, ninguna dependencia nueva.
4. Rellena el § 6 con: comprobación manual del test de regresión (editar y
   revertir), suite completa, recuentos antes/después de los greps, las notas
   `[x]` de S1–S6 y sus desviaciones. **No hagas commit ni push.**

---

## 4. Fuera del alcance de este prompt

- **El Cierre** (§ 8 paso 6 del plan, prompt
  `prompts/ejecutar-media-library-cierre.md`): la definición operativa
  completa del test de regresión (criterio 2 de § 5), la lectura completa de
  README, `AGENT.md`, `docs/diseno-ui.md` y `ayuda.md`, la actualización de
  «Pendientes» de ADR-0000 y el recuento final. No lo anticipes aquí.
- Los **ADR 0000–0010 y sus fases ya aplicadas**: no se retoca una línea de
  sus decisiones, sus migraciones ni su vigilancia (las exclusiones del test
  de terminología anteriores se conservan).
- **Esquema y migraciones:** `SCHEMA_VERSION` queda en 10; `_migrate_to_v2`…
  `_migrate_to_v9` y el DDL histórico de `storage/catalog.py` intocados.
- **La familia `photo` que se conserva (N7)** y el soporte de vídeo (Fase 6
  del roadmap): `photos`, `set_photos`, `load_photos`, `prepare_photos`,
  `sorted_photos`, `_photos_from`, `PhotoMetadata`, `PHOTO_ROLE`,
  `photo_*`; toda revisión de esa familia es futura.
- **Congelados:** `.foto/`, `foto`, `FOTO_CONFIG`, `FOTO_METADATA`, los
  nombres de producto de Apple, `:sort location`, `--library` (sigue sin
  existir), los literales de formatos antiguos (`[library].path`,
  `[[library.locations]]`, `library.toml`, `LEGACY_*`), `library.toml` como
  historia, `MainWindow`, `tests/test_apple_library.py` y
  `tests/test_ui_load_photos.py` (N8 los conserva).
- **Contrato de comandos:** `COMMANDS`, las tablas de `ayuda.md` y las de
  `docs/diseno-ui.md` no cambian (ninguna de las dos fases toca comandos ni
  teclas).
- README.md (no nombra nada de esta fase), `uv.lock`, dependencias, los
  informes históricos de `docs/` y `prompts/` (solo se añade este prompt),
  cualquier ADR 0012, benches nuevos y scripts de sorteo del segfault.
- Nuevas dependencias, commits, pushes o escritura en los originales de la
  biblioteca del dueño.

---

## 5. Definición de done

- [x] ADR 0003 y ADR 0011 reescritos por completo (N2), con su situación
      anterior fechada en «Alternativas descartadas», número/estado/fecha
      intactos y **0** líneas con el término prohibido en los dos; en
      `docs/adr/` solo quedan las 5 líneas legítimas de ADR-0000.
- [x] `core/media_library.py` (git mv), `CatalogMedia`, `MediaItem`,
      `MediaCanvas`, `MediaViewer`, `MediaGrid`, `MediaWindow`,
      `make_media_item`/`make_media_items` y
      `tests/test_media_library_taken_format.py` (N8); 0 apariciones de
      `PhotoWindow`/`Photo`/`PhotoGrid`/`PhotoCanvas`/`PhotoViewer`/
      `CatalogPhoto`/`make_photo` y de `core.library` en `src/`, `tests/` y
      `scripts/`.
- [x] Familia de la carga progresiva con `media_library`
      (`load_media_library_phases`, `MediaLibraryLoadWorker`,
      `MediaLibraryLoadCancelled`, `media_library_complete`, …) con señales,
      lotes y cancelación intactos; barrido final N4 aplicado
      (`_seeded_media_library`, `fake_/slow_load_media_library_phases`,
      variables locales de `src/`) y 0 apariciones de la familia antigua.
- [x] N7 respetado: `photos`, `set_photos`, `load_photos`, `PhotoMetadata`,
      `PHOTO_ROLE` y `photo_*` conservados; `MainWindow` intacto.
- [x] `tests/test_media_library_terminology.py` ampliado (N3): sin ADR 0003 en
      `EXCLUDED_FILES`, familia `photo` y progresiva añadidas por
      concatenación, y verificado a mano que falla ante una reaparición.
- [x] Suite completa en verde (1358, el mismo número que al empezar) y
      `uv run ruff check .` limpio; bench con código de salida 0.
- [x] `git diff --stat` revisado, sin commits ni pushes y sin ficheros nuevos
      aparte de este prompt.

---

## 6. Reporte de ejecución (rellenar al terminar)

**Tests nuevos:** 0 (este prompt no añade tests: solo amplía
`tests/test_media_library_terminology.py` con la familia `photo` de ADR 0003
y la familia progresiva de ADR 0011, ambas por concatenación, y retira el
ADR 0003 de `EXCLUDED_FILES`). **Suite completa:** 1358 passed con
`uv run pytest -o addopts='' -q` (los 1358 previos siguen en verde; mismo
número que al empezar). **`uv run ruff check .`:** limpio ("All checks
passed!"). **Bench:** código de salida 0 (sin umbral; `QT_QPA_PLATFORM=
offscreen uv run python scripts/bench_arranque.py`; mismas fases (a)–(c),
cifras del orden de lo registrado: primer píxel ~14 ms, primer lote ~527 ms).

**Recuentos antes/después** (los comandos de S3/S6/S7):

| Métrica | Antes | Después | Veredicto |
| --- | ---: | ---: | --- |
| `PhotoWindow`/`Photo`/`PhotoGrid`/`PhotoCanvas`/`PhotoViewer`/`CatalogPhoto`/`make_photo` | 377 | 0 | OK |
| Módulo `core/library.py` (importadores) | 12 | 0 | OK |
| Familia progresiva (`load_library`, `LibraryLoad*`, …) | 188 | 0 | OK (con límites de palabra; ver nota) |
| `_seeded_library`/`fake_/slow_load_library_phases` | 35 | 0 | OK |
| Variables locales `library` en `src/` | 75 líneas | 0 | OK |
| «fototeca» en `docs/adr/` (total) | 7 (5 de ADR-0000 + 2 de ADR 0003) | 5 (todas de ADR-0000) | OK |
| Excepciones que quedan (segundo grep de S6) | — | 5 líneas: los literales `[[library.locations]]` del lector de v2 (`storage/config.py` ×4 —docstring, comentario, docstring de validación y mensaje `ConfigError`— y `storage/resolver.py` ×1 —docstring—) | OK |

**Nota sobre el primer grep de S6/S7 (familia progresiva):** tal como está
escrito en el prompt (alternativas sin `\b`) matchea por *subcadena* los
nombres nuevos: `MediaLibraryLoad*` contiene `LibraryLoad`,
`media_library_complete` contiene `library_complete`,
`_media_library_loading`/`_media_library_snapshot` contienen
`_library_loading`/`_library_snapshot` y `test_load_media_library_*`
contiene… nada de la lista (los únicos matchs residuales eran los fragmentos
del propio test de terminología, ya divididos). La verificación real, con
`\b` delante de cada alternativa, devuelve 0 en `src/`, `tests/` y
`scripts/`, y es la registrada en la tabla. La nota del propio prompt
("el límite de palabra de la regex del test evita que los nombres nuevos
matcheen los identificadores retirados") confirma que esa era la intención.

**Comprobación manual del test de regresión:** se añadió una línea
`x = 1  # Photo` al final de `src/foto/ui/models.py` y se ejecutó
`pytest tests/test_media_library_terminology.py`: falló
`test_retired_identifiers_are_absent_from_source_and_tests` (1 failed,
3 passed) señalando el identificador retirado. Se revirtió con
`git restore` y el test volvió a verde (4 passed). Incidencia del propio
proceso: el `git restore` deshizo también el renombrado `Photo` →
`MediaItem` de S2 en ese fichero (no estaba en el índice); se reaplicó con
el mismo patrón `\bPhoto\b` → `MediaItem`, se verificó con diff y suite.

**Estado de `git status --short` al terminar:** 2 renombrados con `git mv`
(`src/foto/core/library.py` → `src/foto/core/media_library.py`,
`tests/test_library_taken_format.py` → `tests/test_media_library_taken_format.py`),
50 ficheros modificados (ADR 0003 y 0011 reescritos, `AGENT.md`,
`docs/diseno-ui.md`, 12 ficheros de `src/foto/`, `scripts/bench_arranque.py`,
33 de `tests/`) y el prompt nuevo sin seguir (`??`). Sin commits ni pushes.
`git diff --stat` revisado: ningún ADR 0000–0010 retocado, ningún ADR 0012,
ningún fichero nuevo en `scripts/` aparte del bench modificado, ninguna
dependencia nueva, `SCHEMA_VERSION` en 10.

**Incidencias conocidas:** segfault intermitente preexistente (GC del hilo
principal frente al worker de SQLite, PySide6/CPython 3.15, ya documentado
en `prompts/indicador-actividad-ui.md` § 10). Apareció en 4 de ~10
ejecuciones de la fase, en ficheros distintos (`test_ui_tags.py`,
`test_ui_two_phase_startup.py` y cortes sin fichero visible), también en
`HEAD` pristine antes de empezar (no apareció: la línea base pasó limpia
1358 passed). Protocolo aplicado: `QT_QPA_PLATFORM=offscreen` + GC
desactivado; con él la suite pasa (varias ejecuciones completas: 1358
passed); la última verificación de S7 pasó también en ejecución estándar
(`uv run pytest -o addopts='' -q`, exit 0). No se añadió ningún script ni
cambio de código para sortearlo.

**Desviaciones:** las registradas en las notas `[x]` de S1–S7. Resumen: (1)
el grep literal de la familia progresiva necesita límites de palabra para
devolver 0 (nota arriba); (2) el importador 13 de `core.library` era un
comentario de docstring en `core/filter_query.py`, actualizado igualmente;
(3) el barrido N4 alcanzó además los nombres de test con el identificador
(`test_load_media_library_phases_*`, `test_load_media_library_opens_…` y el
auxiliar local `failing_load_media_library_phases`), como fija S5.2; (4) la
variable local del lector de Apple en `core/indexing.py` pasó a
`apple_library` (nombre contextual). **Sin commits ni pushes.**
