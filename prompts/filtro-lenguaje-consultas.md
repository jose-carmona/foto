# Informe — Lenguaje de consulta `filter` y filtrado en SQL

> **Plantilla de investigación y planificación.** Este documento **no ejecuta
> código**: produce evidencia, decisiones y un plan concreto que un prompt de
> ejecución (`_plantilla-ejecucion.md`) convertirá en tareas. Leer `AGENT.md` y
> `README.md` antes de empezar.

- **Fecha:** 2026-11-28
- **Ámbito:** `src/foto/ui/{commands,window,app,presentation,panels}.py`,
  `src/foto/storage/{catalog,tags}.py`, `src/foto/core/library.py`,
  `docs/diseno-ui.md`, `src/foto/resources/ayuda.md`, `README.md`, `AGENT.md`
  y la suite `tests/` (estado `6cbd7de`, 2026-11-27).
- **Estado:** informe / propuesta. No se ha modificado código de esta feature.
  **Coordinación cerrada el 2026-11-29** (§ 3 C.3–C.4, § 5.4, § 6 P10 y § 8):
  el feedback de ocupación usa el indicador de actividad definido en
  `prompts/indicador-actividad-ui.md`. El diagnóstico y las cifras de § 1 siguen
  siendo la línea base medida en `6cbd7de`.
- **Objetivo:** sustituir `:tag <nombre>` por `:filter` con un lenguaje de
  consulta sencillo (etiqueta, localización, texto, AND/OR y paréntesis) que
  filtre **en SQL** antes de materializar la biblioteca, de modo que en memoria
  solo quede el resultado; que `/` busque únicamente sobre ese resultado; que
  `filter off` restaure todas las fotos; y que la UI indique que está
  estableciendo el filtro. Umbral propuesto: con 25 000 fotos sintéticas y 500
  favoritas, `:filter #fav` materializa 500 objetos `Photo` (no 25 000) con
  latencia de consulta < 100 ms (mediana, a medir en Fase B).
- **Relacionado:** ADR 0006 (etiquetas y favoritos en el catálogo), ADR 0011
  (arranque progresivo), `docs/diseno-ui.md` §§ «Búsqueda» y «Línea de
  comandos», `prompts/_plantilla-investigacion-planificacion.md` y
  `prompts/_plantilla-ejecucion.md`.

> **Reglas de este tipo de prompt:** distinguir siempre lo **medido** de la
> **hipótesis** y de la **propuesta**; toda cifra lleva un comando reproducible
> y las decisiones pendientes llevan recomendación. Sin tocar originales ni la
> fototeca del dueño, sin dependencias nuevas, sin commits ni pushes.

---

## 0. Misión / resumen ejecutivo

Hoy `:tag <nombre>` es una capa de **presentación**: `PhotoWindow._apply_filter`
recorre todas las fotos ya materializadas y `presentation.photo_matches_tag_name`
decide visibilidad. La única optimización SQL es la fase 1 del arranque, donde
`Catalog.list_present_files(system_tag=...)` filtra `fav` antes de construir
objetos (`core.library.load_from_catalog`). La búsqueda `/` comparte
`PhotoWindow._matches_filter` con la etiqueta, pero su índice
(`presentation.build_search_index`) se construye sobre **toda** la biblioteca
cargada: una búsqueda nueva puede «resucitar» fotos ocultadas por una anterior.
No existe AND/OR, paréntesis, filtro por lugar o texto persistente, ni un estado
visual de «estableciendo filtro».

Se quiere un único comando `:filter` con un lenguaje de consulta que se
compile a SQL y reemplace la biblioteca en memoria por el resultado. Eso hace
que `/` quede acotado por construcción y que el coste de filtrar deje de crecer
con el tamaño de la biblioteca.

| ID | Hallazgo / palanca | Tipo | Prioridad | Esfuerzo | Riesgo |
| --- | --- | --- | --- | --- | --- |
| A1 | `:tag` filtra en memoria sobre la lista completa (`window.py:_apply_filter`, `presentation.py:photo_matches_tag_name`) | Feature | P0 | M | Medio |
| A2 | El único predicado SQL es `catalog.py:_SYSTEM_TAG_EXISTS_SQL`, acoplado a `system_tag=` y a la fase 1 `fav` | Feature | P0 | M | Alto |
| A3 | `/` busca sobre el índice de toda la biblioteca materializada, no sobre el subconjunto filtrado | Corrección semántica | P0 | S | Medio |
| A4 | No hay gramática, AST ni precedencia: hace falta un parser puro y sin Qt | Feature | P0 | M | Bajo |
| A5 | `filter off` no existe; hoy se quita el filtro repitiendo `:tag` o dejándolo vacío | Feature | P0 | XS | Bajo |
| A6 | El feedback de carga es solo `StatusBar.set_pinned` + `PhotoWindow.set_library_loading` (sin spinner, por diseño) | Feature | P1 | S | Bajo |
| A7 | El contrato `COMMANDS` ↔ documentación es bidireccional y la tabla se parsea con `,` y `/` como separadores | Corrección de contrato | P0 | S | Alto |
| A8 | `%madrid` puede resolverse desde `photos.place_*` sin red, pero el significado «GPS/radio» está sin decidir | Decisión de producto | P1 | M | Alto |

