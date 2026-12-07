# Informe — Terminología por ADR: cada fase modifica un ADR y su código

> **Informe de investigación y planificación.** Este documento **no ejecuta
> código**: produce evidencia, decisiones y un plan concreto que un prompt de
> ejecución (`_plantilla-ejecucion.md`) convertirá en tareas. Es la
> **alternativa** a [`media-library-terminologia.md`](media-library-terminologia.md):
> mismo objetivo, mismo glosario y mismas decisiones cerradas (D1–D16). Cambia
> únicamente cómo se reparte el trabajo, así que sustituye el plan de fases
> (§ 3) y el orden de ejecución (§ 8) de aquel informe. El informe anterior no
> se modifica y sigue siendo el registro de las decisiones. Leer `AGENT.md`,
> `README.md` y `docs/adr/0000-terminologia.md` antes de empezar.

- **Fecha:** 2026-12-05
- **Ámbito:** todo el árbol versionado salvo binarios y `uv.lock`: `README.md`,
  `AGENT.md`, `pyproject.toml`, `docs/` (ADR 0000–0011 y `diseno-ui.md`),
  `src/foto/` (incluido `resources/ayuda.md`), `scripts/` y `tests/`. Estado
  medido: commit `6dca037` más la Fase A del informe anterior aplicada en el
  árbol de trabajo **sin commit** (ADR-0000 creado, nota de adopción en los 11
  ADR, ADR 0010 renombrado, fila de ADR-0000 en el índice de README).
- **Estado:** ejecutado. Las doce fases y el cierre (§ 8) se aplicaron entre
  el 2026-12-05 y el 2026-12-06 mediante los prompts
  `ejecutar-media-library-adr-*.md` y
  [`ejecutar-media-library-cierre.md`](ejecutar-media-library-cierre.md); el
  registro de tareas de cada fase está en su prompt. Este fichero queda como
  registro de la investigación y del plan y no se modifica más allá de esta
  línea (§ 9).
- **Objetivo:** el del informe anterior: adoptar **`biblioteca`** (es) y
  **`media library`** (en) como nombre canónico del directorio con contenido a
  indexar, eliminar «fototeca» y «fotovideoteca» y renombrar identificadores,
  claves TOML, variable de entorno, esquema SQLite y formato de export/import
  con migración retrocompatible. **Cambio de estrategia:** el trabajo se
  ejecuta en vertical, con **una fase por ADR**. Cada fase reescribe un ADR y
  aplica en el código, en los tests y en la documentación viva las
  consecuencias de ese ADR.
- **Umbral verificable:** al cerrar cada fase, el ADR de esa fase, su código,
  sus tests y los pasajes de documentación que tratan el tema dicen lo mismo,
  y `uv run pytest` y `uv run ruff check .` están en verde. Al cerrar el plan:
  **0** apariciones de «fototeca» o «fotovideoteca» fuera de ADR-0000; **0**
  identificadores con `library` fuera de las excepciones de § 5; configuración
  v3; formato de export/import v2; esquema migrado por pasos desde v7 hasta la
  versión final; `:libraries` en `COMMANDS`, ayuda y diseño de UI; ningún
  ADR 0012.
- **Relacionado:** [`media-library-terminologia.md`](media-library-terminologia.md)
  (decisiones D1–D16 y glosario), `docs/adr/0000-terminologia.md` (contrato
  canónico), [`ejecutar-media-library-fase-a.md`](ejecutar-media-library-fase-a.md)
  (ejecutada el 2026-12-03; creó ADR-0000 y las notas de adopción). Los prompts
  de las fases B, C y D del informe anterior no llegaron a escribirse: los
  sustituyen las fases de este plan.

> **Reglas de este informe:** distinguir siempre lo **medido** de la
> **hipótesis** y de la **propuesta**; toda cifra lleva un comando
> reproducible y las decisiones pendientes llevan recomendación. Sin tocar
> originales ni la biblioteca del dueño, sin dependencias nuevas, sin commits
> ni pushes.

---

## 0. Misión / resumen ejecutivo

Hoy conviven tres nombres para el mismo directorio: «fototeca» (documentación
y mensajes), «biblioteca» (UI, docstrings y tests) y `library` (identificadores,
configuración, entorno y esquema). El informe anterior cerró el vocabulario:
una **biblioteca** (**media library** en inglés) es un directorio con contenido
a indexar, y cada raíz declarada en la configuración es una biblioteca. Ese
contrato ya está escrito en ADR-0000. Lo que queda es ejecutarlo.

El plan anterior repartía el trabajo por tipo de fichero: primero la decisión,
después un renombrado integral del código, luego la documentación y al final la
UI. Ese reparto tiene dos problemas **medidos**:

1. **Obligaba a documentar nombres que aún no existen.** Su Fase B debía
   escribir `[[media_library]]`, `FOTO_MEDIA_LIBRARY` y `:libraries` en
   `AGENT.md`, README, ayuda y diseño de UI antes de que el código los tuviera.
   Además, cambiar `:locations` por `:libraries` solo en la documentación deja
   en rojo `tests/test_ui_documented_features.py`, que exige que los comandos
   de `ayuda.md` y de `docs/diseno-ui.md` coincidan con `COMMANDS` en los dos
   sentidos.
2. **Concentraba el cambio más arriesgado en un solo paso.** Su Fase D
   renombraba de una vez tres contratos versionados que pertenecen a ADR
   distintos. El catálogo, en cambio, siempre ha evolucionado de otro modo:
   cada ADR que cambió el esquema añadió un paso de migración propio
   (`_migrate_to_v4` por ADR 0006, `_migrate_to_v5` por ADR 0007,
   `_migrate_to_v6` por ADR 0010 y `_migrate_to_v7` por ADR 0009, todos en
   `src/foto/storage/catalog.py`).

Este plan sigue el patrón que el repositorio ya usa. **Cada fase toma un ADR,
lo reescribe con el vocabulario y el modelo nuevos, y aplica después las
consecuencias en el código:** los identificadores que ese ADR introdujo, su
paso de migración si toca el esquema, sus tests y los pasajes de README,
`AGENT.md`, `docs/diseno-ui.md` y `ayuda.md` que describen ese tema. Al cerrar
la fase, el árbol es coherente y la suite está en verde; la fase siguiente
arranca desde ahí.

| ID | Hallazgo | Tipo | Prioridad | Esfuerzo | Riesgo |
| --- | --- | --- | --- | --- | --- |
| H1 | El reparto por tipo de fichero deja documentación por delante del código y rompe el contrato comandos ↔ documentación entre fases | Planificación | P0 | — | Alto |
| H2 | El catálogo ya avanza con un paso de migración por ADR; el plan puede copiar ese patrón | Oportunidad | P0 | — | Bajo |
| H3 | La tabla de renombrado de ADR-0000 no cubre otros 65 identificadores con `library` (327 apariciones: carga progresiva, errores, módulos, auxiliares de tests), así que su propia verificación («0 usos de `library`») no se puede cumplir solo con esa tabla | Contrato incompleto | P0 | M | Medio |
| H4 | 1492 apariciones de identificadores con `location`; salvo unas 140 de sentido geográfico, el resto nombra raíces declaradas (`location_id`, `Location`, `sync_locations`…) y no tiene decisión | Decisión pendiente | P1 | L | Medio |
| H5 | 152 líneas con el término prohibido: README 22, `AGENT.md` 11, `pyproject.toml` 1, `docs/diseno-ui.md` 6, los ADR 0001–0011 68, `src/` 44 | Corrección de vocabulario | P0 | M | Bajo |
| H6 | La Fase A del informe anterior está aplicada sin commit y este plan edita los mismos ficheros | Estado del árbol | P0 | XS | Bajo |
| H7 | Los ADR 0002 y 0003 llaman `locations` a la tabla de apariciones de ficheros que desde el esquema v6 se llama `files`; no es la tabla de raíces que pasa a `media_libraries` | Trampa de lectura | P0 | XS | Medio |

