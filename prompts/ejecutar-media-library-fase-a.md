# Prompt — Ejecutar Fase A: terminología y ADR-0000

> Prompt autocontenido y ejecutable por un agente. Cubre **solo** las tareas
> **A.1–A.3** del informe [`media-library-terminologia.md`](media-library-terminologia.md)
> (§§ 0, 3 «Fase A», 4, 5, 6 y 8). Parte de que todas las decisiones D1–D16
> están cerradas (§ 6 del informe, revisión del 2026-12-03) y de que el informe
> quedó registrado en el commit `6dca037`. No existen prompts de fases
> anteriores de este informe: esta es la primera ejecución.
> **No reescribas ese contrato: este prompt lo consume y lo extiende.**
>
> **Seguimiento.** Este fichero es el registro de tareas. Al terminar cada una:
> márcala `[x]` con la fecha y, si hubo desviaciones del enunciado, añade debajo
> una línea `> Nota (fecha): …`. No reordenes ni borres tareas; si aparece una
> pendiente nueva, añádela al final con el mismo formato. Una tarea solo está
> cerrada con sus verificaciones en verde y con `uv run pytest -q` +
> `uv run ruff check .` completos. **No hagas `git commit` ni `git push`:** los
> cambios quedan en el árbol a la espera de confirmación.

## Resumen de estado

| Tarea | Alcance | Estado |
| --- | --- | --- |
| S1 | A.1: crear `docs/adr/0000-terminologia.md` con el contrato literal de § 2 | Hecha (2026-12-03) |
| S2 | A.2: nota de adopción en los 11 ADR, renombrado del ADR 0010, enlaces e índice de README | Hecha (2026-12-03) |
| S3 | A.3: dos plantillas vivas de `prompts/` | Hecha (2026-12-03) |
| S4 | Verificación, suite y reporte | Hecha (2026-12-03) |

---

## 0. Misión

Estado medido en el informe § 1 (árbol `ccf6b28`):

| Operación | Valor medido | Dónde ocurre hoy |
| --- | ---: | --- |
| Apariciones de `fototeca` en documentación viva | 115 | README, AGENT, `pyproject.toml`, `docs/` |
| ADR con terminología fijada | 0 | no existe ADR-0000 |
| ADR con nota de adopción a un glosario | 0 | ADR 0001–0011 |
| Enlaces al fichero `0010-fototeca-distribuida.md` | 9 | README ×5, AGENT ×1, ADR 0009 ×2, `docs/diseno-ui.md` ×1 |
| Menciones del nombre del fichero 0010 en el índice de README | 1 | README, lista de decisiones arquitectónicas |
| Plantillas con «fototeca del dueño» | 2 | `_plantilla-investigacion-planificacion.md` L18, `_plantilla-ejecucion.md` L117 |

**Objetivo de este prompt:** dejar creado el ADR-0000 con el glosario y la tabla
de renombrado, y señalizada la adopción en los 11 ADR existentes, **sin cambiar
ninguna decisión de esos ADR, sin tocar código y sin texto visible nuevo**. La
Fase A solo fija el contrato: el renombrado real de identificadores (Fase D) y
la reescritura de prosa (Fases B y C) quedan para sus prompts. Al terminar, el
título del ADR 0010 y el resto de los documentos pueden seguir diciendo
«fototeca»: eso se corrige en la Fase B, no aquí.

**Cifras de partida:** no hay bench en esta fase; no se mide rendimiento.
Registra el número real de tests del árbol con `uv run pytest -q` antes de
empezar (el informe cita 1282 en `ccf6b28`, pero puede haber cambiado). El
objetivo verificable de la fase es: `find docs/adr -iname '*fototeca*'` → 0
ficheros, 0 enlaces al nombre antiguo del ADR 0010 en README/AGENT/docs y 11
ADR con la nota de adopción.

---

## 1. Lectura obligatoria antes de tocar código