**Regla de trabajo propuesta:** gramática pura → compilación SQL → integración
en UI; reutilizar el worker y la cancelación del arranque progresivo en lugar
de crear un segundo camino de carga; medir con catálogo sintético antes de
afirmar mejoras de rendimiento. Los IDs son etiquetas; la prioridad real es la
columna `Prioridad`.

---

## 1. Estado actual, evidencia y método

**Método:** revisión estática del árbol en `6cbd7de` más conteo y ejecución
parcial de la suite. **No se ha perfilado** una biblioteca real ni se han
medido latencias de consulta: toda cifra de rendimiento de este informe es una
**hipótesis** explícita, no una medición.

**Comandos reproducibles:**

```sh
git status --short
git log -1 --format='%H %ad' --date=short
QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q \
  | awk '/^tests\/.*: [0-9]+$/ {s+=$NF} END {print "tests colectados:", s}'
QT_QPA_PLATFORM=offscreen uv run pytest -q \
  tests/test_ui_commands.py tests/test_ui_search.py tests/test_ui_tags.py \
  tests/test_presentation.py tests/test_catalog_system_tag_filter.py
rg -n 'tag|filter|set_pinned|set_library_loading' src/foto/ui src/foto/storage/catalog.py
```

**Línea base medida / comprobada:**

| Métrica | Valor | Condición |
| --- | ---: | --- |
| Tests colectados | 1254 | `pytest --collect-only -q`, `6cbd7de` |
| Subconjunto relevante (UI comandos, búsqueda, tags, presentación, filtro SQL) | en verde | `offscreen`, 5 ficheros, sin crash |
| Árbol de trabajo | limpio | `git status --short` vacío |
| Comandos en `ui.commands.COMMANDS` | 8 | `q`, `quit`, 3 `:sort`, `tag`, `locations`, `help` |
| Predicados SQL de filtrado en `catalog.py` | 1 | `_SYSTEM_TAG_EXISTS_SQL`, solo etiqueta de sistema (`fav`) |
| Funciones de matching en memoria | 2 | `photo_matches_tag_name`, índice `needle in documento` |

**Desglose / evidencia principal:**

| Operación | Origen (`fichero.py:function`) | Detalle |
| --- | --- | --- |
| Registro del comando | `src/foto/ui/commands.py:COMMANDS` | `Command("tag", "filtrar por etiqueta (:tag <nombre>)")`; no hay `filter` |
| Despacho | `src/foto/ui/window.py:PhotoWindow._run_command` | reconoce `tag` / `tag ` y delega en `_handle_tag_command` |
| Estado del filtro | `PhotoWindow.__init__`, `_set_tag_filter`, `_deactivate_tag_filter` | `_tag_filter: str \| None`, normalizado, no persistente; pinned `etiqueta: …` |
| Aplicación | `PhotoWindow._apply_filter`, `_matches_filter` | AND entre búsqueda y etiqueta; recorre todos los ítems, incluidos ocultos |
| Matching de etiqueta | `src/foto/ui/presentation.py:photo_matches_tag_name` | nombres normalizados, estados `confirmed`/`suggested`; `rejected` no filtra |
| Resolución de etiqueta | `presentation.py:find_tag_in_catalog`, `storage/tags.py:normalize_tag_name` | vocabulario exacto; NFC + `casefold` + colapso de espacios, **sin plegar acentos** |
| Búsqueda `/` | `PhotoWindow._open_search`, `_commit_search`, `_cancel_prompt`, `StatusBar.open_search` | incremental en cada pulsación, `Enter` confirma, `Esc` restaura la confirmada |
| Documento de búsqueda | `presentation.py:photo_search_text`, `build_search_index`, `prepare_photos` | nombre, fecha, cámara, objetivo, ISO, lugar, réplicas, hash y etiquetas visibles |
| Carga desde catálogo | `src/foto/ui/app.py:load_library_phases`, `LibraryLoadWorker.load`, `_library_snapshot`, `_photos_from` | una conexión `mode=ro`, dos fases, `should_continue` → `LibraryLoadCancelled` |
| Materialización | `src/foto/core/library.py:load_from_catalog` | `catalog.list_present_files(system_tag=...)`, agrupa por hash, recorta **antes** de construir `Photo` |
| SQL disponible | `storage/catalog.py:_PRESENT_FILES_FROM`, `_SYSTEM_TAG_EXISTS_SQL`, `list_present_files`, `has_system_tag` | `FROM files JOIN locations JOIN photos WHERE f.status='present' AND loc.state='active'` |
| Lugar en el catálogo | `photos.place_country`, `place_state`, `place_city`, `place_municipality`, `place_display_name`, `place_address_json`; `gps_latitude`, `gps_longitude`; `geocode_cells` | no hay consulta `LIKE`/FTS para filtrar por lugar |
| Poblado por lotes | `PhotoWindow._populate_grid`, `_populate_range`, `_populate_next_batch` (500) | es UI, no SQL; mantiene filtro a medio populate |
| Recuentos | `PhotoWindow._update_counts`, `StatusBar.set_counts` | `{visible} de {total}`, total = global del catálogo |
| Feedback de carga | `PhotoWindow.set_library_loading`, `_update_empty_state`, `StatusBar.set_pinned` | texto «Cargando el catálogo…»; sin spinner ni animación |
| Contrato docs↔comandos | `tests/test_ui_documented_features.py:_documented_commands`, `_command_names` | paridad bidireccional; separa celdas por `,` y `/` |

