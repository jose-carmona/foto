# Prompt — Ejecutar fases ADR 0009, 0004 y 0005: Apple Photos, caché de miniaturas y fases del indexador

> Prompt autocontenido y ejecutable por un agente. Cubre **solo** las tres
> fases **ADR 0009, ADR 0004 y ADR 0005** del plan por ADR
> [`media-library-terminologia-por-adr.md`](media-library-terminologia-por-adr.md)
> (§§ 0 —filas 8, 10 y 11 de la tabla de fases—, 2 «Reglas del plan», 3.0,
> 3.1/3.2 —que **no tienen filas para estas fases**—, «Fase ADR 0009», «Fase
> ADR 0004», «Fase ADR 0005», 4, 5, 6, 7 y 8, paso 4), en ese orden y dentro
> de este único fichero. El § 8 del plan dice «se ejecutan seguidas» y las
> tres fases son de solo texto del ADR; se agrupan por la misma decisión del
> 2026-12-06 que agrupó ADR 0008+0002+0006+0007 en
> [`ejecutar-media-library-adr-0008-0002-0006-0007.md`](ejecutar-media-library-adr-0008-0002-0006-0007.md).
> Parte de que las decisiones **D1–D16** están cerradas (§ 6 de
> [`media-library-terminologia.md`](media-library-terminologia.md)), de que
> **N1–N8** están cerradas (§ 6 del plan por ADR) y de que **las siete fases
> anteriores ya están aplicadas** (commit `22fcb8b`, 2026-12-06):
>
> - ADR 0000 (§ 6 de [`ejecutar-media-library-adr-0000.md`](ejecutar-media-library-adr-0000.md)):
>   término prohibido a 0 fuera de `docs/adr/`, test de regresión
>   terminológico con `RETIRED_IDENTIFIERS`/`RETIRED_PATTERNS`.
> - ADR 0001 (§ 6 de [`ejecutar-media-library-adr-0001.md`](ejecutar-media-library-adr-0001.md)):
>   configuración **v3** con `[[media_library]]`, lectura heredada de v1/v2
>   con `legacy_warning`.
> - ADR 0010 (§ 6 de [`ejecutar-media-library-adr-0010.md`](ejecutar-media-library-adr-0010.md)):
>   esquema **v8** (`media_libraries`, `files.media_library_id`),
>   `ui/libraries.py`, `:libraries` en `COMMANDS`, ayuda y `docs/diseno-ui.md`.
> - ADR 0008, 0002, 0006 y 0007 (§ 6 de
>   [`ejecutar-media-library-adr-0008-0002-0006-0007.md`](ejecutar-media-library-adr-0008-0002-0006-0007.md)):
>   `FOTO_MEDIA_LIBRARY` con lectura heredada, `media_library_path`,
>   `MediaLibraryError`, esquema **v9** (`media`, `media_hash`) y **v10**
>   (`media_tags`), contadores `media_total`/`duplicate_media`/`pruned_media`,
>   formato de export/import **v2** con lectura de v1 y
>   `export_media_library`. Último estado verde registrado: **1358 passed**,
>   `uv run ruff check .` limpio.
>
> Si tu árbol no cumple eso, para y repórtalo. **No reescribas esos
> contratos: este prompt los consume y los extiende.**
>
> **Seguimiento.** Este fichero es el registro de tareas. Al terminar cada
> una: márcala `[x]` con la fecha y, si hubo desviaciones del enunciado,
> añade debajo una línea `> Nota (fecha): …`. No reordenes ni borres tareas;
> si aparece una pendiente nueva, añádela al final con el mismo formato. Una
> tarea solo está cerrada con sus tests en verde y con `uv run pytest` +
> `uv run ruff check .` completos. **No hagas `git commit` ni `git push`:**
> los cambios quedan en el árbol a la espera de confirmación. En este prompt
> no hay `git mv`: ningún fichero cambia de nombre.

## Resumen de estado

| Tarea | Alcance | Estado |
| --- | --- | --- |
| S1 | Fase ADR 0009: ADR reescrito (título, vocabulario, historia fechada) | Hecha (2026-12-06) |
| S2 | Fase ADR 0009: verificación de código (nombres congelados, sin cambios) | Hecha (2026-12-06) |
| S3 | Fase ADR 0004: ADR reescrito + verificación de la caché | Hecha (2026-12-06) |
| S4 | Fase ADR 0005: ADR reescrito + verificación del pipeline | Hecha (2026-12-06) |
| S5 | Documentación viva: `files.location_id` caducado en `AGENT.md` | Hecha (2026-12-06) |
| S6 | Vigilancia (N3): el test de terminología vigila los ADR ya reescritos | Hecha (2026-12-06) |
| S7 | Verificación global, bench y reporte | Hecha (2026-12-06) |

---

## 0. Misión

Estado medido en el árbol `22fcb8b` (2026-12-06, limpio) con
`grep -niE 'fototeca|fotovideoteca'` y `grep -nE '\b(photos|photo_tags|LibraryScanner|LibraryError|duplicate_photos)\b'`
sobre los tres ADR:

| Elemento | Valor medido | Dónde ocurre hoy |
| --- | ---: | --- |
| «fototeca\|fotovideoteca» en los tres ADR | 13 líneas | 0009: 10 (2 son «fotovideoteca», L49 y L141); 0004: 3 (L23, L30, L91); 0005: 0 |
| Título de ADR 0009 | «Indexado de la fototeca de Apple Photos» | L1 |
| `<fototeca>/.foto` en los tres ADR | 4 líneas | 0009 L104 y L111; 0004 L23 y L30 |
| Menciones a la tabla/columna históricas en ADR 0009 | 9 líneas | `duplicate_photos` L39, `LibraryScanner.complete` L43, `photo_tags` L54 y L200, `LibraryError` L106, `photos.apple_uuid` L195 y L439, `photos(hash)` L197, «una columna más en `photos`» L283 |
| `photos.hash` en ADR 0004 | 1 línea | L46 (§ 2 «Hash del contenido») |
| Menciones a `photos` en ADR 0005 | 3 líneas | L110 (`place_status` vive en `photos`), L138 y L140 (bumps históricos v2/v3) |
| `photos.db` en ADR 0009 | 2 líneas | L349 y L370: fichero sobrante de iPhoto, **nombre de producto, no se toca** |
| «ubicación» en sentido de aparición | 3 líneas | 0009 L202 («se tocan ubicaciones `status='present'`»); 0005 L52 y L95 |
| `files.location_id` en documentación viva | 1 línea | `AGENT.md` L38 (caducado: la v8 la renombró `files.media_library_id`) |
| Exclusión de `docs/adr` en el test de terminología | directorio completo | `tests/test_media_library_terminology.py` (`EXCLUDED_DIRECTORIES = ("docs/adr",)`) |
| «fototeca» restante en `docs/adr/` | 5 + 2 + 3 + 10 | ADR-0000 (5 legítimas), ADR 0003 (2, fase siguiente), 0004, 0009 |
| `SCHEMA_VERSION` | 10 | `src/foto/storage/catalog.py` L57 |
| Tests recogidos | 1358 | `uv run pytest -o addopts='' -q --co` |

**Objetivo de este prompt:** ejecutar en orden las tres fases, cada una
dejando el árbol coherente y la suite en verde antes de la siguiente:

1. **ADR 0009** — título «Indexado de la biblioteca de Apple Photos»; las dos
   «fotovideoteca» y las 8 «fototeca» restantes pasan a «biblioteca (media
   library)»; § 9 cita `media.apple_uuid` y `media(hash)`; los nombres de
   producto de Apple intactos. **Ningún cambio de código previsto.**
2. **ADR 0004** — las rutas pasan a `<biblioteca>/.foto/thumbs/` y la
   referencia a `photos.hash` pasa a `media.hash`; «abrir la biblioteca».
   **Ningún cambio de código previsto:** los ficheros de caché no cambian de
   nombre (su clave es hash + tamaño + versión, no el nombre de la columna).
3. **ADR 0005** — las tres menciones a `photos` pasan a `media` (`place_status`
   y las columnas de lugar). **Ningún cambio de código previsto:** la fase
   `geocode` de `core/indexing.py` usa los nombres vigentes desde la fase ADR
   0002.

Sin cambiar el comportamiento visible ni una sola línea de `src/` y `tests/`
de producción: las tres fases solo reescriben ADR y verifican que el código ya
dice lo mismo que el ADR reescrito.

**Cifras de partida para comparar:** no hay bench de rendimiento por fase;
`scripts/bench_arranque.py` se ejecuta una vez al cerrar (S7, código de salida
0, sin umbral). Antes de empezar, registra el número real de tests con
`uv run pytest -o addopts='' -q` y compáralo contra el último estado verde
registrado (§ 6 de
[`ejecutar-media-library-adr-0008-0002-0006-0007.md`](ejecutar-media-library-adr-0008-0002-0006-0007.md),
**1358 passed**), no contra las cifras citadas aquí si tu árbol difiere.

> **Tres precisiones del plan que este prompt fija (medidas sobre `22fcb8b`):**
>
> 1. **«Ubicación» en sentido de aparición.** El plan (§ «Fase ADR 0005»)
>    solo lista las tres menciones a `photos`; la prosa de ADR 0005 L52 y L95
>    y la de ADR 0009 L202 llaman «ubicaciones» a las apariciones de ficheros
>    (filas de `files`), no a raíces declaradas. Por N6 y por la prosa ya
>    vigente («apariciones» en el ADR 0002 reescrito), pasan a «apariciones».
> 2. **El término prohibido no reaparece ni en la historia.** ADR 0009 L440
>    («fototeca distribuida en varias ubicaciones») vive en la «Nota de
>    corrección (2026-11-18)». En la reescritura esa entrada fechada conserva
>    los nombres de su época (`photos.apple_uuid`) pero describe el título
>    antiguo del ADR 0010 **sin** el término prohibido.
> 3. **El test de terminología se estrecha aquí.** El plan deja el test sin
>    cambios en estas fases (no se retira ningún identificador de código),
>    pero tras reescribir los tres ADR solo quedan en `docs/adr/` las
>    5 líneas legítimas de ADR-0000 y las 2 de ADR 0003 (fase siguiente): la
>    exclusión del vigilado puede pasar de directorio completo a esos dos
>    ficheros (S6), y así el test vigila los diez ADR ya reescritos.

---

## 1. Lectura obligatoria antes de tocar código

1. `AGENT.md` — reglas no negociables: originales intactos, sin Qt en
   `core/`/`storage/`, sin `git commit`/`push` sin permiso, sin dependencias
   nuevas, identificadores en inglés, textos y docstrings en español.
2. `README.md` — alcance y arquitectura; en particular la lista de ADR
   (L219–240, con las descripciones de `0004`, `0005` y `0009` ya coherentes),
   el epígrafe «Biblioteca de Apple Photos» (L389) y la mención a la cadena de
   Apple (L347–349).
3. `prompts/media-library-terminologia-por-adr.md` — **el contrato de este
   plan**: §§ 0 (tabla de fases), 2 (reglas 1–5), 3.0 (reglas comunes),
   «Fase ADR 0009», «Fase ADR 0004», «Fase ADR 0005», 4 (impacto), 5
   (criterios), 6 (N2, N3, N6, N7), 7 (riesgos) y 8 (paso 4). No lo edites.
4. `prompts/ejecutar-media-library-adr-0000.md`,
   `ejecutar-media-library-adr-0001.md`,
   `ejecutar-media-library-adr-0010.md` y
   `ejecutar-media-library-adr-0008-0002-0006-0007.md` — § 6 de cada uno: el
   estado que dejan (test de regresión, config v3, esquema v10, formato v2).
   No los edites.
5. `docs/adr/0000-terminologia.md` — § 4 (tabla de renombrado) y § 5 (cadena
   de migraciones v1 → v10, un paso por ADR). **No se edita** en este prompt.