**Fases.** El orden es el de ejecución; cada una tiene su propio prompt.

| Orden | Fase | Qué cambia en el ADR | Consecuencias en el código | Esfuerzo |
| --- | --- | --- | --- | --- |
| 1 | ADR 0000 | § 5 (migración por pasos) y § 4 (filas nuevas de N4 y N5) | Solo texto: prosa, docstrings y cadenas visibles con «fototeca» y con «foto» para los ítems; test de regresión terminológico | M |
| 2 | ADR 0001 | Configuración v3 y lectura de v1 y v2 | `storage/config.py`: `[[media_library]]`, conversión de v1 y v2, aviso y escritura en v3 | M |
| 3 | ADR 0010 | Título y modelo: una biblioteca por raíz declarada | Esquema v8 (`locations` pasa a `media_libraries`), sincronización, panel y `:libraries` | L |
| 4 | ADR 0008 | Título y cadena 2: `FOTO_MEDIA_LIBRARY` con lectura heredada | `storage/resolver.py`: variable de entorno, `media_library_path`, `MediaLibraryError` | M |
| 5 | ADR 0002 | Nombre de la tabla de ítems y del escáner | Esquema v9 (`photos` pasa a `media`, columna `media_hash`), `MediaLibraryScanner`, contadores del resumen | L |
| 6 | ADR 0006 | Tabla de asignaciones `media_tags` | Esquema v10 (`photo_tags` pasa a `media_tags`), `MediaTag` | M |
| 7 | ADR 0007 | Formato de export/import v2 | `transfer/`: escritura en v2 y lectura de v1 | S |
| 8 | ADR 0009 | Título y vocabulario; nombres de Apple intactos | Ninguno previsto; se comprueba que los nombres de producto no cambian | XS |
| 9 | ADR 0003 | Tablas y módulos que lee el visor | `MediaItem`, `MediaCanvas`, `MediaViewer`, `MediaGrid`, `MediaWindow`, `core/media_library.py` | L |
| 10 | ADR 0004 | Rutas y nombre de la tabla | Ninguno previsto; los nombres de los ficheros de caché no cambian | XS |
| 11 | ADR 0005 | Nombre de la tabla de ítems | Ninguno previsto | XS |
| 12 | ADR 0011 | Nombre de la excepción de cancelación y del módulo | Nombres de la carga progresiva y del bench | M |
| — | Cierre | ADR-0000: pendientes actualizados | Test de regresión completo, verificación final y reporte | S |

**Regla de trabajo:** una fase solo se cierra con su ADR reescrito, su código
renombrado, sus tests en verde y la suite completa pasada. La versión de
esquema de cada fase depende de la decisión N1 y del orden de la tabla.

---

## 1. Estado actual, evidencia y método

**Método:** revisión estática del árbol el 2026-12-05 (commit `6dca037` más la
Fase A sin commit) y conteo de apariciones. **No se ha ejecutado la suite**
para este informe: el último estado verde registrado es 1321 tests, en el
reporte de `ejecutar-media-library-fase-a.md`. Toda cifra de este apartado es
**medida**.

**Comandos reproducibles** (`rg` no está instalado en este entorno; se usa
`grep`. Los `.pyc` de `__pycache__` contienen texto antiguo, así que se
excluyen):

```sh
git status --short
git log -1 --format='%h %ad %s' --date=short
grep -rniEc 'fototeca|fotovideoteca' --exclude-dir=__pycache__ \
  README.md AGENT.md pyproject.toml docs src tests scripts | grep -v ':0$'
grep -rhoE '\w*[Ll]ibrary\w*' src tests scripts --include='*.py' | sort | uniq -c | sort -rn
grep -rhoE '\w*[Ll]ocation\w*' src tests scripts --include='*.py' | sort | uniq -c | sort -rn
grep -nE 'SCHEMA_VERSION =|def _migrate_to_v|ALTER TABLE' src/foto/storage/catalog.py
grep -rnE ':locations|:libraries' README.md AGENT.md docs src/foto/resources src/foto/ui/commands.py
```

**Línea base 1: el término prohibido** (líneas que contienen
«fototeca» o «fotovideoteca»):

| Grupo | Líneas | Dónde |
| --- | ---: | --- |
| `README.md` | 22 | definición, rutas `<fototeca>/.foto/`, Fase 6 del roadmap, sección de Apple Photos |
| `AGENT.md` | 11 | definición de `foto`, rutas, «Fototeca de Apple Photos» |
| `pyproject.toml` | 1 | `description` |
| `docs/` | 79 | 74 por corregir (ADR 0008: 26, ADR 0010: 13, ADR 0009: 10, ADR 0001: 6, ADR 0002: 6, `diseno-ui.md`: 6, ADR 0004: 3, ADR 0003: 2, ADR 0007: 2) y 5 legítimas en ADR-0000 |
| `src/` | 44 | 2 en `resources/ayuda.md`; el resto en docstrings, mensajes y ayuda de las CLI |
| `tests/` | 31 | sobre todo `test_config_persistence.py` (19) |
| `prompts/` | 94 | registros históricos: no se reescriben |

**Línea base 2: identificadores** (apariciones en `src/`, `tests/` y
`scripts/`):

| Familia | Apariciones | Identificadores principales |
| --- | ---: | --- |
| `library` | 319 | palabra suelta: claves TOML, `library.toml`, nombres locales |
| `library_path` | 70 | `ui/app.py` 26, `storage/config.py` 19, `core/library.py` 3, `scripts/bench_arranque.py` 1, el resto en tests |
| `LibraryError` | 43 | `core/errors.py`, `storage/resolver.py`, `core/scanner.py`, `indexer/cli.py` |
| `LibraryScanner` | 19 | `core/scanner.py` |
| Carga progresiva | unas 180 | `load_library`, `load_library_phases`, `LibraryFirstPhase`, `LibraryLoadPhases`, `LibraryLoadWorker`, `LibraryLoadCancelled`, `set_library`, `set_library_loading`, `library_complete` |
| `photo_hash` | 415 | 43 ficheros; `storage/catalog.py` 60, `storage/tags.py` 30, `core/indexing.py` 26, `ui/thumbnails.py` 18, transfer, UI y tests |
| `photo_tags` | 91 | `storage/catalog.py` 28, `storage/tags.py` 12, `storage/filter_sql.py`, transfer, `apple_photos.py` |
| Clases `Photo*` de la UI | 341 | `PhotoWindow` 156, `Photo` 110, `PhotoTag` 38, `PhotoGrid` 19, `PhotoCanvas` 12, `PhotoViewer` 6 |
| `photos_total` | 16 | `core/indexing.py` y resumen JSON |
| `location` en todas sus formas | 1492 | Unas 140 son geográficas (`location`, `LocationTerm`, `photo_location_display`). Del resto: `locations` 360, `location_id` 146, `Location` 133, `LocationStatus` 28, `resolve_locations` 25, `sync_locations` 23, `read_locations` 21 |
| Nombres de producto de Apple | 61 | `ApplePhotosLibrary`, `is_apple_photos_library`, `apple_library_factory`, `photoslibrary`: **congelados** |

**Línea base 3: qué menciona cada ADR** (líneas; los ADR se reescriben en su
fase):