Citar siempre por nombre de función además de por línea: las líneas son una
foto y se desplazan.

**Limitaciones:** sin biblioteca de 25 000 fotos no se puede medir ni el
ganado de memoria ni la latencia; `offscreen` no reproduce Wayland; el
comportamiento de `LIKE` con acentos y mayúsculas no está verificado en el
catálogo real. Estas tres cosas se miden en Fase B antes de aceptar umbrales.

---

## 2. Diagnóstico

**Cadena causal.** El filtro actual se paga *después* de materializar: para
filtrar hay que haber construido antes los `Photo`, el `_search_index`, los
ítems de la rejilla y las miniaturas. Por eso (i) `/` ve toda la biblioteca y
puede encontrar fotos ocultadas por una búsqueda previa —`_apply_filter`
recorre también los ocultos—, (ii) el recuento «X de N» usa el total global, y
(iii) quitar el filtro no cuesta casi nada pero ponerlo no ahorra trabajo. La
única excepción, `fav` en la fase 1, ya demuestra que el camino SQL funciona:
está implementado en `catalog.list_present_files(system_tag=...)` y
`core.library.load_from_catalog(system_tag=...)`, y es el patrón a generalizar.

**Síntoma vs. causa raíz.** El síntoma es «el filtro no reduce memoria»; la
causa es que `_set_tag_filter` solo llama a `_apply_filter` (visibilidad), no
reconstruye `self.photos`. Cambiar la visibilidad no libera objetos. Para
cumplir el objetivo hay que recargar desde SQL al cambiar el filtro y, por
tanto, sincronizar worker, populate por lotes, índice de búsqueda, cachés de
filas visibles, selección, recuentos y pinned.

**Prototipos probados sin tocar el repositorio:** ninguno todavía. Antes de
elegir entre `LIKE` sobre columnas y FTS5, o entre consulta síncrona y worker,
medir con un catálogo sintético (§ 4). No se adopta FTS5 sin evidencia: exige
migración de esquema y una dependencia de SQLite que hoy no se usa.

**Matiz de semántica.** Un predicado sobre `files.rel_path` filtraría
*réplicas*, no fotos: una misma foto con dos apariciones podría coincidir en
una y no en otra. El filtro debe aplicarse al hash, usando `EXISTS`/subconsultas
sobre `files` cuando el término hable de ruta o ubicación, y manteniendo una
sola fila por `photo_hash` como ya hace `load_from_catalog`.

---

## 3. Propuesta concreta por fases

> Cada punto indica fichero, función y cambio exacto. Las fases condicionadas
> se marcan como tal y exigen autorización explícita. **Precondición de la
> Fase A:** el product owner aprueba la gramática mínima (§ 6, decisiones D1–
> D5) y se escribe el ADR que sustituye el contrato de filtrado en memoria de
> ADR 0006 (nuevo ADR 0012 propuesto, § 8).

### Fase A — Gramática y AST sin Qt (impacto: habilita todo lo demás)

**A.1 — Módulo puro de consulta.** En `src/foto/core/filter_query.py` (nuevo,
sin Qt): dataclasses `frozen` para `TagTerm`, `LocationTerm`, `TextTerm`,
`And`, `Or` y `parse_filter(text: str) -> FilterExpr`. `off` se reconoce como
comando, no como término. Normalización de nombres reutiliza
`storage.tags.normalize_tag_name` (ya hay precedente: `core.library` importa
`storage.tags`).