6. Los tres ADR que se reescriben (los encabezados y líneas son una foto;
   localiza siempre por encabezado):
   - `docs/adr/0009-indexado-apple-photos.md` (471 líneas, 10 «fototeca»):
     título L1, `## Contexto` L24, `## Decisión` L62, «### 1» L69, «### 2»
     L92, «### 3» L115, «### 5» L134, «### 7» L154, «### 9» L187, «### 13»
     L237, `## Consecuencias` L253, `## Alternativas descartadas` L289,
     `## Decisiones pendientes y riesgos` L307, Apéndice A L342, «Nota de
     corrección (2026-11-18)» L435, «Nota de implementación (2026-11-22, paso
     3)» L449.
   - `docs/adr/0004-cache-de-miniaturas.md` (108 líneas, 3 «fototeca»):
     bloque de ruta L22–24, `## Decisión` L26, «### 1» L28, «### 2» L38,
     «### 3» L57, «### 4» L73, `## Alternativas descartadas` L82,
     `## Consecuencias` L95.
   - `docs/adr/0005-fases-y-geocodificacion.md` (273 líneas, 0 «fototeca»):
     `## Contexto` L14, `## Decisión` L34, «### 1» L46, «### 3» L92, «### 4»
     L118, «### 8» L195, `## Consecuencias` L217, `## Alternativas
     descartadas` L244, `## Decisiones pendientes y riesgos` L258.
7. Un ADR ya reescrito como **patrón de forma**: `docs/adr/0002-indexado.md`
   (bloque «Vocabulario» con glosa, § 2 con la nota de nombre histórico y la
   entrada fechada «### Situación anterior (2026-12-06)» bajo «Alternativas
   descartadas»). El mismo patrón aplicaron las fases ADR 0008, 0006, 0007,
   0010 y 0001.
8. Código real, solo para **verificar** (no se modifica en este prompt;
   localiza por nombre de función/constante):
   - `src/foto/storage/catalog.py`: `SCHEMA_VERSION` (L57),
     `APPLE_UUID_COLUMN_V7` (L446), `_migrate_to_v7` (~L830, histórico con
     `photos.apple_uuid` y `photos_apple_uuid_idx`), `_migrate_to_v9` (suelta
     y recrea el índice como `media_apple_uuid_idx`, ~L874–894),
     `set_apple_uuid` (~L1497), columnas de lugar y `place_status` (~L253).
   - `src/foto/core/indexing.py`: `INDEXING_PHASES` (L65,
     `("scan", "geocode", "apple-import")`), `duplicate_media` (L146) y la
     fase `apple-import`.
   - `src/foto/core/scanner.py`: `MediaLibraryScanner` (L131) e
     `is_apple_photos_library` (L30).
   - `src/foto/core/errors.py`: `MediaLibraryError` (L14).
   - `src/foto/core/thumbnails.py`: `CACHE_VERSION` (L9) y `cache_filename`;
     `src/foto/ui/thumbnails.py`: el consumo de esa clave (L15, L93).
   - `src/foto/storage/apple_photos.py`: `ApplePhotosLibrary` (L105).
   - `src/foto/storage/config.py`: `APPLE_PHOTOS_SECTION` (L62) y
     `_validate_apple_photos_section` (~L448).
   - `AGENT.md` L38: la línea caducada con `files.location_id`.
9. Tests de referencia (deben quedar en verde **sin editarlos**):
   `tests/test_media_library_terminology.py` (sí se edita, en S6),
   `tests/test_apple_library.py`, `tests/test_apple_import.py`,
   `tests/test_thumbnails.py`, `tests/test_media_library_path_cache.py`,
   `tests/test_geocoding_indexing.py`.

Antes de modificar nada, comprueba el estado del repositorio y ejecuta la
verificación disponible:

```sh
git status --short
uv run pytest -o addopts='' -q
uv run ruff check .
```

No hagas `git commit`, `git push` ni cambios de configuración de git sin
permiso explícito. En estas fases no hay `git mv`: ningún fichero cambia de
nombre (el nombre `0009-indexado-apple-photos.md` ya es correcto).

---

## 2. Contrato que debe quedar al terminar

```text
docs/adr/0009-indexado-apple-photos.md   título «Indexado de la biblioteca de
                                         Apple Photos»; 0 «fototeca» y 0
                                         «fotovideoteca»; § 9 con
                                         media.apple_uuid y media(hash);
                                         entrada fechada «Situación anterior
                                         (2026-12-06)»; notas de corrección
                                         (2026-11-18) y de implementación
                                         (2026-11-22) conservadas como
                                         historia, sin el término prohibido
docs/adr/0004-cache-de-miniaturas.md     <biblioteca>/.foto/thumbs/ (2),
                                         «abrir la biblioteca», media.hash;
                                         entrada fechada «Situación anterior»
docs/adr/0005-fases-y-geocodificacion.md place_status y columnas de lugar en
                                         media; «apariciones» en la prosa;
                                         § 8 remite al ADR 0003 para el
                                         modelo de la UI; entrada fechada
AGENT.md                                 L38 con files.media_library_id y
                                         «por biblioteca»; sin location_id
tests/test_media_library_terminology.py  EXCLUDED_DIRECTORIES vacío;
                                         EXCLUDED_FILES = ADR-0000 y ADR 0003
src/foto/**, scripts/**                  sin ningún diff (0 líneas)
```

**Invariantes del contrato:**

- **N2 (forma de la enmienda):** cada ADR se reescribe **por completo** con el
  vocabulario y el modelo vigentes; conserva número, estado y fecha
  originales; la situación anterior queda como **entrada fechada
  (2026-12-06)** en «Alternativas descartadas», con el motivo y la referencia
  a ADR-0000. La primera mención de «biblioteca» lleva la glosa de ADR-0000
  («biblioteca (media library, directorio de fotos y vídeos a indexar)»),
  ampliando el bloque «Vocabulario» como hizo el ADR 0002 reescrito.