| ADR | «fototeca» | `library` | `photo_hash` | `photo_tags` | `photos` | `locations` | `FOTO_LIBRARY` | `library.toml` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0001 | 6 | 9 | 0 | 0 | 0 | 0 | 1 | 3 |
| 0002 | 6 | 8 | 6 | 2 | 9 | 7 | 1 | 1 |
| 0003 | 2 | 4 | 1 | 1 | 13 | 4 | 0 | 0 |
| 0004 | 3 | 1 | 0 | 0 | 1 | 0 | 0 | 0 |
| 0005 | 0 | 1 | 0 | 0 | 3 | 0 | 0 | 0 |
| 0006 | 0 | 2 | 6 | 20 | 6 | 2 | 0 | 0 |
| 0007 | 2 | 1 | 0 | 7 | 7 | 0 | 0 | 0 |
| 0008 | 26 | 22 | 0 | 0 | 11 | 0 | 2 | 7 |
| 0009 | 10, dos de ellas «fotovideoteca» | 3 | 0 | 2 | 25 | 2 | 0 | 0 |
| 0010 | 13, dos de ellas «fotovideoteca» | 27 | 0 | 0 | 7 | 17 | 7 | 5 |
| 0011 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |

**Limitaciones:** las cifras son líneas o apariciones obtenidas con `grep`, no
una clasificación manual identificador por identificador; el reparto de N5 se
completa con `grep` al escribir el prompt de la fase ADR 0010. No se ha medido
el coste de ejecutar la suite después de cada fase. No se ha comprobado qué
`ALTER TABLE … RENAME` hace SQLite con las claves foráneas de este esquema: la
fase que estrene una migración debe probarlo (§ 7).

---

## 2. Diagnóstico

**Causa raíz, ya cerrada.** Faltaba un glosario que dijera qué se traduce, qué
se renombra y qué se congela. ADR-0000 lo resuelve: biblioteca es el directorio;
cada raíz declarada es una biblioteca; los ítems son fotos, vídeos o medios.

**Problema abierto: cómo ejecutar sin estados intermedios incoherentes.** El
código y la documentación están acoplados en dos puntos:

- `tests/test_ui_documented_features.py` (`_documented_commands`) lee la
  primera columna de la tabla «Comandos» de `ayuda.md` y de la sección «Línea
  de comandos» de `docs/diseno-ui.md`, y compara ese conjunto con `COMMANDS` en
  los dos sentidos. El nombre de un comando solo puede cambiar si cambian a la
  vez el código y los dos documentos.
- El esquema del catálogo guarda su historia en `storage/catalog.py`: el DDL
  original y las migraciones `_migrate_to_v2` a `_migrate_to_v7` usan los
  nombres de su época. Renombrar una tabla exige un paso de migración nuevo, no
  editar los antiguos.

**Reglas del plan:**

1. **Una fase, un ADR.** El ADR se reescribe cuando su código cambia, nunca
   antes.
2. **Cada identificador se renombra en la fase del ADR que lo introdujo.** Si
   dos ADR lo comparten, en la primera de sus fases que se ejecute. El reparto
   exacto está en § 3.1 y § 3.2.
3. **El esquema gana un paso de migración por ADR que lo toque** (decisión N1).
4. **La documentación viva se actualiza por temas**, en la fase del tema. Al
   cerrar cada fase, todo identificador que aparezca en README, `AGENT.md`,
   `docs/diseno-ui.md` o `ayuda.md` existe en el código.
5. **Cuando un ADR habla de algo que decide otro ADR, lo menciona sin detalle y
   remite a ese ADR.** Así ningún ADR queda describiendo un nombre viejo mientras
   llega la fase del otro.

**Lagunas del contrato cerrado.** La tabla de renombrado de ADR-0000 (20 filas)
no basta para cumplir su propia verificación. Deja fuera otros 65 identificadores
con `library` (H3) y no decide nada sobre los `location` que nombran raíces
(H4). Tampoco
lista la mayoría de los identificadores con `photo`, que hoy nombran cosas que
de verdad son fotos. Las tres lagunas se resuelven en § 6 (N4, N5 y N7).

**Prototipos probados sin tocar el repositorio:** ninguno.

---

## 3. Propuesta concreta por fases

> Cada punto indica fichero, sección o función y el cambio exacto. Las líneas
> son una foto: localizar siempre por nombre.

### 3.0 Reglas comunes a todas las fases

1. **El ADR.** Se reescribe por completo con el vocabulario y el modelo
   vigentes (N2). El cuerpo no conserva nombres antiguos, salvo los que el ADR
   describa como lectura de versiones anteriores. La situación anterior queda
   registrada como entrada fechada en la sección «Alternativas descartadas»,
   con el motivo y la referencia a ADR-0000. Se conservan el número, el estado
   y la fecha del ADR. La primera mención de «biblioteca» lleva la glosa de
   ADR-0000.
2. **El código.** Renombrado sin cambio de comportamiento: mismos filtros,
   recuentos, orden, teclas y rutas de ficheros derivados.
3. **Los tests.** Se actualizan los que usan un identificador o un texto
   renombrado. Cada paso de migración estrena un test propio.
4. **Documentación viva.** Solo los pasajes del tema de la fase.
5. **El verde.** La fase se cierra con `uv run pytest -q` y `uv run ruff check
   .` completos. `pyproject.toml` fija `addopts = "-q"`: para leer el total se
   ejecuta además `uv run pytest -o addopts='' -q`.
6. **Sin commits.** Los cambios quedan en el árbol a la espera de
   confirmación. El único comando de git permitido es `git mv` para los
   ficheros que cambian de nombre.

### 3.1 Tabla de renombrado cerrado, repartido por fase

Es la tabla de ADR-0000 § 4. Cada fila se ejecuta en la fase indicada.

| Antes | Después | Fase |
| --- | --- | --- |
| `[library]` / `[library].path` (v1) | `[[media_library]]` (v3), una entrada `default` | ADR 0001 |
| `[[library.locations]]` (v2) | `[[media_library]]` repetido (v3) | ADR 0001 |
| `FOTO_LIBRARY` | `FOTO_MEDIA_LIBRARY` | ADR 0008 |
| `library_path` | `media_library_path` | ADR 0008 |
| Tabla `locations` (raíces) | Tabla `media_libraries` | ADR 0010 |
| `ui/locations.py` | `ui/libraries.py` | ADR 0010 |
| Tabla `photos` | Tabla `media` | ADR 0002 |
| Columna `files.photo_hash` | Columna `files.media_hash` | ADR 0002 |
| `photo_hash` en Python y SQL | `media_hash` | ADR 0002 |
| `LibraryScanner` | `MediaLibraryScanner` | ADR 0002 |
| `photos_total`, `duplicate_photos`, `pruned_photos` | `media_total`, `duplicate_media`, `pruned_media` | ADR 0002 |
| Tabla `photo_tags` | Tabla `media_tags` | ADR 0006 |
| `PhotoTag` | `MediaTag` | ADR 0006 |
| Campo `photo` y `photo_hash` del JSON de transfer | `media` y `media_hash` (formato v2) | ADR 0007 |
| `Photo` (modelo de UI) | `MediaItem` | ADR 0003 |
| `PhotoCanvas`, `PhotoViewer` | `MediaCanvas`, `MediaViewer` | ADR 0003 |
| `PhotoGrid` | `MediaGrid` | ADR 0003 |
| `PhotoWindow` | `MediaWindow` | ADR 0003 |
| Variables de `scripts/bench_arranque.py` | Familia `media_library_*` | ADR 0011 |
| `docs/adr/0010-fototeca-distribuida.md` | `docs/adr/0010-bibliotecas-distribuidas.md` | Hecho (2026-12-03) |

**Congelado:** `.foto/`, el nombre de la app `foto`, `FOTO_CONFIG`,
`FOTO_METADATA`, los nombres de producto de Apple (`Apple Photos`,
`Photos Library.photoslibrary`, `Photos.sqlite`, `.photoslibrary` y sus
identificadores `ApplePhotosLibrary`, `is_apple_photos_library`,
`apple_library_factory`), `:sort location` y los nombres de las etiquetas del
sistema.