**A.2 — Tokenización y precedencia.** Tokens: `#tag`, `%lugar`, `/texto/`,
`(`, `)`, espacio (AND), coma (OR). Regla propuesta: **AND enlaza más fuerte
que OR**; los paréntesis fuerzan el orden. `#david, #eva #fav` ⇒
`Or(Tag(david), And(Tag(eva), Tag(fav)))`. La coma y los paréntesis **dentro**
de `/.../` son texto literal; `normalize_tag_name` se aplica solo a `#`/`%`.

**A.3 — Errores con posición.** `FilterSyntaxError` con mensaje en español y
offset del token (`falta ')' en la posición 12`, `/texto/ sin cerrar`). El
prompt nunca crea etiquetas nuevas, igual que hace hoy
`_handle_tag_command` con `find_tag_in_catalog`.

**A.4 — Tests puros.** `tests/test_filter_query.py` (sin Qt): precedencia,
paréntesis anidados, AND/OR, normalización, textos con espacios, errores y
`off`. Sin tocar la UI.

**Impacto esperado (fase A sola):** ningún cambio visible; gramática
determinista y testeable sin pantalla.

### Fase B — Compilación a SQL y API de catálogo (impacto: filtrado antes de materializar)

**B.1 — Compilador.** En `src/foto/storage/filter_sql.py` (nuevo, sin Qt):
`compile_filter(expr: FilterExpr) -> tuple[str, list[object]]`. Genera un
fragmento `WHERE` con **parámetros ligados** (`?`), nunca interpolación:
`EXISTS (SELECT 1 FROM photo_tags pt JOIN tags t ... WHERE pt.photo_hash = p.hash
AND pt.status IN ('confirmed','suggested') AND t.name_normalized = ? ...)` para
`#`, predicados sobre `photos.place_*` para `%`, y `LIKE ?` sobre una lista
**explícita** de columnas para `/texto/`. Escapar `%` y `_` del texto del
usuario. Etiquetas visibles = `confirmed`/`suggested`, igual que
`presentation.TAG_VISIBLE_STATUSES`.

**B.2 — API generalizada.** En `src/foto/storage/catalog.py`:
`Catalog.list_present_files(system_tag=None, filter_expr=None)` y
`Catalog.count_present_photos(filter_expr=None)`. `filter_expr` se compila con
B.1 y se concatena a `_PRESENT_FILES_SELECT` / `_PRESENT_FILES_FROM` antes de
`_PRESENT_FILES_ORDER`; `system_tag=` se conserva como envoltorio
retrocompatible durante la transición y se retira cuando el arranque use
`filter_expr`. `_PRESENT_COUNT_SQL` ya cuenta con `COUNT(DISTINCT f.photo_hash)`:
solo hay que añadirle el mismo fragmento de filtro para que «N de M» use el
mismo conjunto.

**B.3 — Propagación.** En `src/foto/core/library.py:load_from_catalog` aceptar
`filter_expr` además de `system_tag`, manteniendo el recorte de `grouped`
**antes** de construir `Photo` y la guardia `should_continue`. En
`src/foto/ui/app.py:load_library_phases`, `_library_snapshot`, `_photos_from` y
`LibraryLoadWorker.load`, sustituir el booleano `use_fav` por una expresión de
filtro. La fase 1 del arranque se expresa como `parse_filter("#fav")` para no
tener dos caminos: conserva la carga ligera y el worker de dos fases.

**B.4 — Localización y texto.** `%madrid` contra `place_city`,
`place_municipality`, `place_state`, `place_country`, `place_display_name` y
`place_address_json` (sin red, coherente con el principio «sin red por
defecto»). `/texto/` contra la lista de columnas que hoy alimenta
`presentation.photo_search_text` (nombre, ruta relativa, cámara, objetivo,
fecha, lugar, hash, nombres de etiquetas). Si el texto menciona rutas, usar
`EXISTS` sobre `files` para no filtrar réplicas.

**B.5 — Tests SQL.** `tests/test_filter_query_sql.py` (sin Qt): uno por tipo
de término, composición AND/OR, precedencia, inyección (comillas, `%`, `_`),
una foto con dos réplicas, `rejected` excluido, recuento distinto por hash.
`tests/test_catalog_system_tag_filter.py` se amplía, no se reescribe.

**Impacto esperado (fase B sola, hipótesis):** el número de objetos `Photo`
construidos pasa de «todos» a «los que cumplen el filtro». Medir en § 4 antes
de darlo por bueno.

### Fase C — Integración en UI, `/` y feedback (impacto: comportamiento visible)