- **Los nombres históricos de su época sí quedan en las entradas fechadas y en
  las notas de implementación** (`photos.apple_uuid`, `photos_apple_uuid_idx`,
  los bumps v2/v3 de ADR 0005), pero **el término prohibido no**: ninguna
  línea de los tres ADR lleva «fototeca» ni «fotovideoteca» al terminar.
- **Congelados (ADR-0000 § 4):** `.foto/`, el nombre de la app `foto`,
  `FOTO_CONFIG`, `FOTO_METADATA`, `:sort location` y los nombres de producto
  de Apple: `Apple Photos`, `Photos Library.photoslibrary`, `Photos.sqlite`,
  `.photoslibrary` y, dentro del Apéndice A de ADR 0009, los nombres reales
  del paquete (`originals/`, `database/`, `resources/renders/`, `photos.db`,
  `Library6.iPhoto`, `Masters.legacy/`, `ZASSET`, `ZPERSON`,
  `ZDETECTEDFACE`, …) y las extensiones (`IMAGE_EXTENSIONS`, `.mov`, `.mp4`).
  `photos.db` **no es** la tabla del catálogo: es un fichero iPhoto.
- **Identificadores vigentes que se conservan tal cual en los ADR:**
  `INDEXING_PHASES`, `apple-import`, `--skip`, `--metadata`, `ScanPolicy`,
  `is_apple_photos_library`, `ThumbnailService`, `CACHE_VERSION`,
  `os.replace()`, `QImageReader.setScaledSize()`, `[apple_photos]`,
  `[geocoding]`, `geocode_cells`, `run_phases`, `place_status`, las columnas
  `place_*`, `photo_search_text()` (N7) y `PhotoMetadata` (N7).
- **Regla 5 del plan:** cuando un ADR hable de algo que decide otro ADR, lo
  menciona sin detalle y remite a ese ADR. Aplica aquí a la vez en dos
  sentidos: ADR 0009 § 9 remite a ADR-0000 § 5 para la cadena de migraciones;
  ADR 0005 § 8 remite al ADR 0003 para el modelo de la UI (hoy `Photo`, que la
  fase ADR 0003 renombra; no anticipes ese nombre).
- **Ningún cambio de código:** `SCHEMA_VERSION` sigue en **10**;
  `INDEXING_PHASES` intacto; ningún identificador renombrado en `src/` ni en
  `tests/` (estas tres fases no añaden nada a `RETIRED_IDENTIFIERS`); los
  pasos históricos `_migrate_to_v2`…`_migrate_to_v9` de `storage/catalog.py`
  no se tocan.
- **Documentación viva:** solo la línea caducada de `AGENT.md` (S5). Los
  pasajes de Apple, miniaturas y pipeline de README, `docs/diseno-ui.md` y
  `ayuda.md` ya dicen «biblioteca» y `<biblioteca>/.foto/thumbs/` desde la
  fase ADR 0000 y citan los nombres vigentes (`media.apple_uuid`, `place_status`,
  `media_tags`): no se tocan.

---

## 3. Tareas

### [x] S1 — Fase ADR 0009: ADR reescrito (N2) (2026-12-06)

1. Reescribe `docs/adr/0009-indexado-apple-photos.md` por completo con el
   título **«Indexado de la biblioteca de Apple Photos»**; conserva número
   (0009), estado (propuesta) y fecha (2026-11-15). Las 10 líneas con el
   término prohibido desaparecen y la primera mención de «biblioteca» lleva la
   glosa (bloque «Vocabulario» al estilo del ADR 0002 reescrito).
2. Sustituciones de vocabulario y de nombres históricos (localiza por
   encabezado; las líneas son una foto):
   - Contexto: «La biblioteca de Apple Photos es un paquete…» (L26);
     «Una biblioteca real de Apple es híbrida foto+vídeo… el roadmap (Fase 6)
     recoge el soporte de vídeo en la biblioteca» (L47–49, aquí va la primera
     «fotovideoteca»); «…rompen el invariante «un hash = una foto» y el
     contador `duplicate_media`» (L39); «`MediaLibraryScanner.complete` pasa a
     `False`» (L43); «…pero sí para lo demás: `media_tags` (ADR 0006)…» (L54).
   - § 2 (metainformación externa): «Incluye el nivel 4
     `<biblioteca>/.foto`…» (L104) y «Las bibliotecas normales conservan el
     nivel 4 `<biblioteca>/.foto` sin cambios» (L111); «El fallo es
     `MediaLibraryError`…» (L106).
   - § 5 (vídeo): «…que es lo que exigirá el soporte de vídeo de la Fase 6 del
     roadmap» (L141, segunda «fotovideoteca»).
   - § 9 (esquema): reescrito con los nombres vigentes — la columna de vínculo
     es `media.apple_uuid TEXT` (NULL para los ítems que no vienen de Apple),
     con índice único parcial (`media_apple_uuid_idx`, `WHERE apple_uuid IS
     NOT NULL`), clave de unión entre `media(hash)` y `ZASSET.ZUUID`; «…solo
     se tocan apariciones `status='present'`» (L202). El § 9 remite a
     ADR-0000 § 5 para situar el paso en la cadena (fue el **v7** de la
     época, hoy bajo los pasos v8/v9/v10 de la terminología).
   - Consecuencias: «`foto-index` puede indexar una biblioteca de Apple…»
     (L257) y «…una biblioteca Apple funciona con favoritos y personas
     ausentes…» (L286); «Una columna más en `media`…» (L283).
   - `media_tags` en lugar de `photo_tags` también en la frase de la
     decisión 12/§ 11 que cita `source='import'` (L200).