### 3.2 Ampliación de la tabla (decidida en N4 y N5)

**N4: identificadores con `library` que la tabla no lista.** Regla de familia:
`library` pasa a `media_library`.

| Antes | Después | Fase |
| --- | --- | --- |
| `LibraryError` | `MediaLibraryError` | ADR 0008 |
| `ENVIRONMENT_LIBRARY` | `ENVIRONMENT_MEDIA_LIBRARY` | ADR 0008 |
| Módulo `storage/library.py` (`foto_dir`, `thumbs_dir`) | `storage/media_library.py` | ADR 0008 |
| Módulo `core/library.py` | `core/media_library.py` | ADR 0003 |
| `CatalogPhoto` | `CatalogMedia` | ADR 0003 |
| `export_library` | `export_media_library` | ADR 0007 |
| `LIBRARY_SECTION`, `LOCATIONS_KEY`, `_validate_library_section`, `_update_library_path`, `AppConfig.library_path` | Sustituidos por el lector y el escritor de v3 | ADR 0001 |
| `load_library`, `load_library_phases`, `LibraryFirstPhase`, `LibraryLoadPhases`, `LibraryLoadWorker`, `LibraryLoadCancelled`, `set_library`, `set_library_loading`, `library_complete`, `_library_loading`, `_library_snapshot`, `_start_library_load`, `_on_library_*` | La misma familia: `load_media_library`, `load_media_library_phases`, `MediaLibraryFirstPhase`, `MediaLibraryLoadPhases`, `MediaLibraryLoadWorker`, `MediaLibraryLoadCancelled`, `set_media_library`, … | ADR 0011 |
| Auxiliares de tests con `library` (`_seeded_library`, `fake_load_library_phases`, `_with_library`, …) | Se renombran con el identificador de producción que ejercitan | La fase de ese identificador |

**N5: identificadores con `location` en el sentido de raíz declarada.**

| Antes | Después | Fase |
| --- | --- | --- |
| `Location` (`storage/config.py`), `LocationStatus` (`ui/models.py`), `AppConfig.locations` | `MediaLibrary`, `MediaLibraryStatus`, `AppConfig.media_libraries` | ADR 0010 |
| Columna `files.location_id` y el índice `files_location_idx` | `files.media_library_id` y `files_media_library_idx`, en el mismo paso de migración | ADR 0010 |
| `resolve_locations`, `read_locations`, `sync_locations`, `declared_locations`, `_enforce_location_rules` | `resolve_media_libraries`, `read_media_libraries`, `sync_media_libraries`, `declared_media_libraries`, `_enforce_media_library_rules` | ADR 0010 |
| `insert_named_location`, `get_named_location`, `list_named_locations`, `update_named_location`, `deactivate_named_location`, `reactivate_named_location`, `NamedLocationRow`, `mark_location_scanned`, `_scan_location`, `location_roots`, `frozen_locations`, `canonical_location`, `other_locations`, `default_location`, `DEFAULT_LOCATION_NAME`, `DEFAULT_LOCATION_TIER` | La misma familia: `insert_named_media_library`, `NamedMediaLibraryRow`, `_scan_media_library`, `DEFAULT_MEDIA_LIBRARY_NAME`, … | ADR 0010 |
| `LocationsOverlay`, `locations_overlay`, `_toggle_locations`, `LocationBanner`, `location_banner_text`, `location_banner_parts`, `_refresh_location_banner`, `set_locations`, `_locations_from`, `load_locations`, `render_locations`, `unavailable_locations` | En la UI se usa `librar`: `LibrariesOverlay`, `libraries_overlay`, `_toggle_libraries`, `LibraryBanner`, `library_banner_text`, `set_libraries`, `_libraries_from`, `load_libraries`, `render_libraries`, `unavailable_libraries` | ADR 0010 |
| Contadores del resumen `locations_total`, `pruned_locations`, `locations_scanned` | `media_libraries_total`, `pruned_media_libraries`, `media_libraries_scanned` | ADR 0010 |

**Se conservan, porque `location` significa lugar geográfico:** `:sort
location`, el campo `location` del modelo de ítem, `LocationTerm` (el filtro
`%lugar`), `_format_location`, las columnas `place_*` y `photo_location_display`.

### Fase ADR 0000 — Terminología en prosa y texto visible

Es la única fase transversal, porque ADR-0000 es el ADR transversal. No
renombra identificadores: cambia el nombre del directorio («fototeca» pasa a
«biblioteca») y la palabra con que se nombra el conjunto de ítems (regla 6 de
ADR-0000: «medios» cuando el texto hable de todos ellos). Un identificador que
aparezca en un texto se deja como esté hasta la fase de su ADR.

**En el ADR.**

1. Reescribir § 5 «Catálogo»: la migración es un paso por ADR (v8, v9 y v10),
   siempre in situ y conservando datos (N1).
2. Añadir a la tabla de § 4 las filas de § 3.2 (N4 y N5).
3. En «Consecuencias», sustituir el párrafo de pendientes por una referencia a
   este plan.

**En la documentación viva (solo el término).**

1. `README.md` (22 líneas): definición de `foto`, rutas
   `<biblioteca>/.foto/…`, título de la Fase 6 del roadmap («Vídeo en la
   biblioteca: soporte de extremo a extremo») y epígrafe «Biblioteca de Apple
   Photos».
2. `AGENT.md` (11): «`foto` es una biblioteca local-first en Python + Qt…»,
   rutas y «Biblioteca de Apple Photos».
3. `pyproject.toml` (1): `description = "Biblioteca local-first en Python + Qt"`.
   `name = "foto"` y los entry points no cambian.
4. `docs/diseno-ui.md` (6) y `src/foto/resources/ayuda.md` (2).
5. Glosa de primera mención en README, `AGENT.md` y `docs/diseno-ui.md`. No en
   `ayuda.md`, que es texto de interfaz.

**En el código (solo cadenas).**

1. Docstrings y ayudas de línea de comandos con «fototeca» (44 líneas en
   `src/`): `src/foto/__init__.py`, `indexer/`, `transfer/cli_export.py`,
   `transfer/cli_import.py`, `storage/config.py` (incluidas las tres plantillas
   `/ruta/a/fototeca`), `storage/resolver.py`, `storage/catalog.py`,
   `storage/apple_photos.py`, `core/scanner.py`, `core/indexing.py` y `ui/`.
2. Diálogos y mensajes de `ui/app.py`: «Visor de la biblioteca local.»,
   «Seleccionar biblioteca» y «No hay catálogo en la metainformación de la
   biblioteca. Ejecuta 'foto-index' para crearlo.».
3. Nombres accesibles y estados vacíos: «visor de medios», «rejilla de medios»,
   «no hay medios».
4. Ítems: «Buscar medios»; `:filter` descrito como «filtrar medios (:filter
   <expresión>)» en `COMMANDS` y en la columna de acción de las dos tablas;
   «Medios fantasma»; «N medios no visibles».
5. Se conservan: los nombres de producto de Apple, los epígrafes que leen los
   tests (`## Globales`, `## Rejilla`, `## Visor` y `## Comandos` en
   `ayuda.md`; `### Atajos globales`, `### Rejilla`, `### Visor` y
   `### Línea de comandos` en `docs/diseno-ui.md`) y la primera columna de las
   tablas de atajos y de comandos.