**C.1 — Vocabulario.** `src/foto/ui/commands.py:COMMANDS`: retirar
`Command("tag", …)`, añadir `Command("filter", "filtrar fotos …")` y
`Command("filter off", "quitar el filtro")`. La segunda entrada es necesaria
porque `tests/test_ui_documented_features.py:_command_names` parsea cada celda
de la tabla como un nombre de comando completo.

**C.2 — Despacho.** `PhotoWindow._run_command`: reconocer `filter` /
`filter ` y delegar en un nuevo `_handle_filter_command(argument)`. Este llama
a `core.filter_query.parse_filter`, valida etiquetas contra `tag_catalog` como
hoy hace `_handle_tag_command`, y dispara la recarga. `:tag` deja de existir;
si el product owner aprueba un alias temporal (P11), se documenta como
transición con fecha de caducidad.

**C.3 — Recarga en segundo plano.** `PhotoWindow` guarda `_filter_expr` en
lugar de `_tag_filter`. Al cambiar el filtro se relanza la consulta con el
patrón de `LibraryLoadWorker.load` (señales `loaded`/`complete`/`failed` y
`should_continue`). `Esc` o un nuevo `filter` cancelan la consulta en curso;
el worker accidentado lanza `LibraryLoadCancelled` y no muestra resultados
parciales. Al terminar se reemplazan `self.photos`, `_search_index`,
`_grid_items`, `_visible_keys_cache`, `_visible_positions_by_key`, selección,
`_total_count` y pinned. `set_photos`, `append_photos` y
`_finish_two_phase_startup` se ajustan para no revivir el filtro anterior.

La recarga se registra en el `ActivityTracker` ya existente
(`src/foto/ui/activity.py`, inyectado como `MainWindow.activity` en
`PhotoWindow`): `begin("filter")` justo antes de lanzar la consulta y
`end("filter")` en `loaded`/`complete`/`failed` y en la cancelación por `Esc`
o nuevo `filter`. `begin` es idempotente, `end` de un token desconocido no hace
nada y el apagado global (`clear()`) también libera este token: la recarga no
debe añadir transiciones espurias ni crear un segundo registrador, hilo o
temporizador. Es el token `"filter"` reservado en § 3 C.5 de
`prompts/indicador-actividad-ui.md`.

**C.4 — Estado «estableciendo filtro».** Antes de lanzar la consulta:
`StatusBar.set_pinned("estableciendo filtro…")` y, si la rejilla queda vacía,
`PhotoWindow.set_library_loading(True)` para que `_update_empty_state` muestre
el texto de carga. Al terminar, pinned = `filtro: <expresión>`; en error,
`StatusBar.show_error`. La señal visual de ocupación la da el indicador de
actividad de la barra de estado (subsección «Indicador de actividad» de
`docs/diseno-ui.md` y `prompts/indicador-actividad-ui.md`): el token `"filter"`
de C.3 lo enciende mientras consulta y lo apaga en resultado, error y
cancelación, sin texto visible nuevo; con movimiento reducido queda el glifo
estático. La prioridad de capas de `StatusBar._apply_message_text`
(error > mensaje > ayuda > pinned) se conserva y `refresh_right` no se toca.

**C.5 — `/` acotado.** Al materializar solo el resultado filtrado,
`presentation.build_search_index` se construye sobre ese conjunto y
`_apply_filter` ya no puede encontrar fotos fuera de él. Se mantiene el AND
con la búsqueda confirmada (`search_text`) y el término `/texto/` del filtro.
`StatusBar.set_counts` mostrará «N de M» con M = total del catálogo y N =
visibles bajo filtro+búsqueda (decisión D8).

**C.6 — `filter off`.** Equivale a `filter_expr = None`: recarga todas las
fotos sin filtro y restaura el orden canónico, con el mismo feedback de C.4.
`:filter` sin argumento hace lo mismo (consistente con el `:tag` actual).

**C.7 — Documentación y contrato.** `src/foto/resources/ayuda.md` y
`docs/diseno-ui.md`: sustituir `:tag` por `:filter` / `:filter off` **en la
tabla de comandos** y añadir una subsección nueva «Lenguaje de consulta» con
la gramática y ejemplos (fuera de la tabla: `_command_names` separa por `,`
y `/` y no entiende `#david, #eva`). Actualizar `README.md`, `AGENT.md`,
ADR 0006 y el texto de estado vacío de `_update_empty_state`.

**C.8 — Tests de UI.** Reescribir los que llaman literalmente
`_run_command("tag …")` en `tests/test_ui_tags.py`, `test_ui_progressive.py`,
`test_ui_two_phase_startup.py`, `test_ui_locations.py` y
`test_ui_documented_features.py`. Añadir cobertura de pinned «estableciendo
filtro…», de `off`, de `/` acotado y de cancelación.