3. Historia fechada, **sin el término prohibido**:
   - Conserva, como entradas fechadas que son, la «Nota de corrección
     (2026-11-18)» y la «Nota de implementación (2026-11-22, paso 3)», con sus
     nombres de la época (`photos.apple_uuid`). En la corrección, describe el
     ADR 0010 de entonces sin la palabra prohibida: «(la biblioteca
     distribuida en varias ubicaciones, título de la época)».
   - Añade bajo «Alternativas descartadas» la entrada fechada
     **«### Situación anterior (2026-12-06)»** (al estilo de la del ADR 0010
     reescrito): describe el título antiguo **sin citarlo** («el título de
     este ADR nombraba el directorio con el término que ADR-0000 retiró»,
     «llamaba al directorio con el término retirado») y lista los
     identificadores históricos que citaba: `photos.apple_uuid`,
     `photos(hash)`, `photo_tags`, `LibraryScanner`, `LibraryError` y
     `duplicate_photos`; esos nombres fueron renombrados por las fases de los
     ADR 0002, 0006 y 0008 y por la cadena de esquema v8/v9/v10 (ADR-0000 § 5).
     Referencia a `prompts/media-library-terminologia-por-adr.md` (§ 8) y a
     ADR-0000. No se descartó ninguna alternativa de modelo: el cambio es de
     nombre, no de decisión. **La entrada no contiene el término prohibido**
     (por eso la verificación del paso 5 da 0).
4. No toques nada más: las decisiones 1–14 conservan contenido y numeración,
   el Apéndice A íntegro (incluidos `photos.db` y los recuentos de
   `ZASSET`), «Decisiones pendientes y riesgos» ídem (solo remite al plan por
   ADR al final, si acaso, sin reescribirlo) y los nombres congelados no
   cambian.
5. Verificación de la tarea:

   ```sh
   grep -niE 'fototeca|fotovideoteca' docs/adr/0009-indexado-apple-photos.md   # 0
   grep -nE '\bphotos\b|photo_tags|photo_hash|LibraryScanner|LibraryError|duplicate_photos' \
     docs/adr/0009-indexado-apple-photos.md
   ```

   El segundo `grep` solo puede devolver `photos.db` (producto, 2 líneas) y
   las entradas fechadas.

> Nota: el cambio es de vocabulario y de nombres, no de contenido: no
> reformules decisiones, no reordenes secciones, no resumas el Apéndice A y no
> elimines ninguna «alternativa descartada» ni ningún riesgo.

### [x] S2 — Fase ADR 0009: verificación de código (nada que cambiar) (2026-12-06)

1. Comprueba, leyendo (no editando), que los identificadores de la decisión de
   ADR 0009 están intactos y con los nombres vigentes:
   - `INDEXING_PHASES = ("scan", "geocode", "apple-import")` en
     `core/indexing.py` (~L65) y el despacho por nombre de la fase.
   - `apple_uuid` como columna de `media`: `APPLE_UUID_COLUMN_V7` y
     `_migrate_to_v7` (históricos, con los nombres de su época),
     `media_apple_uuid_idx` creado por `_migrate_to_v9`, `set_apple_uuid` en
     `catalog.py`; `SCHEMA_VERSION` sigue en **10**.
   - Nombres congelados de Apple: `is_apple_photos_library`
     (`core/scanner.py`), `ApplePhotosLibrary` (`storage/apple_photos.py`),
     `Photos.sqlite`, `.photoslibrary` y sus usos en `storage/resolver.py` y
     `core/scanner.py`; `[apple_photos]` en `storage/config.py`
     (`APPLE_PHOTOS_SECTION`).
2. Ejecuta sin editar: `uv run pytest -o addopts='' -q
   tests/test_apple_library.py tests/test_apple_import.py` (en verde).
3. Veredicto esperado: `git diff --stat src/` vacío tras S1 y S2. Si aparece
   cualquier diff en `src/`, para y repórtalo: ninguna de las tres fases
   prevé cambios de código.

### [x] S3 — Fase ADR 0004: ADR reescrito + verificación de la caché (2026-12-06)
> Nota (2026-12-06): el comentario del grep de verificación dice `# 0` para
> `\bphotos\b`, pero la propia tarea (paso 3) exige que la entrada fechada
> cite `photos.hash` (invariante N2: los nombres históricos de su época
> quedan en las entradas fechadas, igual que en los ADR 0002 y 0006 ya
> ejecutados). El grep devuelve 1, la de la entrada fechada «Situación
> anterior (2026-12-06)»; el cuerpo del ADR no lleva ningún `photos`.

1. Reescribe `docs/adr/0004-cache-de-miniaturas.md` por completo; el título
   («Caché persistente de miniaturas»), el estado (aceptada) y la fecha
   (2026-11-01) no cambian. Las 3 líneas con el término prohibido pasan a
   «biblioteca»: el bloque de ruta `<biblioteca>/.foto/thumbs/` (L22–24), la
   frase «La caché vive en `<biblioteca>/.foto/thumbs/`, junto al catálogo»
   (L30) y «Generar la caché completa al abrir la biblioteca» (L91). Glosa en
   la primera mención (bloque «Vocabulario»).
2. § 2 «Hash del contenido»: `photos.hash` → **`media.hash`** del catálogo
   (la columna de identidad vive en `media` desde el esquema v9; ADR 0002 y
   ADR-0000 § 5). El resto de la decisión no cambia: el nombre del fichero de
   caché (`<sha256-hex>-<ancho>x<alto>-v<versión>.jpg`), la clave por
   contenido + tamaño + versión, `CACHE_VERSION`, JPEG calidad 90, `400 ×
   247`, `ThumbnailService`, el fichero temporal y el `os.replace()` atómico.
3. Añade bajo «Alternativas descartadas» la entrada fechada **«Situación
   anterior (2026-12-06)»**: este ADR escribía la ruta de la caché nombrando
   el directorio con el término retirado (hoy `<biblioteca>/.foto/thumbs/`)
   y citaba `photos.hash` (hoy `media.hash`, esquema v9). Los nombres de los
   ficheros de caché no cambiaron: su clave es el valor del hash, el tamaño y
   la versión, no el nombre de la columna. Referencia a ADR-0000. La entrada
   no contiene el término prohibido.