**Tests.** Actualizar las aserciones de texto de
`tests/test_presentation.py`, `tests/test_ui_locations.py`,
`tests/test_ui_help.py`, `tests/test_ui_two_phase_startup.py`,
`tests/test_ui_tolerancia.py`, `tests/test_transfer_import.py` y
`tests/test_config_persistence.py`. La aserción «cargando el resto» de
`tests/test_ui_progressive.py` sigue siendo válida. Los 31 «fototeca» de
`tests/` (comentarios, docstrings y nombres locales) pasan a «biblioteca».
Nuevo: `tests/test_media_library_terminology.py`, que lee
ficheros sin Qt y falla si aparece «fototeca» o «fotovideoteca» fuera de
ADR-0000 o si algún fichero de `docs/` lleva ese nombre. Cada fase siguiente
le añade sus identificadores retirados.

**Verificación.** El comando de «fototeca» de § 1 devuelve 0 en `README.md`,
`AGENT.md`, `pyproject.toml`, `docs/diseno-ui.md`, `src/` y `tests/`. En
`docs/` solo quedan las líneas de ADR-0000 y las 68 de los ADR 0001–0011, que
cada fase reescribe en su turno.

### Fase ADR 0001 — Configuración v3

**En el ADR.** El título no cambia («Almacenamiento de la configuración»). La
declaración de la biblioteca pasa a `[[media_library]]` en `version = 3`; se
declara la lectura de v1 y v2 con aviso y la reescritura en el siguiente
guardado. `library.toml` queda como historia (retirado por ADR 0010).

**En el código (`src/foto/storage/config.py`).**

1. `LATEST_CONFIG_VERSION = 3`. Formato:

   ```toml
   version = 3

   [[media_library]]
   name = "principal"
   path = "/ruta/a/biblioteca"
   tier = "fast"
   ```

2. Lector en `load_config`: una entrada `[[media_library]]` por biblioteca,
   con las mismas validaciones que hoy tienen las entradas de `[[library.locations]]`
   (nombre único, ruta expandida y absoluta, `tier` válido).
3. Conversión al leer: v1 (`[library].path`) equivale a una entrada `default`;
   v2 (`[[library.locations]]`) produce una entrada por elemento, conservando
   `name`, `path` y `tier`.
4. Aviso único de formato antiguo. Mecanismo propuesto: `load_config` devuelve
   el texto del aviso en `AppConfig` (`legacy_warning`) y cada binario lo
   muestra una vez (CLI en stderr, sin cambiar el código de salida; UI en la
   barra de estado al arrancar).
5. Un fichero `version = 3` que contenga `[library]` o `[[library.locations]]`
   provoca `ConfigError`.
6. Escritor en `save_config`: siempre escribe v3. El diálogo de primera
   ejecución guarda una única entrada `default`. Si el fichero ya existía en
   v1 o v2, se reescribe el bloque de declaración y se conservan los comentarios
   y el resto de secciones. `_update_library_path` se sustituye por esa
   reescritura.
7. `AppConfig.library_path` desaparece, porque v1 ya se convierte al leer.
   `AppConfig.locations` y `Location` conservan su nombre hasta la fase
   ADR 0010.
8. `scripts/bench_arranque.py` construye un `AppConfig`: se actualiza en esta
   fase.

**Tests.** `tests/test_config_persistence.py`, `tests/test_current_behavior_v1.py`
y la parte de configuración de `tests/test_cli.py`. Los tests de comportamiento
vigente pasan a escribir configuración v3; los de lectura antigua conservan
v1 y v2. Nuevos: conversión de v1, conversión de v2, aviso único, reescritura
en v3 al guardar, rechazo de claves antiguas en un fichero v3 y diálogo de
primera ejecución.

**Documentación viva.** «Configuración» de `AGENT.md`, el pasaje de
configuración del epígrafe de resolución de README y la frase de
`ayuda.md` que cita `[[library.locations]]`.

**Verificación.** `[[library.locations]]` y `[library].path` aparecen en
`src/` solo en el lector de formatos antiguos y en sus mensajes.

### Fase ADR 0010 — Bibliotecas distribuidas

Es la fase que invierte el modelo del ADR: antes había una fototeca repartida
en varias ubicaciones; ahora cada raíz declarada es una biblioteca.

**En el ADR.** Título propuesto: «Bibliotecas distribuidas: una biblioteca por
raíz declarada». § 1 describe la configuración v3. «Ubicación» en el sentido de
raíz pasa a «biblioteca» (decisión N6); «fotovideoteca» desaparece y el soporte
de vídeo queda en la Fase 6 del roadmap. La variable de entorno se menciona sin
nombre y se remite al ADR 0008 (regla 5 de § 2).

**En el código.**

1. **Esquema v8** en `storage/catalog.py`: nuevo `_migrate_to_v8` con
   `ALTER TABLE locations RENAME TO media_libraries`. El mismo paso renombra
   la columna `files.location_id` y el índice (N5). Una sola transacción,
   siguiendo el patrón de `Catalog._migrate`.
2. **Atención:** `_migrate_to_v6` también renombra una tabla `locations`, pero
   es la de apariciones de ficheros de los esquemas v1 a v5, que pasó a llamarse
   `files`. No se toca.
3. SQL que usa la tabla de raíces: `storage/catalog.py`, `core/indexing.py`,
   `storage/sync.py`, `storage/filter_sql.py` y `core/library.py`.
4. Los identificadores de raíz de § 3.2 (N5).
5. **Panel y comando:** `git mv src/foto/ui/locations.py src/foto/ui/libraries.py`;
   el título del panel pasa a «Panel de bibliotecas de medios». El comando
   cambia en el mismo cambio: `Command("libraries", "bibliotecas de medios
   disponibles")` en `ui/commands.py`, su reconocimiento en
   `PhotoWindow._run_command` (`ui/window.py`) y las dos tablas de comandos de
   `ayuda.md` y `docs/diseno-ui.md`.
6. Se conservan `:sort location` y su descripción «ordenar por ubicación».

**Tests.** `tests/test_ui_locations.py`, que pasa a llamarse
`tests/test_ui_libraries.py` (N8); `tests/test_ui_help.py`;
`tests/test_catalog_v6.py`; `tests/test_multi_location.py`, que pasa a
llamarse `tests/test_multi_library.py` (N8); `tests/test_catalog_sync.py`,
`tests/test_ui_tolerancia.py` y `tests/test_ui_two_phase_startup.py`. Nuevo:
migración de un catálogo v7 con varias raíces, ficheros presentes y ausentes;
se comprueban los recuentos antes y después y que `PRAGMA foreign_key_check`
no devuelve filas.

**Documentación viva.** En `AGENT.md`: la viñeta de tolerancia del «Estado
actual», «De la biblioteca» y «Multi-ubicación» de «Indexador y catálogo». En
README: «Tolerancia: qué se ve cuando el USB no está», la tabla de resolución y
las dos menciones al bloque `locations` del resumen `--json` del indexador.
En `docs/diseno-ui.md`: «Panel de ubicaciones», que pasa a «Panel de
bibliotecas», y la fila de comandos. En `ayuda.md`: el epígrafe de ubicaciones.

**Verificación.** `find src -name locations.py` no devuelve nada;
`grep -rn ':locations' README.md AGENT.md docs src/foto` devuelve 0;
`tests/test_ui_documented_features.py` en verde.

### Fase ADR 0008 — Resolución de rutas

**En el ADR.** Título propuesto: «Resolución de rutas: configuración,
biblioteca y metainformación». El nombre del fichero no cambia. «Cadena 2 —
Fototeca» pasa a «Cadena 2 — Biblioteca». `--library` deja de describirse como
opción vigente. La enmienda queda registrada con fecha: este ADR decidía que
definir `FOTO_LIBRARY` era un error; ahora se lee como valor heredado con aviso.

**En el código (`src/foto/storage/resolver.py`).**