**Impacto esperado (fase C):** el cambio pedido queda completo y medible; es
el único punto con cambios visibles de texto y teclas.

### Fase D — Condicionada: posibilidades a aprobar por el product owner

Solo si el product owner aprueba explícitamente una o varias props de § 6.
**Requiere autorización explícita**; no se ejecuta en el prompt de las fases
A–C. Cada propuesta llevará su propio ADR o enmienda y su prompt de ejecución.

---

## 4. Impacto estimado e hipótesis a medir

| Métrica | Hoy | Tras A+B | Tras A+B+C | Naturaleza |
| --- | ---: | ---: | ---: | --- |
| Objetos `Photo` en memoria con `#fav` (25 000 fotos / 500 favoritas) | 25 000 | 500 | 500 | **Estimación** (no medida) |
| Latencia de la consulta filtrada | n/a | < 100 ms (mediana) | < 100 ms | **Hipótesis** |
| Coincidencias de `/` fuera del filtro | posibles | imposibles | imposibles | Diseño, verificable por test |
| Comandos documentados | 8 | 8 (+ `filter off`) | 8 (+ `filter off`) | Medido / propuesto |

**Protocolo de medición:** catálogo sintético fuera del repo (`/tmp`), 25 000
filas `photos`/`files` con 500 `fav`, 5 repeticiones, mediana y p95 (no solo el
mínimo), mis plataformas objetivo (Omarchy/Wayland y macOS), arranque frío y
caliente. Comparar siempre contra cifras medidas, nunca contra la estimación
de este informe.

| Hipótesis | Cómo medir | Criterio para aceptarla |
| --- | --- | --- |
| El filtro SQL reduce la memoria materializada | contar `len(window.photos)` antes/después de `:filter #fav` sobre el banco sintético | 500 (o el número exacto de favoritas), nunca 25 000 |
| `LIKE` sobre `place_*` es suficiente para `%madrid` | comparar resultados contra el filtro en memoria sobre el mismo banco | mismos hashes, sin falsos negativos por acento (o decisión D6) |
| El worker mantiene la UI fluida | medir tiempo hasta el pinned «estableciendo filtro…» y hasta el resultado | el primer texto aparece antes de que termine la consulta; `Esc` cancela |
| `/` queda acotado | test con dos fotos, una fuera del filtro, nombre común | la foto filtrada nunca aparece en los resultados de `/` |

---

## 5. Criterios de aceptación

1. `:filter #david, #eva`, `:filter #david #fav` y `:filter #david %milan`
   producen exactamente los conjuntos descritos por el product owner; los
   paréntesis respetan la precedencia aprobada en D1.
2. `:filter /texto/` encuentra el texto en nombre, ruta, cámara, metadatos y
   lugar de las fotos filtradas; `filter off` y `:filter` sin argumento
   restauran todas las fotos y el orden canónico.
3. Las fotos se filtran en SQL **antes** de construir `Photo` (comprobado con
   el contador de materialización del § 4); `/` no puede alcanzar fotos fuera
   del filtro.
4. La UI muestra «estableciendo filtro…» mientras consulta y el resultado o el
   error en cuanto termina; el indicador de actividad enciende con el token
   `"filter"` y se apaga en resultado, error y cancelación; `Esc` cancela sin
   resultados parciales.
5. El arranque con favoritas sigue igual de ligero (ADR 0011, dos fases) y
   `f` conmuta `fav` con escritura inmediata (ADR 0006).
6. Contrato `COMMANDS` ↔ ayuda ↔ `docs/diseno-ui.md` en verde en los dos
   sentidos; ningún rastro de `:tag` salvo el alias que se apruebe en P11.
7. `uv run pytest` (1254 tests más los nuevos) y `uv run ruff check .`
   completos; sin dependencias nuevas; sin tocar originales, sin cambios de
   esquema del catálogo salvo los aprobados en un ADR nuevo.

---

## 6. Decisiones cerradas y abiertas

### Decisiones que el ADR debe cerrar antes de escribir código