4. Verificación:

   ```sh
   grep -niE 'fototeca|fotovideoteca' docs/adr/0004-cache-de-miniaturas.md  # 0
   grep -nE '\bphotos\b' docs/adr/0004-cache-de-miniaturas.md               # 0
   uv run pytest -o addopts='' -q tests/test_thumbnails.py \
     tests/test_media_library_path_cache.py
   ```

   Suite de referencia en verde sin editar; comprueba además con una lectura
   de `core/thumbnails.py`/`ui/thumbnails.py` (`CACHE_VERSION`,
   `cache_filename`) que la clave de caché no depende del nombre de la
   columna, tal como declara el ADR reescrito.

### [x] S4 — Fase ADR 0005: ADR reescrito + verificación del pipeline (2026-12-06)
> Nota (2026-12-06): mismo caso que S3: el comentario del grep dice `# 0`
> para `\bphotos\b`, pero el paso 5 exige que la entrada fechada cite la
> tabla de la época (`photos`, pasos v2/v3). El grep devuelve 1, la de la
> entrada fechada «Situación anterior (2026-12-06)»; el cuerpo del ADR no
> lleva ningún `photos`.

1. Reescribe `docs/adr/0005-fases-y-geocodificacion.md` por completo; título,
   estado y fecha intactos (hoy tiene 0 líneas con el término prohibido).
   Glosa en la primera mención de «biblioteca».
2. Las tres menciones a `photos` pasan a `media`: «`place_status` vive en
   `media`» (L110) y las descripciones de los bumps históricos v2/v3 (L138,
   L140) se reescriben con los nombres vigentes — las columnas de lugar y
   `place_status` viven hoy en `media` y las de detalle
   (`place_municipality`, `place_display_name`, `place_address_json`) también;
   los nombres de la época (`photos`, pasos v2/v3) quedan en la entrada
   fechada de «Situación anterior».
3. Prosa con «ubicación» en sentido de aparición (N6; corrección 1 al plan):
   «…hashing, apariciones, extracción de metadatos…» (L52) y «una foto con
   varias apariciones se geocodifica una vez» (L95).
4. § 8 «Integración en el visor»: la referencia al modelo de la UI se escribe
   **sin detalle y remite al ADR 0003** (regla 5 del plan) — ese modelo se
   llama hoy `Photo` y la fase ADR 0003 lo renombra; no anticipes
   `MediaItem`. `photo_search_text()` se conserva tal cual (N7). El resto de
   la decisión (`:sort location`, «Sin ubicación» al final, grupos país +
   municipio, `g m`) no cambia: ahí «ubicación» es geográfico o es el comando
   congelado.
5. Añade bajo «Alternativas descartadas» la entrada fechada **«Situación
   anterior (2026-12-06)»**: este ADR situaba `place_status` y las columnas de
   lugar en la tabla `photos` (pasos v2 y v3 de la época) y llamaba
   «ubicaciones» a las apariciones de ficheros; hoy viven en `media` (esquema
   v9) y la prosa usa «apariciones». Referencia a ADR-0000.
6. Verificación:

   ```sh
   grep -niE 'fototeca|fotovideoteca' docs/adr/0005-fases-y-geocodificacion.md  # 0
   grep -nE '\bphotos\b' docs/adr/0005-fases-y-geocodificacion.md               # 0
   uv run pytest -o addopts='' -q tests/test_geocoding_indexing.py
   ```

   Suite de referencia en verde sin editar; `place_status`/`place_*` intactos
   en `src/foto/storage/catalog.py` (~L253) e `INDEXING_PHASES` intacto en
   `core/indexing.py`.

### [x] S5 — Documentación viva: la línea caducada de `AGENT.md` (corrección medida) (2026-12-06)

1. `AGENT.md` L38: «rutas relativas por ubicación (`files.location_id` +
   `rel_path`, ADR 0010)» → «rutas relativas por biblioteca
   (`files.media_library_id` + `rel_path`, ADR 0010)». La fase ADR 0010
   renombró la columna en el esquema v8 y esta línea quedó caducada; es la
   única aparición de `location_id` en la documentación viva.
2. Verificación:

   ```sh
   grep -rn 'location_id' README.md AGENT.md docs/diseno-ui.md \
     src/foto/resources/ayuda.md    # 0
   grep -rniE 'fototeca|fotovideoteca' README.md AGENT.md pyproject.toml \
     docs/diseno-ui.md src/foto/resources/ayuda.md src    # 0 (ya lo estaba)
   ```

3. Nada más en documentación viva: los pasajes de Apple, miniaturas y pipeline
   de README, `AGENT.md`, `docs/diseno-ui.md` y `ayuda.md` ya usan los nombres
   vigentes (`media.apple_uuid`, `media_tags`, `place_status`,
   `<biblioteca>/.foto/thumbs/`); regla 4 del plan (cada fase solo los
   pasajes de su tema).

### [x] S6 — Vigilancia (N3): el test vigila los ADR ya reescritos (2026-12-06)
> Nota (2026-12-06): `_is_excluded` se simplificó (siempre consulta
> `EXCLUDED_FILES`, sin la rama de directorios), porque era la única
> referencia a `EXCLUDED_DIRECTORIES` y sin ello el módulo fallaba con
> `NameError`. El resto exacto al enunciado.

1. En `tests/test_media_library_terminology.py`: `EXCLUDED_DIRECTORIES` pasa
   de `("docs/adr",)` a `()`, y `EXCLUDED_FILES` pasa a listar los **dos
   únicos** ficheros de `docs/adr/` que aún pueden citar el término prohibido:
   `docs/adr/0000-terminologia.md` (legítimo: glosario y citas del término)
   y `docs/adr/0003-consumo-del-indice-desde-el-visor.md` (pendiente de su
   fase, § 8 paso 5 del plan). Así el vigilado del término alcanza a los diez
   ADR ya reescritos, entre ellos los tres de este prompt. Actualiza el
   docstring del módulo y los comentarios que citan la exclusión de
   directorio.