1. `ENVIRONMENT_MEDIA_LIBRARY = "FOTO_MEDIA_LIBRARY"` y
   `LEGACY_ENVIRONMENT_LIBRARY = "FOTO_LIBRARY"`. Si están definidas las dos,
   manda la nueva y se avisa de que se ignora la antigua; si solo lo está la
   antigua, se lee con aviso. Se propone que la variable nueva declare una única
   biblioteca, como hacía `FOTO_LIBRARY` antes del ADR 0010; el prompt de la
   fase lo confirma antes de escribir código.
2. `library_path` pasa a `media_library_path` (70 apariciones).
3. `LibraryError` pasa a `MediaLibraryError`; también donde se lanza y se
   captura: `core/errors.py`, `core/scanner.py` e `indexer/cli.py`.
4. `storage/library.py` pasa a `storage/media_library.py` (N4).

**Tests.** `tests/test_library_resolution.py`, `tests/test_metadata_resolution.py`,
`tests/test_library_path_cache.py`, `tests/test_ui_arguments.py` y los tests de
`FOTO_LIBRARY` de `tests/test_cli.py`, que hoy esperan un error y pasan a
esperar lectura con aviso. Los que llevan `library` en el nombre pasan a
`tests/test_media_library_resolution.py` y `tests/test_media_library_path_cache.py`
(N8).

**Documentación viva.** El párrafo de precedencia de «Configuración» en
`AGENT.md` y la tabla de resolución de README.

### Fase ADR 0002 — Indexado de la biblioteca

**En el ADR.** Título propuesto: «Indexado de la biblioteca». § 2 («Tabla de
fotos y tabla de ubicaciones») describe el esquema original; se reescribe con
los nombres vigentes y se indica que su tabla `locations` es la que desde v6 se
llama `files` (H7).

**En el código.**

1. **Esquema v9:** `_migrate_to_v9` con `ALTER TABLE photos RENAME TO media` y
   `ALTER TABLE files RENAME COLUMN photo_hash TO media_hash`. Los índices
   cambian de nombre en la misma transacción (`files_media_hash_idx`,
   `media_apple_uuid_idx`).
2. Todo el SQL que nombra la tabla de ítems, repartido entre
   `storage/catalog.py`, `core/indexing.py`, `core/library.py`, `transfer/` y
   la UI. Las claves foráneas `REFERENCES photos(hash)` deben apuntar a
   `media(hash)` después de la migración: se comprueba con
   `PRAGMA foreign_key_check`.
3. `photo_hash` pasa a `media_hash` en Python (415 apariciones, con
   `validate_photo_hash` incluido).
4. `LibraryScanner` pasa a `MediaLibraryScanner`.
5. Resumen de `core/indexing.py`: `media_total`, `duplicate_media`,
   `pruned_media`; la clave JSON `"photos"` pasa a ser `"media"`.
6. La caché de miniaturas no cambia de nombre de fichero: su clave es el valor
   del hash, el tamaño y la versión de caché, no el nombre de la columna.
7. El DDL histórico y `_migrate_to_v2` a `_migrate_to_v7` de
   `storage/catalog.py` no se tocan.

**Tests.** Los 43 ficheros con `photo_hash`, entre ellos `tests/test_tags.py`,
`tests/test_catalog_system_tag_filter.py`, `tests/test_catalog.py`,
`tests/test_transfer_import.py` y `tests/test_ui_two_phase_startup.py`.
Nuevo: migración de un catálogo v8 con hashes, ficheros y la columna de Apple.

**Documentación viva.** En `AGENT.md`: las menciones al esquema y a la tabla
de ítems de «Estado actual» e «Identidad» de «Indexador y catálogo». README no
nombra las claves del resumen JSON, así que no cambia en esta fase.

### Fase ADR 0006 — Etiquetas

**En el ADR.** § 3 pasa a describir `tags` y `media_tags`. La historia de las
migraciones v4 y v5 y sus nombres de la época quedan en una entrada fechada de
«Alternativas descartadas» (N2).

**En el código.**

1. **Esquema v10:** `_migrate_to_v10` con `ALTER TABLE photo_tags RENAME TO
   media_tags`. Los tres índices se recrean con nombre nuevo en la misma
   transacción (`media_tags_assign_unique_idx`, `media_tags_media_hash_idx`,
   `media_tags_tag_idx`).
2. SQL de asignaciones: `storage/tags.py`, `storage/filter_sql.py`,
   `transfer/` y `storage/apple_photos.py`.
3. `PhotoTag` pasa a `MediaTag` en `ui/models.py`.

**Tests.** `tests/test_tags.py`, `tests/test_catalog.py`,
`tests/test_ui_tag_regions.py`, `tests/test_apple_import.py` y
`tests/test_ui_tags.py`. Nuevo: migración de un catálogo v9 que conserva todas
las asignaciones, incluidas las rechazadas y las regiones.

**Documentación viva.** Las dos menciones a `photo_tags` de `AGENT.md` y la de
README.

### Fase ADR 0007 — Exportar e importar

**En el ADR.** § 3 pasa a «Formato de los ficheros (v2)» y declara la lectura
de v1. Los ejemplos JSON usan `media` y `"counts": {"media": …}`. § 8
(migración v5) queda como entrada fechada en «Alternativas descartadas», con
sus nombres históricos (N2).

**En el código (`src/foto/transfer/`).**

1. `FORMAT_VERSION = 2`. El exportador escribe `media` y `media_hash`.
2. El importador acepta v1 (`photo`, `photo_hash`) y v2.
3. `export_library` pasa a `export_media_library` (N4).

**Tests.** `tests/test_transfer_export.py` y `tests/test_transfer_import.py`.
Nuevo: un fichero v1 se importa igual que antes y la exportación escribe v2.

**Documentación viva.** Sin cambios previsos: README y `AGENT.md` describen la
exportación sin nombrar campos del JSON.

### Fase ADR 0009 — Indexado de la biblioteca de Apple Photos

**En el ADR.** Título propuesto: «Indexado de la biblioteca de Apple Photos».
Las dos «fotovideoteca» pasan a «biblioteca (media library)». § 9 cita
`media.apple_uuid`. `Photos Library.photoslibrary`, `Photos.sqlite` y
`originals/` se conservan.

**En el código.** Ningún cambio previsto: los identificadores de esta fase
pertenecen a ADR 0002 (la tabla de ítems) y los docstrings cambiaron en la fase
ADR 0000. Se comprueba que los nombres de producto de la lista de congelados no
se han modificado.

**Tests.** Ninguno nuevo.

### Fase ADR 0003 — El visor consume el índice

**En el ADR.** Las 13 menciones a `photos` pasan a `media`. Sus menciones a
`locations` corresponden a la tabla de apariciones que hoy se llama `files`
(H7). `foto.core.library.load_from_catalog` pasa a
`foto.core.media_library.load_from_catalog`. «Mostrar la galería» pasa a
«mostrar la biblioteca».

**En el código.**

1. `git mv src/foto/core/library.py src/foto/core/media_library.py`.
2. `CatalogPhoto` pasa a `CatalogMedia`.
3. `ui/models.py`: `Photo` pasa a `MediaItem`.
4. `ui/canvas.py`: `PhotoCanvas` y `PhotoViewer` pasan a `MediaCanvas` y
   `MediaViewer`. `ui/grid.py`: `PhotoGrid` pasa a `MediaGrid`. `ui/window.py`:
   `PhotoWindow` pasa a `MediaWindow`.
5. `tests/ui_factories.py`: `make_photo` pasa a `make_media_item`.
6. Se conservan, por decisión N7, los identificadores con `photo` que no están
   en la tabla (`window.photos`, `set_photos`, `load_photos`, `PhotoMetadata`,
   `PHOTO_ROLE`, las funciones SQL `photo_*`).