| # | Decisión | Recomendación | Alternativa descartada |
| --- | --- | --- | --- |
| D1 | Precedencia de AND/OR | AND (espacio) antes que OR (coma); paréntesis mandan | Evaluación estricta izquierda→derecha: sorprende en `#david, #eva #fav` |
| D2 | Lugar de la gramática | `core/filter_query.py`, puro, sin Qt; SQL en `storage/filter_sql.py` | Parser en `ui/`: rompe «la UI no contiene lógica de negocio» |
| D3 | Vocabulario de etiquetas | validar contra `tag_catalog` como hoy; el filtro nunca crea etiquetas | crear etiquetas al escribirlas: cambia la semántica de ADR 0006 |
| D4 | Estados de etiqueta | `confirmed` + `suggested` cuentan; `rejected` no | contar `rejected`: rompe paridad con `photo_matches_tag_name` |
| D5 | Ámbito de `%` | `place_*` del catálogo, sin red | geocodificar el token con Nominatim: rompe «sin red por defecto» |
| D6 | Acentos | plegar acentos también en la comparación SQL | `normalize_tag_name` actual no los pliega: `%malaga` no encontraría «Málaga» |
| D7 | Texto `/texto/` | lista explícita de columnas con `LIKE` y escape de `%`/`_` | FTS5: exige migración de esquema sin evidencia de necesidad |
| D8 | Recuentos | «N de M» = visibles bajo filtro+búsqueda de M = total del catálogo | M = total filtrado: pierde contexto de biblioteca |
| D9 | Cancelación | `Esc` o nuevo `filter` cancelan la consulta en curso | encolar filtros: varias consultas seguidas, estado confuso |

### Propuestas a explorar — **pendientes de aprobación del product owner**

Ninguna está incluida en las fases A–C. Cada fila es una posibilidad de la
misma filosofía (lenguaje de consulta + SQL + feedback) que debe aprobarse
antes de escribir código. La recomendación es la primera opción cuando se
indica.

| # | Posibilidad | Recomendación y coste | Por qué necesita decisión |
| --- | --- | --- | --- |
| P1 | **Negación**: `-#tag`, `!#tag` o `NOT (...)` | `-#tag` (prefijo corto, compatible con el teclado); Fase D, coste S | cambia la gramática y el compilador SQL (`NOT EXISTS`) |
| P2 | **Comodines y comillas**: `#dav*`, `#"cumpleaños 2024"` | comillas para espacios ya en A.2; comodines en Fase D, coste S | `LIKE` con comodines interactúa con la normalización y D6 |
| P3 | **Rangos y comparaciones**: `date:2024-06`, `date:2024..2025`, `iso>1600`, `camera:Canon` | Fase D, coste M; empieza por `date:` y `camera:` | amplía el lenguaje a typed predicates; define nombres y formatos |
| P4 | **Localización real por GPS**: `%@40.42,-3.70#5km` | mantener `%madrid` como texto de lugar y añadir radio como Fase D, coste L | hoy hay `gps_latitude/longitude` y celdas; exige decidir si se calcula distancia en SQL y si se permite red |
| P5 | **Filtros guardados**: `filter save @nombre`, `filter @nombre` | Fase D, coste M; persistir en `config.toml` o en el catálogo | introduce persistencia nueva; hoy `_tag_filter` es solo de sesión |
| P6 | **Recordar el último filtro al arrancar** | no persistir por defecto; `fav` sigue siendo el único filtro inicial | `filter off` dice «trae todas las fotos»; choca con el arranque con `fav` |
| P7 | **`filter off` permanente** (desactiva `fav` también en futuros arranques) | no: `off` afecta solo a la sesión | cambia el contrato de arranque ligero del ADR 0011 |
| P8 | **Unificar `/` con `/texto/`**: que `/` edite el término de texto del filtro | mantener `/` incremental y `filter /texto/` persistente, ambos en AND | `/` es un modo con `Esc`/`Enter`; mezclarlos rompe `docs/diseno-ui.md` § Modos |
| P9 | **Autocompletado contextual con `Tab`** de etiquetas, lugares y cámaras | Fase D, coste S; reutilizar `tag_catalog` y `place_*` | `StatusBar._complete` hoy solo completa `COMMANDS` |
| P10 | ~~**Indicador persistente más rico**: `filtro: #david, #eva · 12 de 25 000`~~ | **Cerrada el 2026-11-29 a favor del indicador de actividad** de `prompts/indicador-actividad-ui.md`: se conserva el pinned tal cual y la ocupación la señala el badge de cinco cuadrados con el token `"filter"` (§ 3 C.3–C.4). Sin coste adicional. | resuelta: no se amplía el texto fijado ni se añade un widget nuevo; la decisión ya está tomada en la feature de actividad |
| P11 | **Retirada total de `:tag`** vs alias de transición | retirada total; test estilo `test_ui_retired_features.py` sobre `":tag"` | rompe hábitos y documentación; decide si hace falta periodo de gracia |
| P12 | **Cambiar `f` bajo `#fav`**: ¿la foto desaparece al desfavoritarla? | sí, recarga inmediata; coherente con «solo hay fotos del filtro en memoria» | hoy `_apply_photo_update` revalida y reaplica sobre la lista completa |
| P13 | **Etiquetas por tipo**: `#person:eva`, `#place:madrid`, `#free:david` | taxonomía plana por ahora (`#eva`): coherente con ADR 0006 | las fotos importadas de Apple traen etiquetas `person`; puede haber ambigüedad de nombres |
| P14 | **Múltiples filtros apilados** (`filter #david` y luego `filter #fav`) | sustituir, no apilar; `off` limpia | apilar exige definir AND entre filtros y cómo se retira uno |