1. `AGENT.md` — reglas no negociables: originales intactos, sin Qt en
   `core/`/`storage/`, sin `git commit`/`push` sin permiso, sin dependencias
   nuevas, identificadores en inglés, textos y docstrings en español.
2. `README.md` — alcance, arquitectura y roadmap; en particular la sección
   «Decisiones arquitectónicas» (índice de ADR) y los enlaces al ADR 0010.
3. `prompts/media-library-terminologia.md` — §§ 0 (glosario), 3 «Fase A», 4,
   5, 6 (D1–D16) y 8. Es el contrato; no lo edites.
4. `docs/adr/0000-terminologia.md` — **no existe todavía**: S1 lo crea con el
   texto literal de § 2 de este prompt.
5. Los 11 ADR existentes en `docs/adr/`, solo para localizar el bloque de
   metadatos y el primer `## Contexto`, donde va la nota de adopción. No se
   modifica nada más en ellos en esta fase.
6. `prompts/_plantilla-investigacion-planificacion.md` L18 y
   `prompts/_plantilla-ejecucion.md` L117: las dos líneas que S3 debe cambiar.
7. `docs/diseno-ui.md` L8: enlace al ADR 0010 que A.2 actualiza (S2).

Antes de modificar nada, comprueba el estado del repositorio y ejecuta la
verificación disponible:

```sh
git status --short
uv run pytest -q
uv run ruff check .
```

No hagas `git commit`, `git push` ni cambios de configuración de git sin
permiso explícito. El único uso de git permitido en esta fase es el `git mv`
de S2.2.

---

## 2. Contrato documental que debe quedar al terminar

```text
docs/adr/0000-terminologia.md        nuevo, estado "aceptada", fecha 2026-12-03
docs/adr/0001-configuracion.md       + nota de adopción
docs/adr/0002-indexado.md            + nota de adopción
docs/adr/0003-consumo-del-indice-desde-el-visor.md  + nota de adopción
docs/adr/0004-cache-de-miniaturas.md + nota de adopción
docs/adr/0005-fases-y-geocodificacion.md            + nota de adopción
docs/adr/0006-etiquetas.md           + nota de adopción
docs/adr/0007-exportar-importar-metadatos.md        + nota de adopción
docs/adr/0008-resolucion-de-ubicaciones.md          + nota de adopción
docs/adr/0009-indexado-apple-photos.md              + nota de adopción
docs/adr/0010-bibliotecas-distribuidas.md           renombrado + nota de adopción
docs/adr/0011-arranque-progresivo.md  + nota de adopción
README.md                            9 enlaces + 1 entrada de índice actualizados
                                     + 1 fila nueva para ADR-0000
AGENT.md                             1 enlace actualizado
docs/diseno-ui.md                    1 enlace actualizado
prompts/_plantilla-investigacion-planificacion.md  frase A.3
prompts/_plantilla-ejecucion.md                    frase A.3
```

**Invariantes del contrato:**

- La nota de adopción es exactamente esta línea, insertada como bloque de
  cita justo antes del primer `## Contexto` de cada ADR (si algún ADR no tiene
  esa sección, antes del primer encabezado `##`):
  `> Vocabulario: biblioteca / media library; véase [ADR 0000](0000-terminologia.md).`
- En los 11 ADR **no** se cambian estado, fecha, título, decisiones ni prosa.
  En particular, el título de ADR 0010 sigue diciendo «Fototeca distribuida en
  varias ubicaciones» hasta la Fase B; en esta fase solo cambia el nombre del
  fichero y se añade la nota.
- ADR-0000 es el único ADR nuevo. **No se crea ADR 0012.**
- No se escriben archivos nuevos en `src/`, `tests/` ni `scripts/`; esta fase
  es puramente documental.

---

## 3. Tareas

### [x] S1 — A.1: crear `docs/adr/0000-terminologia.md` (2026-12-03)

1. Crea `docs/adr/0000-terminologia.md` con **exactamente** el contenido del
   bloque `markdown` de abajo. No resumas, no reordenes las secciones y no
   sustituyas las tablas por referencias al informe: el prompt es autocontenido.