**Tests.** Todos los de UI, porque importan `PhotoWindow` o `Photo`;
`tests/test_presentation.py` tiene las 40 líneas con identificadores.
`tests/test_library_taken_format.py` pasa a llamarse
`tests/test_media_library_taken_format.py` (N8), porque ejercita el módulo que
se renombra.

**Documentación viva.** «Estado actual» de `AGENT.md` (el modelo de UI y sus
clases) y la mención a `PhotoGrid` de `docs/diseno-ui.md`.

### Fase ADR 0004 — Caché de miniaturas

**En el ADR.** Las rutas pasan a `<biblioteca>/.foto/thumbs/` y la referencia a
`photos.hash` pasa a `media.hash`. «Abrir la fototeca» pasa a «abrir la
biblioteca».

**En el código.** Ninguno previsto: `ui/thumbnails.py` y `core/thumbnails.py`
usan los nombres nuevos desde la fase ADR 0002. Se comprueba que los ficheros
de caché existentes se siguen encontrando.

**Tests.** `tests/test_thumbnails.py` y `tests/test_library_path_cache.py` en
verde, sin cambios.

### Fase ADR 0005 — Fases del indexador y geocodificación

**En el ADR.** Las tres menciones a `photos` pasan a `media` (`place_status` y
las columnas de lugar).

**En el código.** Ninguno previsto: la fase `geocode` de `core/indexing.py`
usó los nombres nuevos desde la fase ADR 0002.

**Tests.** `tests/test_geocoding_indexing.py` en verde, sin cambios.

### Fase ADR 0011 — Arranque progresivo

**En el ADR.** La referencia a `core/library.py` pasa a `core/media_library.py`
y `LibraryLoadCancelled` pasa a `MediaLibraryLoadCancelled`.

**En el código.**

1. Nombres de la carga en `ui/app.py` y `core/media_library.py`, según la fila
   de la carga progresiva de § 3.2: `load_media_library_phases`,
   `MediaLibraryFirstPhase`, `MediaLibraryLoadPhases`, `MediaLibraryLoadWorker`,
   `MediaLibraryLoadCancelled`, `set_media_library`,
   `set_media_library_loading`, `media_library_complete`.
2. `scripts/bench_arranque.py`: variables de la familia `media_library_*` e
   imports. Se ejecuta una vez para comprobar que termina con código de salida
   0; no hay umbral de rendimiento en este plan.

**Tests.** `tests/test_ui_progressive.py`, `tests/test_ui_two_phase_startup.py`
y `tests/test_ui_worker_preparation.py`.

**Documentación viva.** La viñeta del arranque progresivo de «Estado actual»
en `AGENT.md`.

### Cierre — Verificación final

No corresponde a un ADR. Recoge los extremos que ninguna fase cubre sola.

1. `tests/test_media_library_terminology.py` queda completo: término
   prohibido, nombres de fichero de `docs/` e identificadores retirados de
   todas las fases.
2. Ejecutar los comandos de § 5 y registrar las cifras antes y después.
3. Leer README, `AGENT.md`, `docs/diseno-ui.md` y `ayuda.md` completos: glosa de
   primera mención, «ubicación» solo en sentido geográfico y ningún
   identificador que no exista en el código.
4. Actualizar «Pendientes» de ADR-0000 y rellenar el reporte.

---

## 4. Impacto estimado e hipótesis a medir

| Métrica | Hoy (medido) | Tras la fase ADR 0000 | Al cerrar | Naturaleza |
| --- | ---: | ---: | ---: | --- |
| «fototeca» o «fotovideoteca» en README, `AGENT.md`, `pyproject.toml`, `docs/diseno-ui.md`, `src/` y `tests/` | 115 líneas | 0 | 0 | Medida / objetivo |
| «fototeca» o «fotovideoteca» en los ADR 0001–0011 | 68 líneas | 68 | 0 | Medida / objetivo |
| Identificadores con `library` fuera de las excepciones | 319 apariciones de la palabra y 65 identificadores más | Sin cambio | 0 | Medida / objetivo |
| Identificadores con `location` que nombran raíces | Unas 1300 apariciones | Sin cambio | 0 (N5) | Estimación a completar con `grep` |
| Versiones de configuración, esquema y formato | 2 / 7 / 1 | 2 / 7 / 1 | 3 / 10 / 2 (N1) | Diseño |
| Tests | 1321 (registrado el 2026-12-03) | 1321 más el test de regresión | 1321 más los tests de migración | Registro / propuesta |
| ADR reescritos con su situación anterior en «Alternativas descartadas» | 0 de 11 | 0 de 11 | 11 de 11 | Objetivo |

**Protocolo de medición:** ejecutar los comandos de § 1 antes de la primera
fase, al cerrar cada fase y al cerrar el plan; anotar el recuento por grupo. La
suite se ejecuta con `QT_QPA_PLATFORM=offscreen` y, si aparece el segfault
intermitente conocido, con el recolector de basura desactivado, como documenta
`prompts/indicador-actividad-ui.md` § 10.

| Hipótesis | Cómo medir | Criterio para aceptarla |
| --- | --- | --- |
| Cada fase deja un árbol coherente | Suite y `ruff` al cerrar cada fase | En verde en las doce |
| Documentación y comandos coinciden en todo momento | `tests/test_ui_documented_features.py` tras cada fase | En verde; el único comando que cambia es `:locations`, en la fase ADR 0010 |
| La cadena de migraciones no pierde datos | Tests de cada paso y un catálogo v7 migrado hasta el final | Etiquetas, favoritos, lugares y estados `present` y `missing` idénticos |
| SQLite actualiza las claves foráneas al renombrar | `PRAGMA foreign_key_check` en el test de la fase ADR 0010 | Sin filas; si falla, la migración recrea las tablas afectadas |
| El dueño con configuración v1, v2 o `FOTO_LIBRARY` sigue abriendo | Tests de lectura antigua | Aviso único y valores convertidos |
| La caché de miniaturas sigue siendo válida | `tests/test_thumbnails.py` y una ejecución manual | Los ficheros existentes se reutilizan |

---

## 5. Criterios de aceptación

1. **Término prohibido.** Este comando devuelve 0 líneas:
   `grep -rniE 'fototeca|fotovideoteca' --exclude-dir=__pycache__ --exclude='0000-terminologia.md' README.md AGENT.md pyproject.toml docs src tests`.
   Además, `find docs -iname '*fototeca*'` no devuelve ningún fichero.
2. **Identificadores con `library`.** Ninguno fuera de estas excepciones:
   ADR-0000; el DDL histórico y las migraciones `_migrate_to_v2` a
   `_migrate_to_v7` de `storage/catalog.py`; los lectores de formatos antiguos
   (v1 y v2 en `storage/config.py`, `FOTO_LIBRARY` en `storage/resolver.py`,
   formato v1 en `transfer/`); los nombres de producto de Apple; las entradas
   fechadas de «Alternativas descartadas» de los ADR. El test de regresión es la
   definición operativa de esta lista.
3. **Versiones.** Configuración `version = 3` con `[[media_library]]` y lectura
   de v1 y v2 con aviso; `FOTO_MEDIA_LIBRARY` con lectura heredada de
   `FOTO_LIBRARY`; formato de export/import v2 con lectura de v1; esquema
   migrado in situ desde v7 hasta la versión final (v10), con un paso por ADR
   (N1). `--library` sigue sin existir.
4. **Contrato de comandos.** `COMMANDS`, `ayuda.md` y `docs/diseno-ui.md`
   coinciden en los dos sentidos; `:libraries` se describe como «bibliotecas de
   medios disponibles»; `:sort location` y el resto de atajos no cambian.
5. **Por fase.** El ADR queda reescrito y su situación anterior registrada en
   «Alternativas descartadas» con fecha; conserva número, estado y fecha
   originales; suite completa y `ruff` en verde.