**Nota de cierre (2026-11-29):** P10 queda resuelta por la feature «Indicador de
actividad en segundo plano en la UI» (`prompts/indicador-actividad-ui.md`, Fase C
cerrada): la señal de trabajo en curso es el indicador de la barra de estado, no
un pinned más rico. No se amplía el texto fijado. Las propuestas restantes
P1–P9 y P11–P14 siguen pendientes de aprobación.

---

## 7. Riesgos y mitigaciones

| Riesgo | Mitigación | Cómo se verifica |
| --- | --- | --- |
| Romper el arranque en dos fases y la carga ligera de `fav` (ADR 0011) | expresar `fav` como `parse_filter("#fav")` y conservar `should_continue`/`LibraryLoadCancelled` | tests `test_ui_two_phase_startup.py` y `test_ui_progressive.py` |
| Romper el contrato docs↔comandos por la sintaxis con `,`, `/` y `#` | documentar la gramática fuera de la tabla de comandos; `COMMANDS` incluye `filter off` | `test_ui_documented_features.py` en verde |
| Filtrar réplicas en vez de fotos | `EXISTS`/subconsultas por `photo_hash`; `COUNT(DISTINCT f.photo_hash)` | test de foto con dos apariciones |
| Inyección o falsos positivos por `LIKE` | parámetros ligados y escape de `%`/`_` | test de comillas y comodines del usuario |
| Acentos: `%malaga` ≠ «Málaga» | decidir D6 y normalizar en SQL con la misma regla que en memoria | comparación SQL vs filtro en memoria sobre banco sintético |
| Consultas lentas en UI | worker con `should_continue`, pinned inmediato, sin bloqueo | medición de latencia hasta el pinned y hasta el resultado |
| Pérdida de selección/scroll/foco al recargar | reutilizar `_restore_search_origin` y la lógica de `_set_tag_filter` | tests de navegación y de `Esc` |
| `:tag` queda en ADRs/README sin nadie lo use | actualizar todas las referencias listadas en § 3 C.7 | `rg -n ':tag' README.md AGENT.md docs src` |

---

## 8. Orden de ejecución recomendado

1. **ADR 0012 (nuevo) o enmienda de ADR 0006** — cierra D1–D9 y registra qué
   propuestas P1–P14 se aprueban. Sin esto no se escribe código.
2. **Fase A** (`A.1`–`A.4`) → prompt de ejecución `prompts/ejecutar-filter-gramatica.md`.
   Gramática y AST puros; es la pieza que más barato es corregir.
3. **Fase B** (`B.1`–`B.5`) → `prompts/ejecutar-filter-sql.md`, con el banco
   sintético y las cifras del § 4 adjuntas al reporte. Aquí se cumple el
   objetivo «filtrar desde SQL antes de materializar».
4. **Fase C** (`C.1`–`C.8`) → `prompts/ejecutar-filter-ui.md`: comando, recarga,
   `/` acotado, feedback y documentación. Es el único cambio visible.
5. **Fase D** — solo con aprobación explícita, un prompt por propuesta
   aprobada, en este orden sugerido: P9 → P1 → P2 → P3 → P11 → P5 →
   P12 → P13 → P4 → P6/P7/P8 (estas últimas cambian contrato de arranque o
   de modos y exigen revisar ADR 0011 y `docs/diseno-ui.md`). P10 ya está
   cerrada (2026-11-29, véase § 6) por la feature del indicador de actividad.

**Qué no refactorizar ahora:** migrar widgets a MVC, añadir FTS5 ni otra
dependencia, cambiar el esquema del catálogo, tocar el indexador ni las fases
`geocode`/`apple-import`, reordenar globalmente en el arranque, ni añadir
botones o spinners para compensar el teclado.

---

## 9. Entregable

Este fichero queda como registro de la investigación y de las propuestas
sometidas al product owner. El código se ejecuta **únicamente** mediante
prompts de ejecución autocontenidos que lo citan por sección (§ 8). El informe
no se convierte en registro de tareas ejecutadas y **no autoriza por sí solo**
las propuestas P1–P9 y P11–P14: la aprobación se registra en el ADR 0012 (o en
la enmienda del ADR 0006) antes de escribir cada prompt de ejecución. La
coordinación con la feature del indicador (P10, § 3 C.3–C.4) quedó cerrada el
2026-11-29 sin autorizar ninguna otra propuesta.