2. No se añade nada a `RETIRED_IDENTIFIERS` ni a `RETIRED_PATTERNS`: estas
   tres fases no renombran ningún identificador de `src/` ni de `tests/`
   (la vigilancia de identificadores solo cubre Python). Los nombres
   históricos de las entradas fechadas de los ADR quedan fuera del vigilado
   porque este no alcanza a `docs/`.
3. Comprobación manual: añade una línea con el término prohibido a
   `docs/adr/0004-cache-de-miniaturas.md` → el test de terminología debe
   fallar señalando esa línea; revierte la línea y anota la comprobación en el
   reporte (mismo protocolo que en la fase ADR 0000).
4. Verificación:

   ```sh
   uv run pytest -o addopts='' -q tests/test_media_library_terminology.py   # 4 passed
   grep -rniE 'fototeca|fotovideoteca' --exclude-dir=__pycache__ tests/     # 0
   ```

> Nota: mantén los literales del término prohibido **por concatenación** en el
> test (patrón del módulo) para que el `grep` de verificación siga dando 0 en
> `tests/`.

### [x] S7 — Verificación global, bench y reporte (2026-12-06)
> Nota (2026-12-06): la primera pasada de la suite completa sufrió el
> segfault intermitente conocido; la repetición con
> `QT_QPA_PLATFORM=offscreen` y GC desactivado (protocolo de
> `prompts/indicador-actividad-ui.md` § 10) dio 1358 passed con código de
> salida 0. Ver § 6 para los recuentos y las desviaciones de S3/S4/S6.

1. Ejecuta y registra la salida de:

   ```sh
   git status --short
   git diff --stat
   grep -rniE 'fototeca|fotovideoteca' --exclude-dir=__pycache__ \
     --exclude-dir=.venv README.md AGENT.md pyproject.toml docs src tests
   find docs -iname '*fototeca*'
   uv run pytest -o addopts='' -q
   uv run ruff check .
   ```

2. Veredictos esperados: el `grep` devuelve **solo 7 líneas, todas en
   `docs/adr/`** (5 de ADR-0000, legítimas —L11, L13, L41, L71 y L134; el
   reporte de la fase ADR 0000 registró 4, la medición sobre `22fcb8b` da 5:
   cuenta siempre sobre tu árbol—, y 2 de ADR 0003, fase siguiente);
   0 en `src/` y `tests/`; `find docs` devuelve 0 ficheros; `uv run ruff
   check .` limpio; la suite completa en verde con **1358 passed** (ningún
   test nuevo). `git diff --stat` solo puede mostrar los tres ADR,
   `AGENT.md`, `tests/test_media_library_terminology.py` y este prompt. Si
   aparece el segfault intermitente conocido, repite con
   `QT_QPA_PLATFORM=offscreen` y el recolector de basura desactivado, como
   documenta `prompts/indicador-actividad-ui.md` § 10, y registra el código de
   salida; no añadas scripts al repo para sortearlo.
3. Ejecuta el bench una vez, sin umbral:

   ```sh
   uv run python scripts/bench_arranque.py
   ```

   Código de salida 0; no hay cifras que comparar (no cambió código). Adjunta
   el veredicto al reporte.
4. Rellena el § 6 con: las notas `[x]` de S1–S6 y sus desviaciones, la
   comprobación manual del test, la suite completa y los recuentos antes y
   después del `grep`. **No hagas commit ni push.**

---

## 4. Fuera del alcance de este prompt

- **Fase ADR 0003** (siguiente, § 8 paso 5): sus 2 líneas de «fototeca», el
  renombrado `Photo` → `MediaItem`, `PhotoCanvas`/`PhotoViewer`/`PhotoGrid`/
  `PhotoWindow`, `CatalogPhoto`, `core/library.py` → `core/media_library.py` y
  el renombrado de `tests/test_library_taken_format.py` (N8). Prompt propio.
- **Fase ADR 0011 y el Cierre** (§ 8 pasos 5 y 6): la familia de la carga
  progresiva, `scripts/bench_arranque.py` y la verificación final con el test
  de terminología completo.
- **Cualquier cambio de código**: estas tres fases no renombran ni tocan una
  línea de `src/` ni de `tests/` de producción; las comprobaciones de S2–S4
  son de lectura. El único fichero Python que se edita es
  `tests/test_media_library_terminology.py` (S6).
- Los pasos históricos `_migrate_to_v2`…`_migrate_to_v9` de
  `src/foto/storage/catalog.py` (incluido `_migrate_to_v7`, con
  `photos.apple_uuid` y `photos_apple_uuid_idx`): nombres de su época, no se
  tocan.
- Los nombres congelados: `.foto/`, el nombre de la app `foto`, `FOTO_CONFIG`,
  `FOTO_METADATA`, `:sort location`, los nombres de producto de Apple
  (`Photos Library.photoslibrary`, `Photos.sqlite`, `photos.db`, `originals/`)
  y sus identificadores (`is_apple_photos_library`, `ApplePhotosLibrary`,
  `apple_library_factory`), `[apple_photos]`, `apple-import` y los nombres de
  los ficheros de caché.
- La familia `photo` fuera de la tabla (N7: `PhotoMetadata`,
  `photo_search_text()`, `PHOTO_ROLE`, `load_photos`…), los fixtures
  `tmp_path / "biblioteca"` y el soporte de vídeo (Fase 6 del roadmap).
- README, `docs/diseno-ui.md`, `ayuda.md`, `pyproject.toml`, ADR-0000, los ADR
  0001, 0002, 0006, 0007, 0008 y 0010 ya reescritos, los informes históricos de
  `prompts/` (solo se añade este prompt) y cualquier ADR 0012.
- Nuevas dependencias, commits, pushes o escritura en los originales de la
  biblioteca del dueño (el Apéndice A de ADR 0009 se redactó contra una copia
  de solo lectura de `Photos.sqlite`; nada de eso se repite aquí).

---

## 5. Definición de done