6. **Sin efectos colaterales.** Ningún ADR 0012, ninguna dependencia nueva,
   ningún commit ni push, ningún original modificado.
7. **`prompts/`.** Solo se añaden los prompts de ejecución de este plan. El
   informe anterior y los informes históricos conservan su texto.

---

## 6. Decisiones cerradas y abiertas

### Heredadas y cerradas

D1–D15 del informe anterior se aplican sin cambios: término canónico
`biblioteca` / `media library`, alcance del renombrado, idioma de la prosa,
ADRs históricos en `prompts/`, nombre del fichero ADR 0010, nombres de Apple
intactos, regla «foto / vídeo / medio», ADR-0000 como registro, fixtures
`tmp_path / "biblioteca"`, glosa de primera mención, nombres accesibles,
contadores del resumen y comando `:libraries`.

D16 (lectura antigua con aviso, migración in situ, formato v2 con lectura de
v1) se mantiene en su sustancia. Solo cambia la cifra de la versión final del
esquema, que depende de N1.

### Cerradas el 2026-12-05

| # | Decisión | Elección | Alternativa descartada |
| --- | --- | --- | --- |
| N1 | Pasos de migración del esquema | Uno por ADR que lo toque: v8 (ADR 0010), v9 (ADR 0002) y v10 (ADR 0006). Es el patrón del repositorio; la versión final es 10 y ADR-0000 § 5 se actualiza en la fase ADR 0000 | Una sola migración de v7 a v8 en la fase ADR 0002 |
| N2 | Forma de la enmienda de cada ADR | Reescritura completa del cuerpo con el vocabulario y el modelo vigentes; la situación anterior queda registrada como entrada fechada en «Alternativas descartadas», con el motivo y la referencia a ADR-0000. Número, estado y fecha se conservan | Reescritura parcial con entrada en «Enmiendas»; conservar el texto original y añadir solo una sección de enmienda |
| N3 | Test de regresión terminológico | Nace en la fase ADR 0000 y cada fase lo amplía con sus identificadores retirados | Crearlo solo en el cierre |
| N4 | Identificadores con `library` fuera de la tabla de ADR-0000 | Se renombran con la regla de familia `media_library` (§ 3.2), para poder cumplir el criterio 2 | Dejarlos |
| N5 | Identificadores con `location` que nombran raíces | Se renombran en la fase ADR 0010 (§ 3.2), incluida la columna `files.location_id`; el sentido geográfico se conserva | Dejarlos |
| N6 | «Ubicación» en la prosa | «Biblioteca» cuando nombra una raíz; «ubicación» solo en el sentido geográfico. Los títulos siguen la regla (ADR 0008 «Resolución de rutas…», ADR 0010 «Bibliotecas distribuidas…») | Cambiar solo la forma prohibida |
| N7 | Identificadores con `photo` fuera de la tabla | No se renombran ahora: hoy todos los ítems son fotos. Se revisan con el soporte de vídeo de la Fase 6 del roadmap | Renombrar toda la familia `photo` |
| N8 | Ficheros de test con identificadores renombrados | Se renombran con él: `test_ui_libraries.py`, `test_multi_library.py`, `test_media_library_resolution.py`, `test_media_library_path_cache.py` y `test_media_library_taken_format.py`. Se conservan `test_apple_library.py` (producto de Apple) y `test_ui_load_photos.py` (`load_photos`, por N7) | Conservar los nombres |

### Abiertas

Ninguna. Los detalles de implementación que queden (el mecanismo del aviso de
formato antiguo de la fase ADR 0001, la lista completa de auxiliares de tests
que se renombran y el texto de cada entrada de «Alternativas descartadas») los
fija el prompt de cada fase.

---

## 7. Riesgos y mitigaciones

| Riesgo | Mitigación | Cómo se verifica |
| --- | --- | --- |
| Documentación por delante del código | Regla 4 de § 2: cada fase actualiza solo los pasajes de su tema | El test de regresión y la lectura de cierre |
| Romper el contrato comandos ↔ documentación | `:libraries` cambia en código y en los dos documentos dentro de la fase ADR 0010 | `tests/test_ui_documented_features.py` |
| Confundir las dos tablas que se llamaron `locations` | La nueva migración solo actúa sobre catálogos v7; `_migrate_to_v6` no se toca (H7) | Test de migración de la fase ADR 0010 |
| Que SQLite no actualice las claves foráneas al renombrar | Probarlo en la primera migración; si falla, recrear las tablas afectadas en la misma transacción | `PRAGMA foreign_key_check` vacío |
| Perder etiquetas, favoritos o lugares al migrar | Migración in situ, en una transacción, sin reconstruir el catálogo | Recuentos antes y después en cada paso |
| Un ADR quede describiendo un nombre viejo mientras llega la fase de otro | Regla 5 de § 2: remitir sin detalle; orden de la tabla de § 0 | Revisión del cierre |
| Renombrado a medias dentro de una fase | La fase no se cierra hasta que su `grep` devuelve 0 | Comando de verificación de la fase |
| El dueño tenga configuración v1, v2 o `FOTO_LIBRARY` | Lectura heredada con aviso | Tests de lectura antigua |
| Falsos positivos de `grep` por `.pyc` antiguos | Excluir `__pycache__` en todos los comandos | Comandos de § 1 y § 5 |
| Segfault intermitente de la suite | Repetir con la plataforma `offscreen` y el recolector de basura desactivado | Código de salida registrado |
| Se cree un ADR 0012 por costumbre | Solo se enmiendan los ADR existentes | `ls docs/adr/` |
| La Fase A sin commit se mezcle con los cambios de este plan en una revisión | Confirmar la Fase A antes de empezar, o revisar `git diff` por ficheros | `git status --short` antes de cada fase |

---

## 8. Orden de ejecución recomendado

1. **Fase ADR 0000**, prompt `prompts/ejecutar-media-library-adr-0000.md`.
   Retira el término prohibido de toda la documentación que no es un ADR, del
   código y de los tests, y crea el test de regresión.
2. **Fases ADR 0001 y ADR 0010**, en ese orden: la configuración v3 y, a
   continuación, el ADR que describe el modelo de varias bibliotecas. Van
   juntas para que el ADR 0010 no quede describiendo la configuración antigua.
3. **Fases ADR 0008, 0002, 0006 y 0007**: resolución, indexado, etiquetas y
   exportación. Las tres últimas estrenan un paso de migración o una versión de
   formato.
4. **Fases ADR 0009, 0004 y 0005**: solo texto del ADR. Se ejecutan seguidas.
5. **Fases ADR 0003 y 0011**: el visor y su arranque. Van al final porque sus
   identificadores se usan en todos los tests de UI.
6. **Cierre**, prompt `prompts/ejecutar-media-library-cierre.md`.

Los prompts de los pasos 1 a 5 se llaman
`prompts/ejecutar-media-library-adr-NNNN.md`, con el número del ADR. Sin
commits ni pushes.

**Qué no refactorizar ahora:** traducir los ADR, crear un ADR 0012, renombrar
`.foto/`, `FOTO_CONFIG`, `FOTO_METADATA` ni los nombres de Apple, cambiar
`:sort location` u otro comando que no sea `:locations`, reescribir los
informes históricos de `prompts/`, renombrar los fixtures
`tmp_path / "biblioteca"`, ampliar el renombrado a la familia `photo` (N7) ni
añadir soporte de vídeo.

---

## 9. Entregable

Este fichero queda como registro de la investigación y del plan por ADR. Las
decisiones D1–D16 siguen en `media-library-terminologia.md`, que no se modifica.
El cambio se ejecuta **únicamente** mediante los prompts de ejecución que lo
citan por sección. Este informe no se convierte en registro de tareas
ejecutadas: cada prompt lleva su propio seguimiento.
