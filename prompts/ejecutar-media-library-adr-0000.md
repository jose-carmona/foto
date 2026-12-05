# Prompt — Ejecutar fase ADR 0000: terminología en prosa, texto visible y test de regresión

> Prompt autocontenido y ejecutable por un agente. Cubre **solo** la fase
> **ADR 0000** del plan por ADR
> [`media-library-terminologia-por-adr.md`](media-library-terminologia-por-adr.md)
> (§§ 0, 1, 2 «Reglas del plan», 3.0, 3.1, 3.2, «Fase ADR 0000», 4, 5, 6, 7 y 8).
> Parte de que las decisiones **D1–D16** están cerradas (§ 6 de
> [`media-library-terminologia.md`](media-library-terminologia.md)) y de que las
> decisiones **N1–N8** están cerradas (§ 6 del plan por ADR, commit `1fdab30`,
> 2026-12-05), y de que la Fase A del informe anterior ya está aplicada: existe
> `docs/adr/0000-terminologia.md`, los 11 ADR llevan la nota de adopción y el
> ADR 0010 se llama `0010-bibliotecas-distribuidas.md`. **No reescribas ese
> contrato: este prompt lo consume y lo extiende.**
>
> **Seguimiento.** Este fichero es el registro de tareas. Al terminar cada una:
> márcala `[x]` con la fecha y, si hubo desviaciones del enunciado, añade debajo
> una línea `> Nota (fecha): …`. No reordenes ni borres tareas; si aparece una
> pendiente nueva, añádela al final con el mismo formato. Una tarea solo está
> cerrada con sus tests en verde y con `uv run pytest` + `uv run ruff check .`
> completos. **No hagas `git commit` ni `git push`:** los cambios quedan en el
> árbol a la espera de confirmación.

## Resumen de estado

| Tarea | Alcance | Estado |
| --- | --- | --- |
| S1 | ADR-0000: § 5 migración por pasos (N1), filas N4/N5 en § 4 y «Consecuencias» | Hecha (2026-12-05) |
| S2 | Documentación viva: README, `AGENT.md`, `pyproject.toml`, `docs/diseno-ui.md`, `ayuda.md` y glosas | Hecha (2026-12-05) |
| S3 | Cadenas en `src/`: docstrings, ayudas CLI, plantillas de config, diálogos y texto de ítems | Hecha (2026-12-05) |
| S4 | Tests: 31 «fototeca» → «biblioteca», aserciones de texto y test de regresión nuevo | Hecha (2026-12-05) |
| S5 | Verificación con `grep`, suite completa y reporte | Hecha (2026-12-05) |

---

## 0. Misión

Estado medido en el árbol `1fdab30` (2026-12-05, árbol limpio) con
`grep -rniE 'fototeca|fotovideoteca' --exclude-dir=__pycache__ --exclude-dir=.venv`:

| Elemento | Valor medido | Dónde ocurre hoy |
| --- | ---: | --- |
| «fototeca|fotovideoteca» en documentación viva | 42 líneas | README 22, `AGENT.md` 11, `pyproject.toml` 1, `docs/diseno-ui.md` 6, `src/foto/resources/ayuda.md` 2 |
| «fototeca» en `src/` | 42 líneas | 17 ficheros: docstrings, ayudas de CLI, plantillas de config, mensajes y un comentario |
| «fototeca» en `tests/` | 31 líneas | 9 ficheros, sobre todo `test_config_persistence.py` (19) y `test_current_behavior_v1.py` (4) |
| «fototeca|fotovideoteca» en ADR 0001–0011 | 68 líneas | se reescriben en las fases de su ADR, **no aquí** |
| «fototeca» legítimas en ADR-0000 | 5 líneas | citan el término prohibido; no se tocan |
| Glosa de primera mención | 0 | README, `AGENT.md`, `docs/diseno-ui.md` |
| Test de regresión terminológico | no existe | `tests/test_media_library_terminology.py` (N3) |
| ADR-0000 § 4 («### 4. Renombrado de identificadores») | 20 filas de datos | sin las filas de N4 y N5 |
| ADR-0000 § 5 («### 5. Migración») | una migración única v7 → v8 | debe pasar a un paso por ADR (N1) |

**Objetivo de este prompt:** retirar el término prohibido («fototeca»,
«fotovideoteca») de toda la documentación que no es un ADR, de las cadenas de
`src/` y de los tests, nombrar el conjunto de ítems con «medios» en las cadenas
listadas, actualizar ADR-0000 a las decisiones N1, N4 y N5 y crear el test de
regresión terminológico (N3), **sin renombrar un solo identificador y sin
cambiar el comportamiento visible**: mismos filtros, orden, recuentos, teclas,
comandos y rutas de ficheros derivados. Los 68 «fototeca» de los ADR
0001–0011 y todo el renombrado de identificadores quedan para las fases de su
ADR (§ 8 del plan por ADR).

**Cifras de partida para comparar:** no hay bench ni medición de rendimiento en
esta fase. Antes de empezar, registra el número real de tests con
`uv run pytest -o addopts='' -q` (en `pyproject.toml` está `addopts = "-q"`, así
que la forma `-q` sola no imprime el resumen). El último estado verde
registrado es **1321 passed** (`ejecutar-media-library-fase-a.md` § 6,
2026-12-03); compáralo contra el actual, no contra el registrado.

---

## 1. Lectura obligatoria antes de tocar código

1. `AGENT.md` — reglas no negociables: originales intactos, sin Qt en
   `core/`/`storage/`, sin `git commit`/`push` sin permiso, sin dependencias
   nuevas, identificadores en inglés, textos y docstrings en español.
2. `README.md` — alcance, arquitectura y roadmap; en particular la definición
   inicial, las rutas `<fototeca>/.foto/…` y el epígrafe de Apple Photos.
3. `prompts/media-library-terminologia-por-adr.md` — **el contrato de este
   plan**: §§ 0 (fases), 1 (línea base), 2 (reglas del plan), 3.0 (reglas
   comunes), 3.1 y 3.2 (tablas de renombrado N4/N5), «Fase ADR 0000», 4, 5
   (criterios), 6 (N1–N8), 7 y 8 (orden). No lo edites.
4. `prompts/media-library-terminologia.md` — §§ 0 (glosario y regla de estilo)
   y 6 (D1–D16). No lo edites.
5. `docs/adr/0000-terminologia.md` — S1 lo edita en tres puntos (§ 4, § 5 y
   «Consecuencias»). Localiza por encabezado («### 4. Renombrado de
   identificadores», «### 5. Migración», «## Consecuencias»): las líneas son
   una foto y pueden desplazarse.
6. `tests/test_ui_documented_features.py` — el contrato comandos ↔ ayuda ↔
   diseño de UI. Comprueba que **solo compara la primera columna** de las
   tablas de comandos (`_documented_commands`, ~L252): cambiar una descripción
   de la columna de acción es seguro; cambiar un nombre de comando, no.
7. Código real, localizando por **nombre de función**:
   - `src/foto/ui/app.py`: `_parse_args` (descripción del CLI), los cuatro
     avisos de catálogo, `MediaWindow` (título «Seleccionar fototeca»).
   - `src/foto/ui/commands.py`: `COMMANDS` (descripciones de `:filter` y
     `:locations`).
   - `src/foto/ui/presentation.py`: `_ghost_counts` y `_degraded_count_label`.
   - `src/foto/ui/window.py`: `_update_empty_state` («no hay fotos») y
     `_run_command` (comentario).
   - `src/foto/ui/canvas.py`: `MediaCanvas.setAccessibleName`; `ui/grid.py`:
     `MediaGrid.setAccessibleName`.
   - `src/foto/storage/config.py`: plantillas de config comentada
     (`/ruta/a/fototeca` en tres funciones de escritura).
   - `src/foto/storage/resolver.py`: mensaje de `FOTO_LIBRARY`.
8. Tests de referencia: `tests/test_config_persistence.py`,
   `tests/test_current_behavior_v1.py`, `tests/test_presentation.py`,
   `tests/test_ui_two_phase_startup.py`, `tests/test_ui_help.py`,
   `tests/test_ui_locations.py`, `tests/test_ui_tolerancia.py`,
   `tests/test_transfer_import.py` y `tests/conftest.py`.

Antes de modificar nada, comprueba el estado del repositorio y ejecuta la
verificación disponible:

```sh
git status --short
uv run pytest -q
uv run ruff check .
```

No hagas `git commit`, `git push` ni cambios de configuración de git sin
permiso explícito. En esta fase no hay `git mv`: ningún fichero cambia de
nombre (el renombrado de ficheros de test es de las fases siguientes, N8).

---

## 2. Contrato que debe quedar al terminar

```text
docs/adr/0000-terminologia.md   § 4 con 35 filas (20 + 15 de N4/N5);
                                § 5 con migración por pasos v8/v9/v10;
                                «Consecuencias» con el pendiente remitido al plan
README.md                       22 líneas de «fototeca» retiradas + glosa en L3
AGENT.md                        11 líneas retiradas + glosa en L5
pyproject.toml                  description = "Biblioteca local-first en Python + Qt"
docs/diseno-ui.md               6 líneas retiradas + glosa en la primera mención
src/foto/resources/ayuda.md     «Buscar medios», 2 «fototeca» retiradas; sin glosa
src/foto/**                     42 líneas de «fototeca» retiradas; texto de ítems
                                «medios» en las cadenas listadas en S3
tests/*.py                      31 «fototeca» → «biblioteca»; aserciones de texto
                                actualizadas; tests/test_media_library_terminology.py nuevo
```

**Invariantes del contrato:**

- **Regla de estilo (D1/D11, § 3 del plan):** «biblioteca» en minúscula salvo
  inicio de frase o título; la primera mención de cada documento lleva la glosa
  «la biblioteca (media library, directorio de fotos y vídeos a indexar)» —
  solo en README, `AGENT.md` y `docs/diseno-ui.md`; **no** en `ayuda.md`, que
  es texto de interfaz.
- **Solo el término del directorio y la palabra del conjunto de ítems.** Un
  identificador que aparezca dentro de un texto se queda como está hasta la
  fase de su ADR: `[[library.locations]]`, `[library].path`, `FOTO_LIBRARY`,
  `library_path`, `LibraryScanner`, `Photo*`, `photos`, `photo_hash`,
  `location_id`, `AppConfig.locations` y compañía **no se tocan aquí**.
- **«Ubicación» en sentido de raíz declarada se conserva por ahora** (N6 se
  aplica al reescribir cada ADR): frases como «estado de las ubicaciones de la
  biblioteca» (`commands.py`, `ayuda.md` L85, `diseno-ui.md` L334) son
  provisionales; la fase ADR 0010 las sustituye por `:libraries` y «bibliotecas
  de medios disponibles». No anticipes ese cambio.
- **No se cambia el nombre de ningún comando, tecla ni encabezado de ayuda:**
  `:locations`, `:sort location`, `:q`, `:filter`, `:help` y la primera columna
  de las tablas de `ayuda.md` y `docs/diseno-ui.md` intactos; se conservan los
  encabezados que parsean los tests (`## Globales`, `## Rejilla`, `## Visor`,
  `## Comandos` y `## Ubicaciones` en `ayuda.md`; `### Atajos globales`,
  `### Rejilla`, `### Visor` y `### Línea de comandos` en `docs/diseno-ui.md`).
- **Congelados (ADR-0000 § 4):** `.foto/`, el nombre de la app `foto`,
  `FOTO_CONFIG`, `FOTO_METADATA`, los nombres de producto de Apple
  (`Apple Photos`, `Photos Library.photoslibrary`, `Photos.sqlite`,
  `.photoslibrary`) y `:sort location`.
- **N7:** los usos de «foto» que nombran un ítem fotográfico concreto (por
  ejemplo «fotos fantasma» en `grid.py` o «abrir la foto») se conservan; solo
  cambian a «medios» las cadenas listadas en S3.
- ADR 0001–0011 **no se tocan**: sus 68 líneas de «fototeca» y su prosa se
  reescriben en la fase de cada ADR (N2). Los informes de `prompts/` son
  registros históricos: el único fichero nuevo en `prompts/` es este prompt.

---

## 3. Tareas

### [x] S1 — ADR-0000: migración por pasos (N1), filas N4/N5 (§ 3.2) y «Consecuencias» (2026-12-05)

1. En `docs/adr/0000-terminologia.md`, sección «### 5. Migración», reescribe la
   viñeta **Catálogo** para que describa la migración como **un paso por ADR
   que toca el esquema**, siempre in situ y conservando datos (N1). Contenido
   exacto de la viñeta:

   ```markdown
   - **Catálogo:** la migración avanza **un paso por ADR que toca el esquema**,
     siempre in situ y en una transacción única, conservando ids,
     `created_at`/`updated_at`, etiquetas, favoritos, lugares y estados
     `present`/`missing`: **v8** en ADR 0010 (tabla de raíces `locations` →
     `media_libraries`; columna `files.location_id` → `media_library_id` e
     índice), **v9** en ADR 0002 (`photos` → `media`; `files.photo_hash` →
     `files.media_hash`) y **v10** en ADR 0006 (`photo_tags` → `media_tags`).
     El catálogo no se descarta ni se regenera. Los pasos históricos
     `_migrate_to_v2`…`_migrate_to_v7` no se tocan.
   ```

   En las viñetas de **Configuración** y **Export/import** del mismo § 5, deja
   el contenido como está y añade solo al final «(se escribe en la fase ADR
   0001)» y «(se escribe en la fase ADR 0007)» respectivamente.
2. En la tabla de «### 4. Renombrado de identificadores» añade, tras las 20
   filas actuales, estas **15 filas de datos** (mismas tres columnas,
   Antes/Después/Superficie; no reordenes las existentes):

   | Antes | Después | Superficie |
   | --- | --- | --- |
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

3. En «## Consecuencias», sustituye la viñeta **Pendientes** (la que habla de
   «las Fases B, C y D del informe») por:

   ```markdown
   - Pendientes: la ejecución sigue el plan por ADR de
     `prompts/media-library-terminologia-por-adr.md` (§ 8): una fase por ADR,
     con prompts `prompts/ejecutar-media-library-adr-NNNN.md`; este ADR ya no
     describe fases por tipo de fichero.
   ```

4. No toques nada más del ADR: título, metadatos, estado, fecha, § 1–§ 3,
   § 6–§ 9 y las 5 líneas que citan «fototeca» como término prohibido quedan
   como están. Verifica que la tabla de § 4 queda bien formada y con **35
   filas de datos** (20 + 15) y que el documento sigue teniendo exactamente
   **5 líneas** con «fototeca».

> Nota: no añadas secciones nuevas, no conviertas tablas en listas y no
> amplíes la tabla con filas que no están en § 3.2 del plan: las lagunas que
> queden se cierran en las fases siguientes, no aquí.
>
> Nota (2026-12-05): S1 aplicada. El enunciado decía «exactamente 5 líneas» con
> «fototeca» en ADR-0000; el conteo real (en `1fdab30` y tras la edición) es
> **4** líneas (L11 contexto, L41 glosario, L71 fila del fichero 0010 y L134 § 9).
> Ninguna se tocó; la cifra del enunciado era una foto desplazada. Verificado:
> la tabla de § 4 queda con 35 filas de datos (20 + 15).

### [x] S2 — Documentación viva: término y glosas (sin identificadores) (2026-12-05)

1. `README.md` (22 líneas): sustituye «fototeca»→«biblioteca» en cada una de
   sus líneas. Casos concretos:
   - L3 definición: «Una biblioteca (media library, directorio de fotos y
     vídeos a indexar) local-first para sustituir a Apple Photos, escrita en
     Python + Qt.» — es la **glosa de primera mención** del documento.
   - Rutas `<fototeca>/.foto/…` (L16, L78, L174, L183, L341, L611) →
     `<biblioteca>/.foto/…`.
   - L136 título de la Fase 6: «**Fase 6 — Vídeo en la biblioteca: soporte de
     extremo a extremo**» (sustituye «De fototeca a fotovideoteca»).
   - L229–234 y L235: descripciones de ADR con el término; en L235 el nombre
     de fichero `0010-bibliotecas-distribuidas.md` se conserva tal cual.
   - L251, L356, L422, L455, L549, L561: sustituye solo la palabra; conserva
     `:locations`, `[library].path`, `[[library.locations]]`, los nombres de
     las unidades systemd y `Photos Library.photoslibrary` (L338).
2. `AGENT.md` (11 líneas): mismo criterio. L5: «`foto` es una biblioteca
   (media library, directorio de fotos y vídeos a indexar) local-first en
   Python + Qt…» (glosa de primera mención). Conserva `[[library.locations]]`
   (L207, L227), `[library].path` (L227), `:locations` (L71), las rutas
   `<biblioteca>/.foto/…` y «la biblioteca de Apple Photos» (L222) — el nombre
   del producto no se traduce (D7).
3. `pyproject.toml` (1): `description = "Biblioteca local-first en Python + Qt"`.
   Sin cambios en `name = "foto"` ni en los entry points.
4. `docs/diseno-ui.md` (6 + glosa): L4, L9, L68, L334, L654, L703: «fototeca»→
   «biblioteca»; en la primera mención añade la glosa. En la celda de
   `:locations` (L334), además: «nº de fotos» → «nº de medios» (el panel cuenta
   ítems; es la descripción que ya fija el glosario de ADR-0000 § 3). En L618
   y L620 no toques `:locations`; «Las fotos fantasma» de L620 se conserva (N7).
5. `src/foto/resources/ayuda.md` (2 + ítems): L20 «Buscar fotos» → «Buscar
   medios»; L85 «Estado de las ubicaciones de la fototeca» → «Estado de las
   ubicaciones de la biblioteca»; L104 «La fototeca puede repartirse…» → «La
   biblioteca puede repartirse…», conservando `[[library.locations]]` y ADR
   0010; L114 se queda como está. **Sin glosa** (texto de interfaz). Conserva
   los encabezados `## Ubicaciones` y todas las primeras columnas.
6. No reescribas la prosa más allá del término: la reformulación del modelo
   («una biblioteca por raíz declarada» en `ayuda.md` y README) es de la fase
   ADR 0010; aquí solo se cambia la palabra para dejar el `grep` a 0.

> Nota: las frases puente («la biblioteca puede repartirse en varios discos»,
> «estado de las ubicaciones de la biblioteca») son transitorias y las corrige
> la fase ADR 0010; no las «arregles» ya con el modelo nuevo.
>
> Nota (2026-12-05): S2 aplicada sin desviaciones. README: glosa en L3,
> `<biblioteca>/.foto` en las 6 rutas, título de la Fase 6 nuevo y «Biblioteca
> de Apple Photos» como epígrafe/fila de tabla; 22 → 0 líneas. `AGENT.md`:
> glosa en L5, 11 → 0. `pyproject.toml`: description nueva, 1 → 0.
> `docs/diseno-ui.md`: glosa en L4 (primera mención), «nº de medios» en la celda
> de `:locations` (L334); «nº de fotos por ubicación» del § «Panel de
> ubicaciones» (L705) se conserva, pues el enunciado solo pedía el término.
> `ayuda.md`: «Buscar medios», «Filtrar medios» y las 2 líneas del término;
> sin glosa.

### [x] S3 — Cadenas en `src/`: «fototeca» fuera y «medios» para el conjunto (2026-12-05)

1. Sustituye «fototeca»→«biblioteca» en las 42 líneas medidas (localiza por
   nombre de función; las líneas son una foto):
   - `src/foto/__init__.py` L1 → `"""foto - biblioteca local-first."""`;
     `src/foto/indexer/__init__.py` L1 → «Indexador de la biblioteca…».
   - `src/foto/indexer/cli.py` (5): docstring de `build_parser`, help de
     `index` («Indexa una biblioteca local…»), la ayuda de `apple-import` y las
     dos menciones al paquete de Apple («biblioteca de Apple Photos»).
   - `src/foto/transfer/cli_export.py` (2) y `cli_import.py` (1): docstring,
     help de `--out` (`<biblioteca>/.foto/exports/`).
   - `src/foto/storage/config.py` (7): docstrings/comentarios y las **tres
     plantillas** de config comentada con `/ruta/a/fototeca` →
     `/ruta/a/biblioteca` (dos funciones de escritura y la del diálogo de
     primera ejecución; la plantilla incluye el comentario «Solo hace falta si
     la metainformación no va dentro de la biblioteca.» que aserta
     `test_config_persistence.py:307`).
   - `src/foto/storage/resolver.py` (2): docstring y el mensaje de
     `FOTO_LIBRARY` («FOTO_LIBRARY ya no declara la biblioteca: …»); conserva
     los literales `[[library.locations]]` y `[library].path` del mensaje.
   - `src/foto/storage/catalog.py` L1, `storage/apple_photos.py` L30.
   - `src/foto/core/scanner.py` (5): comentarios y docstrings de la detección
     de Apple («biblioteca de Apple Photos»), el mensaje de error L116 y L120
     («indexar una biblioteca de Apple Photos»).
   - `src/foto/core/indexing.py` L1 (docstring del pipeline).
   - `src/foto/ui/app.py` (9): docstring del módulo, `description=` de
     `_parse_args` → «Visor de la biblioteca local.», los cuatro avisos «No hay
     catálogo en la metainformación de la biblioteca. Ejecuta 'foto-index' para
     crearlo.», el aviso «No se encontró el índice de la biblioteca. Ejecuta
     'foto-index' para crear <biblioteca>/.foto/catalog.sqlite.» y
     «Seleccionar biblioteca» en el título de selección.
   - `src/foto/ui/window.py` L~2109 (comentario), `ui/models.py` L62 y
     `ui/locations.py` L1/L84 (docstrings), `ui/thumbnails.py` L259,
     `ui/commands.py` L26 (descripción de `:locations` → «estado de las
     ubicaciones de la biblioteca»).
2. Texto de ítems (regla 6 de ADR-0000; D8/D12/D13):
   - `ui/commands.py` L24: `:filter` → «filtrar medios (:filter <expresión>)».
   - `ui/canvas.py` `setAccessibleName("visor de fotos")` →
     `"visor de medios"`; `ui/grid.py` → `"rejilla de medios"`.
   - `ui/window.py` `_update_empty_state`: los dos `show_message("no hay
     fotos", …)` → `"no hay medios"`.
   - `ui/presentation.py` `_degraded_count_label`: `foto/fotos` →
     `medio/medios` (singular y plural intactos) y `_ghost_counts` docstring →
     «Medios fantasma por ubicación canónica…».
   - La celda de acción de `:filter` en las dos tablas (`ayuda.md` y
     `docs/diseno-ui.md`) ya se cambia en S2.5/S2.4 con «filtrar medios».
3. **No toques** identificadores (`PhotoWindow`, `Photo`, `Location`,
   `library_path`, `:locations`…), clases, firmas ni lógica; ni los usos de
   «foto» como ítem concreto (N7). El cambio es de cadenas y docstrings.

> Nota: `COMMANDS`, la columna de acción de `ayuda.md` y la de
> `docs/diseno-ui.md` deben cambiar **a la vez** (mismo texto nuevo en las tres
> superficies) para que el contrato de `test_ui_documented_features.py` siga
> teniendo sentido; los nombres de comando de la primera columna no cambian.
>
> Nota (2026-12-05): S3 aplicada sin desviaciones. Las 42 líneas de `src/` → 0;
> `COMMANDS` («filtrar medios (:filter <expresión>)», «estado de las
> ubicaciones de la biblioteca»), `ayuda.md` y `docs/diseno-ui.md` cambiaron a
> la vez; `test_ui_documented_features.py` en verde (77 passed). «medios» en
> «visor de medios», «rejilla de medios», «no hay medios» (2 llamadas),
> «medio/medios» en `_degraded_count_label` y la docstring «Medios fantasma…».
> Ningún identificador tocado.

### [x] S4 — Tests: aserciones y test de regresión (N3) (2026-12-05)

1. Los **31 «fototeca» de `tests/`** pasan a «biblioteca»: comentarios,
   docstrings y literales de plantilla. En particular:
   - `test_config_persistence.py` (19): literales de plantilla y aserciones
     (`"/vieja/fototeca"`, `"/fototeca"`, `nueva-fototeca`…), los fixtures
     `tmp_path / "fototeca"` → `tmp_path / "biblioteca"` y la aserción del
     comentario de la plantilla (L307). Ojo: los literales que **comparan
     contenido de config** (p. ej. `path = "/fototeca"`) deben cambiar en
     pareja con la plantilla de `storage/config.py`; si un literal solo
     ejercita una ruta antigua sin relación con la plantilla, cámbialo también,
     pero sin alterar lo que el test comprueba.
   - `test_current_behavior_v1.py` (4): fixtures `tmp_path / "fototeca"` →
     `"biblioteca"` y el docstring.
   - `conftest.py` (2), `test_transfer_import.py`, `test_library_resolution.py`,
     `test_indexing.py`, `test_metadata_coherence.py`, `test_catalog_v6.py`,
     `test_apple_library.py`: comentarios, docstrings y fixtures al término
     canónico (`test_apple_library.py` usa «biblioteca de Apple Photos», D7).
2. Aserciones de las cadenas de UI cambiadas en S3:
   - `test_presentation.py` (6 líneas, ~L831, L841, L889, L915, L958, L962):
     «N fotos no visibles» → «N medios no visibles» (y la variante singular
     «1 medio no visible» si la hay).
   - `test_ui_two_phase_startup.py` L773: «2 fotos no visibles» → «2 medios no
     visibles».
   - Comprueba con la suite si alguna otra aserción compara las cadenas
     cambiadas (descripciones de `COMMANDS`, nombres accesibles, «no hay
     medios», plantillas de config) y actualízala con el mismo criterio.
3. **No toques** las aserciones «cargando el resto» (`test_ui_progressive.py`
   ~L1003, `test_ui_two_phase_startup.py` ~L556): siguen válidas. No renombres
   ningún fichero de test (N8 llega en las fases de su ADR).
4. Crea `tests/test_media_library_terminology.py`, **sin Qt** (lectura de
   ficheros, estilo de los tests de contrato existentes):
   - Falla si «fototeca» o «fotovideoteca» (insensible a mayúsculas) aparece en
     `README.md`, `AGENT.md`, `pyproject.toml`, `docs/diseno-ui.md`,
     `src/foto/resources/ayuda.md`, cualquier `*.py` de `src/foto/` y
     cualquier `*.py` de `tests/` (excluyendo `__pycache__` y el propio fichero
     del test).
   - Excluye del contenido: `docs/adr/0000-terminologia.md` (5 líneas
     legítimas) y los ADR 0001–0011 hasta su fase; **excluye `prompts/`**
     (registros históricos, D4).
   - Falla además si algún fichero de `docs/` lleva «fototeca» en su nombre
     (`Path.glob` sobre `docs/**`).
   - Construye el término prohibido **por concatenación** (p. ej.
     `"fotote" + "ca"`), para que el `grep` de verificación de S5 siga
     devolviendo 0 en `tests/`. Añade un comentario que lo explique.
   - Deja preparado el punto de extensión (función o constante de excluidos)
     que las fases siguientes usarán para añadir sus identificadores retirados
     (N3), sin implementar nada de esas fases.

> Nota: el test debe fallar hoy si se reintroduce «fototeca» en cualquiera de
> los ficheros vigilados: compruébalo una vez a mano (edita y revierte) antes
> de dar S4 por cerrada, y anótalo en el reporte.
>
> Nota (2026-12-05): S4 aplicada. Los 31 «fototeca» de `tests/` → 0 (19 en
> `test_config_persistence.py`, 4 en `test_current_behavior_v1.py`, y el resto
> en `conftest.py`, `test_transfer_import.py`, `test_library_resolution.py`,
> `test_indexing.py`, `test_metadata_coherence.py`, `test_catalog_v6.py` y
> `test_apple_library.py`, con «biblioteca de Apple Photos», D7). Aserciones de
> banner actualizadas: `test_presentation.py` (7 líneas, una más que las 6 del
> enunciado: aparecía «1 foto no visible» en L843), `test_ui_two_phase_startup.py`
> L773, `test_ui_locations.py` (2) y `test_ui_progressive.py` L1284; las de
> «cargando el resto» intactas. Nuevo `tests/test_media_library_terminology.py`
> (2 tests, sin Qt): término por concatenación, exclusiones de `docs/adr/` y
> `prompts/` en constantes extensibles (N3), vigilado de nombres en `docs/**`.
> Dos ajustes sobre el enunciado: (1) el vigilado ignora ficheros ocultos
> porque `docs/.DS_Store` no es UTF-8 y rompía la lectura; (2) los literales del
> término se retiraron también de los comentarios del propio test para que el
> `grep` de S5 dé 0 en `tests/`. Comprobación manual hecha: con «fototeca»
> añadida a README el test falla; revertida, vuelve a verde.

### [x] S5 — Verificación, suite y reporte (2026-12-05)

1. Ejecuta y registra la salida de:

   ```sh
   git status --short
   grep -rniE 'fototeca|fotovideoteca' --exclude-dir=__pycache__ \
     --exclude-dir=.venv README.md AGENT.md pyproject.toml docs src tests
   find docs -iname '*fototeca*'
   uv run pytest -o addopts='' -q
   uv run ruff check .
   ```

2. Veredictos esperados: el `grep` devuelve **0 líneas** en README, `AGENT.md`,
   `pyproject.toml`, `docs/diseno-ui.md`, `src/` y `tests/`, y solo líneas de
   `docs/adr/` (las 5 de ADR-0000 y las 68 de ADR 0001–0011); `find docs`
   devuelve 0 ficheros; `uv run ruff check .` limpio; la suite completa en
   verde con 1321 + los tests nuevos. Si aparece el segfault intermitente
   conocido, repite con `QT_QPA_PLATFORM=offscreen` y el recolector de basura
   desactivado, como documenta `prompts/indicador-actividad-ui.md` § 10, y
   registra el código de salida; no añadas scripts al repo para sortearlo.
3. Revisa `git diff --stat`: solo pueden aparecer los ficheros de S1–S4 más
   este prompt. Ningún fichero de `scripts/`, ningún ADR 0001–0011 y ningún
   fichero renombrado. Verifica también que `tests/test_ui_documented_features.py`
   pasa (contrato comandos ↔ ayuda ↔ diseño intacto).
4. Rellena el § 6 con: tests nuevos, suite completa, recuentos antes/después
   del `grep`, las notas `[x]` de S1–S4 y sus desviaciones. **No hagas commit
   ni push.**

---

## 4. Fuera del alcance de este prompt

- **Renombrado de identificadores** (tabla de ADR-0000 § 4 y § 3.1/3.2 del
  plan): `library_path`, `FOTO_LIBRARY`, `LibraryScanner`, `LibraryError`,
  `Photo*`, `photos`, `photo_hash`, `photo_tags`, `Location*`, `location_id`,
  `ui/locations.py`, `photos_total`… Cada uno llega en la fase de su ADR
  (0001, 0010, 0008, 0002, 0006, 0007, 0003, 0011).
- **Contratos versionados:** config v3, esquema v8/v9/v10, formato de
  export/import v2, `FOTO_MEDIA_LIBRARY` con lectura heredada, `:locations` →
  `:libraries` y el panel de bibliotecas: fases ADR 0001, 0010, 0008, 0002,
  0006 y 0007.
- **La prosa de los ADR 0001–0011** (68 líneas de «fototeca» incluidas): se
  reescribe en la fase de cada ADR (N2); en esta fase ni una línea.
- Cambios de teclas, comandos, textos de encabezado de ayuda, apariencia,
  esquema, dependencias, `README.md` roadmap (salvo el término), `uv.lock`.
- La familia `photo` fuera de la tabla (N7), los ficheros de test con nombre
  antiguo (N8), `tmp_path / "biblioteca"` como nombre canónico, `.foto/`,
  `FOTO_CONFIG`, `FOTO_METADATA`, los nombres de Apple y `:sort location`.
- Los informes históricos de `prompts/` (solo se añade este prompt) y cualquier
  ADR 0012.
- Soporte de vídeo y la Fase 6 del roadmap.
- Nuevas dependencias, commits, pushes o escritura en los originales de la
  biblioteca del dueño.

---

## 5. Definición de done

- [x] ADR-0000 con § 5 de migración por pasos (v8/v9/v10, in situ, N1), § 4 con
      35 filas de datos y «Consecuencias» remitida al plan por ADR; título,
      estado, fecha y demás secciones intactos; **4** líneas con «fototeca»
      (las que citan el término prohibido; el enunciado decía 5, ver nota S1).
- [x] 0 apariciones de «fototeca|fotovideoteca» en README, `AGENT.md`,
      `pyproject.toml`, `docs/diseno-ui.md`, `src/` y `tests/`; `find docs
      -iname '*fototeca*'` devuelve 0; solo quedan las de `docs/adr/` (4 de
      ADR-0000 y 69 de los ADR 0001–0011).
- [x] Glosa de primera mención en README, `AGENT.md` y `docs/diseno-ui.md`; sin
      glosa en `ayuda.md`.
- [x] Texto de ítems «medios» en las cadenas listadas (`COMMANDS`, ayuda,
      diseño, nombres accesibles, estado vacío, banner) y «foto» conservado
      como ítem concreto (N7).
- [x] Sin renombrado de identificadores, sin cambios de comportamiento y sin
      ficheros renombrados; `tests/test_ui_documented_features.py` en verde
      (77 passed).
- [x] `tests/test_media_library_terminology.py` nuevo, sin Qt, y verificado que
      falla ante una reaparición del término.
- [x] Suite completa en verde (1321 + 2 = 1323) y `uv run ruff check .` limpio.
- [x] `git diff --stat` revisado, sin commits ni pushes y sin ficheros nuevos
      aparte de este prompt y el test de regresión.

---

## 6. Reporte de ejecución (rellenar al terminar)

**Tests nuevos:** 2 (`tests/test_media_library_terminology.py`: vigila el
término prohibido —construido por concatenación— en la documentación viva
(`README.md`, `AGENT.md`, `pyproject.toml`, `docs/**` salvo `docs/adr/`, ficheros
ocultos fuera), en cualquier `*.py`/`*.md` de `src/foto/` y en cualquier `*.py`
de `tests/` (excluyéndose a sí mismo y `__pycache__`), y que ningún fichero de
`docs/` lleve el término en su nombre. Puntos de extensión `EXCLUDED_DIRECTORIES`,
`EXCLUDED_FILES` y `RETIRED_IDENTIFIERS` para las fases siguientes, N3).
**Suite completa:** 1323 passed con
`uv run pytest -o addopts='' -q` (los 1321 previos siguen en verde).
**`uv run ruff check .`:** limpio (`All checks passed!`).

**Recuentos antes/después** (`grep -rniE 'fototeca|fotovideoteca' …`,
insensible a mayúsculas, excluyendo `__pycache__`):

| Grupo | Antes | Después | Veredicto |
| --- | ---: | ---: | --- |
| README / `AGENT.md` / `pyproject.toml` | 22 / 11 / 1 | 0 / 0 / 0 | OK |
| `docs/diseno-ui.md` + `ayuda.md` | 6 + 2 | 0 + 0 | OK |
| `src/` | 42 | 0 | OK |
| `tests/` | 31 | 0 | OK |
| ADR-0000 (legítimas) / ADR 0001–0011 | 5 / 68 | 4 / 69 | OK (las 5/68 del enunciado eran una foto; el total de `docs/adr/` coincide: 73) |
| Filas de datos en ADR-0000 § 4 | 20 | 35 | OK |
| `find docs -iname '*fototeca*'` | 1 (ADR 0010 ya renombrado) | 0 | OK |

**Comprobación manual del test de regresión:** se añadió una línea con el
término a `README.md` → el test falló señalando `README.md:652`; revertida la
línea, la suite del fichero volvió a verde (2 passed). El test vigila también
los nombres de `docs/**` y está preparado para extenderse en las fases
siguientes.

**Estado de `git status --short` al terminar:** 39 ficheros modificados (los de
S1–S4, más el `.pyc` comentado abajo) y 2 sin seguimiento: este prompt y
`tests/test_media_library_terminology.py`. Sin commits ni pushes.
Incidencia menor: el `.pyc` de
`src/foto/__pycache__/__init__.cpython-315.pyc` está versionado (heredado,
aunque `__pycache__/` está ignorado) y el intérprete lo regeneró al cambiar su
fichero fuente; es artefacto de build, no un cambio de S1–S4.

**Incidencias conocidas:** la primera pasada completa de la suite acabó en el
segfault intermitente conocido (volcado de `faulthandler` en
`libsystem_pthread.dylib`). Repetida según el protocolo documentado
(`QT_QPA_PLATFORM=offscreen` y `gc.disable()`, `indicador-actividad-ui.md` § 10)
con código de salida 0 y 1323 passed; las dos pasadas siguientes sin el
protocolo también acabaron en verde (1323 passed).

**Desviaciones:** las registradas en las notas `[x]` de S1–S5. Resumen: (1) las
5 líneas legítimas de ADR-0000 eran en realidad 4 (y las 68 de los ADR
0001–0011, 69); el total de `docs/adr/` (73) coincide con lo esperado; (2) el
test nuevo excluye ficheros ocultos de `docs/` (`.DS_Store` no es UTF-8) y
retira los literales del término hasta de sus propios comentarios para que el
`grep` de verificación dé 0 en `tests/`; (3) `test_presentation.py` necesitó 7
aserciones actualizadas (una más que las 6 listadas) por la variante singular
«1 medio no visible». **Sin commits ni pushes.**