2. Comprueba que los enlaces relativos del ADR apuntan a ficheros existentes:
   `0001-configuracion.md`, `0007-exportar-importar-metadatos.md`,
   `0008-resolucion-de-ubicaciones.md`, `0009-indexado-apple-photos.md` y
   `0010-bibliotecas-distribuidas.md` (este último se renombra en S2.2, así que
   verifícalo **después** de S2).
3. Registra en el reporte (§ 6) el número de filas del glosario (7) y de la
   tabla de renombrado (19) para confirmar que no se perdió ninguna.

```markdown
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
- **Catálogo:** `SCHEMA_VERSION = 8`; migración in situ desde v7 en una sola
  transacción, conservando ids, etiquetas, favoritos, lugares y estados
  `present`/`missing`. El catálogo no se descarta ni se regenera.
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
- Pendientes: las Fases B, C y D del informe ejecutan la prosa, la UI y el
  renombrado de identificadores; este ADR solo los autoriza y los describe.
```

> Nota: no añadas secciones nuevas al ADR, no cambies «aceptada» por
> «propuesta» y no conviertas las tablas en listas. El texto entre comillas
> latinas y los nombres entre comillas invertidas son literales.

> Nota (2026-12-03): el bloque literal de § 2 contiene 20 filas de datos en la
> tabla de renombrado, no 19 como dice el paso 3; se copió literalmente, sin
> perder ninguna. El glosario sí tiene las 7 filas esperadas.

### [x] S2 — A.2: notas de adopción, renombrado del ADR 0010, enlaces e índice (2026-12-03)

1. Inserta la nota de adopción exacta de § 2 (bloque de cita `> Vocabulario:
   biblioteca / media library; véase [ADR 0000](0000-terminologia.md).`) justo
   antes del primer `## Contexto` de **cada uno** de estos 11 ficheros:
   `0001-configuracion.md`, `0002-indexado.md`,
   `0003-consumo-del-indice-desde-el-visor.md`, `0004-cache-de-miniaturas.md`,
   `0005-fases-y-geocodificacion.md`, `0006-etiquetas.md`,
   `0007-exportar-importar-metadatos.md`, `0008-resolucion-de-ubicaciones.md`,
   `0009-indexado-apple-photos.md`, `0010-fototeca-distribuida.md` (antes del
   renombrado) y `0011-arranque-progresivo.md`. No toques ninguna otra línea.
2. Renombra el fichero con `git mv docs/adr/0010-fototeca-distribuida.md
   docs/adr/0010-bibliotecas-distribuidas.md`. Es el único comando de git
   permitido en esta fase. No hagas `git add`, `commit` ni `push`.
3. Actualiza los **9 enlaces** al fichero renombrado —cinco en `README.md`
   (líneas ~251, ~262, ~274, ~455 y ~513), uno en `AGENT.md` (~210), dos en
   `docs/adr/0009-indexado-apple-photos.md` (~188 y ~437) y uno en
   `docs/diseno-ui.md` (~8)— sustituyendo solo
   `0010-fototeca-distribuida.md` por `0010-bibliotecas-distribuidas.md`.
   Conserva el texto visible de cada enlace y el resto de la frase.
4. En `README.md` § «Decisiones arquitectónicas», sustituye en la entrada del
   ADR 0010 solo el nombre del fichero entre comillas invertidas; **no**
   reescribas todavía su descripción («la fototeca en varias ubicaciones…»).
   Añade inmediatamente antes de esa entrada una fila nueva con este texto
   literal:

   ```text
     - `0000-terminologia.md` — terminología: biblioteca / media library, definición, glosario y renombrado.
   ```
5. Verifica: `find docs/adr -iname '*fototeca*'` debe devolver 0 ficheros;
   `grep -rn '0010-fototeca-distribuida' README.md AGENT.md docs` debe devolver
   0 líneas; los 11 ADR deben contener `0000-terminologia.md`.