- [x] ADR 0009 reescrito con el título «Indexado de la biblioteca de Apple
      Photos», número/estado/fecha intactos, 0 «fototeca|fotovideoteca», § 9
      con `media.apple_uuid` y `media(hash)`, entrada fechada «Situación
      anterior (2026-12-06)» y las notas de corrección e implementación
      conservadas sin el término prohibido.
- [x] ADR 0004 reescrito con `<biblioteca>/.foto/thumbs/`, «abrir la
      biblioteca» y `media.hash`; 0 «fototeca» y 0 `\bphotos\b` en el cuerpo
      (1 en la entrada fechada, ver nota de S3);
      `tests/test_thumbnails.py` y `tests/test_media_library_path_cache.py`
      en verde sin editar.
- [x] ADR 0005 reescrito con `place_status` y las columnas de lugar en
      `media`, «apariciones» en la prosa y § 8 remitiendo al ADR 0003;
      0 `\bphotos\b` en el cuerpo (1 en la entrada fechada, ver nota de S4);
      `tests/test_geocoding_indexing.py` en verde sin editar.
- [x] `git diff --stat src/` vacío: ningún cambio de código; `SCHEMA_VERSION`
      sigue en 10 y `INDEXING_PHASES` intacto; los nombres congelados de Apple
      y los ficheros de caché sin cambios.
- [x] `AGENT.md` sin `location_id` (L38 con `files.media_library_id` y «por
      biblioteca»); el resto de la documentación viva sin cambios.
- [x] `tests/test_media_library_terminology.py` vigila los diez ADR
      reescritos (exclusión por fichero: ADR-0000 y ADR 0003) y se ha
      comprobado a mano que falla ante una reaparición del término en uno de
      ellos.
- [x] Suite completa en verde (1358 passed) y `uv run ruff check .` limpio.
- [x] Bench ejecutado una vez (código de salida 0, sin umbral); reporte § 6
      rellenado con las cifras antes/después del `grep`; sin commits ni
      pushes y sin ficheros nuevos aparte de este prompt.

---

## 6. Reporte de ejecución (rellenar al terminar)

**Tests nuevos:** 0. **Suite completa:** 1358 passed con
`uv run pytest -o addopts='' -q` (los 1358 previos siguen en verde). La
primera pasada completa sufrió el segfault intermitente conocido; repetida con
`QT_QPA_PLATFORM=offscreen` y GC desactivado (protocolo de
`prompts/indicador-actividad-ui.md` § 10): **1358 passed, código de salida 0**.
**`uv run ruff check .`:** limpio.

**Recuentos antes/después** (`grep -niE 'fototeca|fotovideoteca'`,
insensible a mayúsculas; y `grep -nE '\bphotos\b|photo_tags|LibraryScanner|LibraryError|duplicate_photos'`):

| Métrica | Antes | Después | Veredicto |
| --- | ---: | ---: | --- |
| ADR 0009: término prohibido / `photos*` y familia | 10 / 9 (+2 `photos.db`) | 0 / 9 líneas del grep: 2 son `photos.db` (producto), 2 son los nombres vigentes `MediaLibraryScanner`/`MediaLibraryError` (falso positivo del patrón sin `\b`) y 5 pertenecen a las entradas fechadas (4 de «Situación anterior», 1 de la nota de corrección) | OK |
| ADR 0004: término prohibido / `photos.hash` | 3 / 1 | 0 / 1 (solo la entrada fechada; el cuerpo no lleva ningún `photos`) | OK |
| ADR 0005: término prohibido / `photos` | 0 / 3 | 0 / 1 (solo la entrada fechada; el cuerpo no lleva ningún `photos`) | OK |
| «fototeca\|fotovideoteca» en `docs/adr/` (total) | 20 (5+2+3+10) | 7: 5 de ADR-0000 (L11, L13, L41, L71, L134) + 2 de ADR 0003 (L12, L29) | OK |
| Término prohibido en los 10 ADR reescritos | 0 esperado | 0 | OK |
| `location_id` en documentación viva | 1 (`AGENT.md` L38) | 0 | OK |
| `git diff --stat src/` | — | vacío | OK |

**Bench:** código de salida 0 (`uv run python scripts/bench_arranque.py`, sin
umbral; no cambió código, no hay cifras que comparar).
**Comprobación manual del test de regresión:** línea añadida a ADR 0004 con el
término prohibido → `tests/test_media_library_terminology.py` falló señalando
`docs/adr/0004-cache-de-miniaturas.md:124` («fototeca de prueba»); revertida,
4 passed de nuevo.

**Estado de `git status --short` al terminar:** `M AGENT.md`,
`M docs/adr/0004-cache-de-miniaturas.md`,
`M docs/adr/0005-fases-y-geocodificacion.md`,
`M docs/adr/0009-indexado-apple-photos.md`,
`M tests/test_media_library_terminology.py` y el prompt sin seguir
(`?? prompts/ejecutar-media-library-adr-0009-0004-0005.md`). Sin commits ni
pushes.

**Desviaciones:** las registradas en las notas `[x]` de S1–S7.
- S3/S4: el comentario de verificación de cada fase dice `# 0` para
  `\bphotos\b`, pero el propio enunciado exige que la entrada fechada
  «Situación anterior» cite los nombres de la época (`photos.hash` en ADR
  0004; `photos` en ADR 0005), como manda el invariante N2 («los nombres
  históricos de su época sí quedan en las entradas fechadas») y como hicieron
  los ADR 0002 y 0006 ya ejecutados. El grep devuelve 1 en cada ADR, la de su
  entrada fechada; el cuerpo no lleva ninguno.
- S6: `_is_excluded` se simplificó (siempre consulta `EXCLUDED_FILES`, sin la
  rama de `EXCLUDED_DIRECTORIES`), porque era la única referencia a la
  constante eliminada y el módulo fallaba con `NameError`.
- S7: la suite completa se ejecutó dos veces por el segfault intermitente
  conocido (primera pasada falla; segunda, con offscreen y GC desactivado,
  1358 passed, código de salida 0). No se añadió ningún script al repo.
**Sin commits ni pushes.**