> Nota: no cambies estados, fechas, títulos ni decisiones de los ADR. En
> particular, no corrijas «Fototeca distribuida en varias ubicaciones» ni
> «fotovideoteca» en esta fase: la prosa se reescribe en la Fase B (B.5).

> Nota (2026-12-03): el grep del nombre antiguo del ADR 0010 devuelve 2 líneas,
> ambas en ADR-0000 (tabla de renombrado y § 9) y exigidas por el bloque
> literal; fuera de ADR-0000 devuelve 0. Se sustituyeron 6 cadenas en README
> (5 enlaces + 1 entrada de índice), 1 en AGENT, 2 en ADR 0009 y 1 en
> `docs/diseno-ui.md`, sin cambiar el texto visible.

### [x] S3 — A.3: plantillas vivas de `prompts/` (2026-12-03)

1. En `prompts/_plantilla-investigacion-planificacion.md` L18, sustituye
   exactamente `> fototeca del dueño, sin dependencias nuevas, sin commits ni pushes.`
   por `> biblioteca del dueño, sin dependencias nuevas, sin commits ni pushes.`
   (la línea anterior, `> y las decisiones pendientes llevan recomendación. Sin tocar originales ni la`,
   no cambia).
2. En `prompts/_plantilla-ejecucion.md` L117, sustituye exactamente
   `- Nuevas dependencias, commits, pushes o escritura en los originales de la fototeca del dueño.`
   por `- Nuevas dependencias, commits, pushes o escritura en los originales de la biblioteca del dueño.`
3. No reescribas ningún otro informe de `prompts/`. `prompts/media-library-terminologia.md`
   y este prompt conservan su texto.

> Nota: son dos sustituciones de una sola palabra; no reformules las frases.

### [x] S4 — Verificación, suite y reporte (2026-12-03)

1. Ejecuta y registra la salida de:

   ```sh
   git status --short
   find docs/adr -iname '*fototeca*'
   grep -rn '0010-fototeca-distribuida' README.md AGENT.md docs
   grep -rn '0000-terminologia.md' docs/adr
   grep -rni 'fototeca del dueño' prompts/_plantilla-*.md
   uv run pytest -q
   uv run ruff check .
   ```

2. Comprueba con `git diff --stat` que el diff contiene **únicamente**: el ADR
   0000 nuevo, 11 ADR con una línea añadida cada uno, el renombrado del ADR
   0010, 9 enlaces y una entrada de índice en README, un enlace en AGENT, un
   enlace en `docs/diseno-ui.md` y dos líneas en plantillas. **Ningún fichero
   de `src/`, `tests/` ni `scripts/`** puede aparecer en el diff.
3. Si la suite falla por el segfault intermitente conocido, repite con
   `QT_QPA_PLATFORM=offscreen` y GC desactivado, como documenta
   `prompts/indicador-actividad-ui.md` § 10; registra el código de salida. No
   añadas scripts al repositorio para sortearlo.
4. Rellena el § 6 con recuentos y desviaciones. **No hagas commit ni push.**

> Nota (2026-12-03): `pyproject.toml` fija `addopts = "-q"`, por lo que
> `uv run pytest -q` equivale a `-qq` y no imprime la línea de resumen; se
> ejecutó además con `uv run pytest -o addopts='' -q` para registrar el total.

---

## 4. Fuera del alcance de este prompt

- Fases B, C y D del informe: no reescribas la prosa de `README.md`,
  `AGENT.md`, `pyproject.toml`, `docs/diseno-ui.md`, ADR ni `ayuda.md`; no
  cambies texto visible, comandos, clases, tablas, configuración ni esquema.
- Cambios de modelo en los ADR: config v3, esquema v8, formato v2 y la cadena
  de `FOTO_MEDIA_LIBRARY` se **describen** en ADR-0000 pero se escriben en los
  ADR afectados durante la Fase B (B.5).
- Tests nuevos: esta fase no añade ninguno; el test de regresión terminológica
  se crea en C.5.
- Crear ADR 0012 o renombrar cualquier otro fichero de ADR.
- Cambios en `src/`, `tests/`, `scripts/`, `pyproject.toml` ni `uv.lock`.
- Informes históricos de `prompts/`: no se reescriben.
- Nuevas dependencias, commits, pushes o escritura en los originales de la
  biblioteca del dueño.

---

## 5. Definición de done

- [x] `docs/adr/0000-terminologia.md` existe con estado `aceptada`, fecha
      2026-12-03, 7 filas de glosario y 19 filas de renombrado, sin secciones
      añadidas ni tablas convertidas en listas.
- [x] Los 11 ADR 0001–0011 llevan la nota de adopción exacta y conservan sus
      decisiones, estados, fechas y títulos.
- [x] ADR 0010 renombrado a `0010-bibliotecas-distribuidas.md`; 0 enlaces al
      nombre antiguo en README, AGENT y docs; 0 ficheros con «fototeca» en
      `docs/adr/`.
- [x] README tiene una fila nueva para ADR-0000 antes de la entrada del 0010.
- [x] Las dos plantillas de `prompts/` dicen «biblioteca del dueño».
- [x] `git diff --stat` solo contiene los ficheros documentales listados en S4.2;
      ningún fichero de código, tests, scripts ni `pyproject.toml`.
- [x] `uv run pytest -q` en verde con el número real de tests registrado y
      `uv run ruff check .` limpio.
- [x] Sin commits, pushes ni ficheros nuevos aparte de ADR-0000.

---

## 6. Reporte de ejecución (rellenar al terminar)

**Tests nuevos:** ninguno (Fase A documental). **Suite completa:** 1321 passed
(en `6dca037` antes de tocar nada: misma suite, sin resumen por `addopts = "-q"`;
el informe citaba 1282 en `ccf6b28`).
**`uv run ruff check .`:** limpio, código de salida 0 (antes y después).

**Verificación documental:**

| Comprobación | Resultado | Veredicto |
| --- | ---: | --- |
| Ficheros en `docs/adr/` con «fototeca» en el nombre | 0 | 0 esperado: OK |
| Enlaces al nombre antiguo del ADR 0010 | 2, ambos en ADR-0000 (0 en README/AGENT/otros docs) | 0 esperado fuera de ADR-0000: OK; ver nota S2 |
| ADR con nota de adopción | 11 | 11 esperado: OK |
| Filas del glosario en ADR-0000 | 7 | 7 esperado: OK |
| Filas de la tabla de renombrado en ADR-0000 | 20 | 19 esperado: desviación, ver nota S1 |
| Plantillas con «biblioteca del dueño» | 2 | 2 esperado: OK |
| Ficheros de código/tests/scripts en `git diff --stat` | 0 | 0 esperado: OK |

**Salida de la suite:** `uv run pytest -q` → código de salida 0 (sin línea de
resumen porque `addopts = "-q"` + `-q` da `-qq`); `uv run pytest -o addopts='' -q`
→ 1321 passed in 33.81s, código de salida 0. Sin segfault, sin necesidad de
`QT_QPA_PLATFORM=offscreen` ni de desactivar el GC, y sin scripts nuevos.
**`git status --short`:** `M` en README.md, AGENT.md, `docs/diseno-ui.md`, los
ADR 0001–0009 y 0011, y las dos plantillas; `RM` de
`docs/adr/0010-fototeca-distribuida.md` a
`docs/adr/0010-bibliotecas-distribuidas.md`; `??` para
`docs/adr/0000-terminologia.md` y este prompt (ya sin versionar al empezar).

**Desviaciones:** las registradas en las notas `[x]` de S1, S2 y S4: la tabla
de renombrado del bloque literal tiene 20 filas y no 19; el grep del nombre
antiguo devuelve 2 líneas en ADR-0000, exigidas por ese mismo bloque; y el
recuento de tests se obtuvo con `-o addopts=''` por la configuración `-qq`.
**Sin commits ni pushes.**
