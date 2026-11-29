# Prompt — Ejecutar Fase B: compilación SQL y API de catálogo de `filter`

> Prompt autocontenido y ejecutable por un agente. Cubre **solo** las tareas
> **B.1–B.5** del informe [`filtro-lenguaje-consultas.md`](filtro-lenguaje-consultas.md)
> (§§ 0, 1, 2, 3 «Fase B», 4, 5, 6, 7 y 8). Parte de que la Fase A está
> ejecutada y commiteada en `431e98f` (`prompts/ejecutar-filter-gramatica.md`):
> `src/foto/core/filter_query.py`, los helpers de plegado de
> `src/foto/storage/tags.py` y la enmienda de `docs/adr/0006-etiquetas.md` ya
> existen. Parte de que D1–D9 y P1–P14 están cerrados por el product owner
> (§ 6, 2026-11-29), de que P1–P5 y P9 quedan diferidos sin autorización, de que
> P10 quedó resuelta por el indicador de actividad y de que P6–P8 y P11–P14 se
> implementan en A–C. La enmienda de ADR 0006 es la precondición de § 8 y ya
> está registrada: **no se crea ADR 0012 ni se edita ADR 0011**.
> **No reescribas ese contrato: este prompt lo consume y lo extiende.**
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
| S1 | B.1: `src/foto/storage/filter_sql.py` (compilador puro, sin Qt) | Hecho (2026-11-29) |
| S2 | B.2: API de `Catalog` (`filter_expr` en lista y recuento) | Hecho (2026-11-29) |
| S3 | B.3: propagación por `core/library.py` y `ui/app.py`; arranque `#fav` | Hecho (2026-11-29) |
| S4 | B.4 y B.5: tests SQL, acentos, réplicas, inyección y textos | Hecho (2026-11-29) |
| S5 | Verificación: flag `--filter-sql` del bench y medición del § 4 | Hecho (2026-11-29) |
| S6 | Suite completa, `ruff` y reporte | Hecho (2026-11-29, con incidencia de Qt documentada) |

---

## 0. Misión

Estado medido del que se parte (informe § 1 y reporte de la Fase A; árbol
`431e98f`):

| Operación | Coste / valor medido | Dónde ocurre hoy |
| --- | ---: | --- |
| Tests colectados | 1290 (1282 previos + 8 de la Fase A) | `uv run pytest --collect-only -q`, `offscreen` |
| Predicados SQL de filtrado | 1 | `storage/catalog.py:_SYSTEM_TAG_EXISTS_SQL` (solo `fav`, `kind='system'`) |
| Funciones de matching en memoria | 2 | `ui/presentation.py:photo_matches_tag_name` e índice `needle in documento` |
| Módulos de compilación SQL del filtro | 0 | no existe `storage/filter_sql.py` |
| Parámetros `filter_expr` en la API de catálogo | 0 | `list_present_files` y `count_present_photos` sin él |
| Objetos construidos al filtrar `fav` | todos | `core/library.py:load_from_catalog` recorta `grouped` solo para `system_tag` |
| Latencia de la consulta filtrada | no medida | no hay predicado SQL generalizado que medir |

**Objetivo de este prompt:** añadir un compilador puro de `FilterExpr` a SQL con
parámetros ligados y una API de catálogo que filtre **antes** de construir
`Photo`, propagarla por la carga y dejar el arranque con favoritas expresado
como `parse_filter("#fav")` con la misma semántica de siempre, **sin ningún
cambio visible**: mismos comandos (`:tag` sigue existiendo), teclas, textos,
recuentos, orden y señales del worker. Al terminar la Fase B todavía no hay
comando `:filter`, pinned «estableciendo filtro…», token `"filter"` ni `/`
acotado: eso es la Fase C.

**Cifras de partida para comparar** (`scripts/bench_arranque.py`, banco
sintético de 25 000 fotos con 500 favoritas, `--repeticiones 5`, `offscreen`):
no hay cifra medida de la consulta filtrada porque hoy no existe; la línea base
que S5 debe medir en la misma ejecución es la carga sin filtro (25 000 objetos)
y el camino actual `system_tag='fav'` (500 objetos). El informe § 4 **estima**
500 objetos y **hipótesis** de latencia < 100 ms (mediana): son hipótesis, no
cifras medidas. **Compara contra lo medido en S5, nunca contra la estimación
del informe.**

---

## 1. Lectura obligatoria antes de tocar código

1. `AGENT.md` — reglas no negociables: originales intactos, sin Qt en
   `core/`/`storage/`, sin dependencias nuevas, sin `git commit`/`push` sin
   permiso, identificadores en inglés, docstrings y textos en español.
2. `README.md` — alcance, arquitectura y roadmap. Aunque esta fase no cambia la
   UI, confirma que el visor sigue siendo visualización y metadatos.
3. `prompts/filtro-lenguaje-consultas.md` — §§ 0, 1, 2, 3 (Fase B), 4, 5, 6, 7
   y 8. Es el contrato; **no lo edites**.
4. `prompts/ejecutar-filter-gramatica.md` — en particular § 2 (API del AST y del
   plegado) y § 6 (reporte con la nota del segfault de Qt). Es la precondición
   ejecutada; consume su contrato, no lo modifiques.
5. `prompts/indicador-actividad-ui.md` § 3 C.5 y
   `prompts/ejecutar-indicador-actividad-fase-a.md` — solo para confirmar que el
   token `"filter"` y el pinned «estableciendo filtro…» son de la Fase C y que
   esta fase **no** toca `ActivityTracker`.
6. `docs/adr/0006-etiquetas.md` — nota de enmienda de 2026-11-29 y Decisiones 4,
   5, 6, 11 y 13. **No se modifica** en este prompt; documenta cualquier
   extensión del contrato en los docstrings del código. ADR 0011 queda intacto.
7. Código real, localizando por **nombre de función** (las líneas son una foto y
   pueden desplazarse):
   - `src/foto/core/filter_query.py`: `TagTerm`, `LocationTerm`, `TextTerm`,
     `And`, `Or`, `FilterExpr`, `FilterSyntaxError` y `parse_filter` (~225).
   - `src/foto/storage/tags.py`: `ACCENT_FOLD_TABLE` (~91), `fold_accents`
     (~120), `normalize_filter_term` (~130) y `normalize_tag_name` (~70, **no
     cambia**).
   - `src/foto/storage/catalog.py`: `_PRESENT_FILES_COLUMNS` (~55),
     `_PRESENT_FILES_FROM` (~92), `_PRESENT_FILES_SELECT` (~98),
     `_PRESENT_FILES_ORDER` (~100), `_PRESENT_COUNT_SQL` (~107),
     `_SYSTEM_TAG_EXISTS_SQL` (~113), `_SYSTEM_TAG_EXISTS_ANY_SQL` (~125),
     `list_present_files` (~1646), `count_present_photos` (~1677),
     `has_system_tag` (~1689) y `_scalar` (~1707). El esquema de `photos` está
     en `SCHEMA_V1` (~137) y las columnas de lugar en `PLACE_COLUMNS_V2` (~235)
     y `PLACE_COLUMNS_V3` (~250): **no se añaden columnas ni índices**.
   - `src/foto/core/library.py`: `load_from_catalog` (~234), la guardia
     `should_continue`, el recorte de `grouped` (~288–305) y el uso de `factory`
     (~327). Es el patrón a generalizar.
   - `src/foto/ui/app.py`: `_photos_from` (~213), `_library_snapshot` (~273),
     `load_library_phases` (~374), `LibraryFirstPhase`, `LibraryLoadPhases` y
     `LibraryLoadWorker.load` (~583). El worker **no cambia de señales**.
   - `src/foto/ui/presentation.py`: `photo_search_text` (~351),
     `TAG_VISIBLE_STATUSES` (~25) y `build_search_index` (~387): la lista de
     campos que B.4 debe cubrir en SQL.
   - `scripts/bench_arranque.py`: `_construir_biblioteca` (~98),
     `_instalar_contadores` (~353), `_fase_b` (~416), `_favoritas_primero`
     (~475), `main` (~508), `_medir` (~178), `_linea` (~640). El flag
     `--fase-b` **ya existe** y pertenece a otra feature: no lo toques.
8. Tests de referencia: `tests/test_filter_query.py` (8 tests puros de la
   Fase A), `tests/test_catalog_system_tag_filter.py` (se amplía, no se
   reescribe), `tests/test_catalog.py`, `tests/test_ui_two_phase_startup.py`,
   `tests/test_ui_progressive.py` y `tests/conftest.py:write_image`.

Antes de modificar nada, comprueba el estado del repositorio y ejecuta la
verificación disponible:

```sh
git status --short
uv run pytest -q
uv run ruff check .
```

La línea base está limpia en `431e98f`. `prompts/filtro-lenguaje-consultas.md`
y `prompts/ejecutar-filter-gramatica.md` son ficheros del dueño: **no los
modifiques**. Registra el total real de tests; no asumas que sigue siendo 1290.
Es conocido un segfault intermitente de Qt/PySide6 con Python 3.15.1 en tests de
UI (reporte de Fase A § 6): si reaparece, documenta la incidencia, comprueba los
ficheros aislados y no modifiques código de UI ajeno a B para «arreglarlo».

---

## 2. API que debe quedar al terminar

```python
# src/foto/storage/filter_sql.py — módulo puro, sin Qt ni catálogo abierto
from foto.core.filter_query import FilterExpr
from foto.core.filter_query import TagTerm  # para el envoltorio de system_tag

def compile_filter(
    expr: FilterExpr, *, tag_kind: str | None = None
) -> tuple[str, list[object]]: ...

def fold_sql(column: str) -> str: ...   # expresión SQL INNER, sin "AND"

# src/foto/storage/catalog.py — parámetros nuevos, opcionales; None conserva el camino actual
def list_present_files(
    self,
    system_tag: str | None = None,
    filter_expr: FilterExpr | None = None,
    *,
    tag_kind: str | None = None,
) -> list[sqlite3.Row]: ...

def count_present_photos(
    self,
    filter_expr: FilterExpr | None = None,
    *,
    tag_kind: str | None = None,
) -> int: ...

# src/foto/core/library.py — ampliación retrocompatible
def load_from_catalog[T](
    catalog: Catalog,
    factory: Callable[..., T] = CatalogPhoto,  # type: ignore[assignment]
    should_continue: Callable[[], bool] | None = None,
    *,
    system_tag: str | None = None,
    filter_expr: FilterExpr | None = None,
    tag_kind: str | None = None,
) -> list[T]: ...

# src/foto/ui/app.py — mismos nombres y contratos de señales
def _photos_from(
    catalog: Catalog,
    should_continue: Callable[[], bool] | None = None,
    *,
    system_tag: str | None = None,
    filter_expr: FilterExpr | None = None,
    tag_kind: str | None = None,
) -> list[Photo]: ...

def _library_snapshot(
    catalog: Catalog,
    should_continue: Callable[[], bool] | None = None,
    system_tag: str | None = None,
    filter_expr: FilterExpr | None = None,
    tag_kind: str | None = None,
) -> tuple[list[Photo], list[Tag], tuple[LocationStatus, ...]]: ...
```

**Invariantes del contrato:**

- `compile_filter` devuelve `(fragmento, parámetros)`. El fragmento empieza por
  `AND (` y es seguro concatenarlo entre `_PRESENT_FILES_FROM`/`_PRESENT_COUNT_SQL`
  y `_PRESENT_FILES_ORDER`. Los marcadores `?` y la lista de parámetros están en
  el mismo orden de recorrido izquierda→derecha del AST. `compile_filter` no
  acepta `None`: el llamador comprueba `filter_expr is None` y usa `("", [])`.
- **Nunca se interpolará un valor del usuario en SQL.** Solo se interpolan
  constantes de código: nombres de columnas de una lista explícita y la cadena
  finita de `REPLACE` generada desde `ACCENT_FOLD_TABLE`. Todo término viaja
  ligado con `?`. Las comparaciones `LIKE` usan `LIKE ? ESCAPE '\'`: escapa
  primero `\` y después `%` y `_` del término ya plegado por el parser.
- `fold_sql(column)` genera `REPLACE(REPLACE(…LOWER(column)…),'á','a')` con los
  mismos pares de `ACCENT_FOLD_TABLE` que usa `fold_accents` (D6). El término
  del parser ya trae `casefold()` + plegado aplicados: **plega la columna, no el
  parámetro**. Sin funciones SQLite personalizadas, sin columnas nuevas, sin
  dependencias de SQLite no usadas hoy. Limitación conocida: `LOWER` no es
  `casefold()` universal; se verifican los caracteres del banco sintético y se
  registra cualquier divergencia.
- `TagTerm` → `EXISTS` sobre `photo_tags pt JOIN tags t`, con
  `pt.photo_hash = p.hash`, `pt.status IN ('confirmed','suggested')` (D4,
  nunca `rejected`) y `fold_sql(t.name_normalized) = ?`. El predicado corre
  sobre el **hash**, no sobre la aparición. Con `tag_kind=None` vale cualquier
  `kind` (taxonomía plana, P13); con `tag_kind="system"` se añade
  `t.kind = 'system'`. Este último es el único mecanismo para que el arranque
  `#fav` conserve la semántica de `system_tag='fav'`: una etiqueta libre con el
  mismo nombre **no** activa el filtro inicial.
- `LocationTerm` → `LIKE` con comodines `%…%` sobre la lista explícita
  `place_city`, `place_municipality`, `place_state`, `place_country`,
  `place_display_name` y `place_address_json` de `photos` (D5, sin red).
- `TextTerm` → `LIKE` con comodines `%…%` sobre una lista explícita que cubre
  los campos de `presentation.photo_search_text`: `p.hash`, `p.captured_at`,
  `p.camera_make`, `p.camera_model`, `p.lens_model`, `p.iso`, `p.f_number`,
  `p.exposure_time`, `p.focal_length`, `p.file_type`, `p.extension`, las
  columnas `place_*` anteriores y `loc.name`. Los numéricos se comparan con
  `CAST(... AS TEXT)`. Las rutas de **todas las apariciones** y los nombres de
  etiquetas visibles se cubren con `EXISTS` separados por `photo_hash`: el de
  rutas sobre `files f2 JOIN locations loc2` con `f2.status='present'` y
  `loc2.state='active'`; el de etiquetas sobre `photo_tags`/`tags` con los
  estados visibles. Una foto entra si **cualquier** aparición o etiqueta
  coincide; nunca se filtran réplicas sueltas.
- `And`/`Or` se compilan recursivamente y cada hijo se envuelve entre
  paréntesis: se conserva la precedencia AND > OR y la asociación a la
  izquierda del AST de Fase A sin reimplementarla.
- `system_tag=` se conserva como envoltorio retrocompatible **con su SQL
  histórico y su recomprobación en memoria intactos** (`_SYSTEM_TAG_EXISTS_SQL`,
  `kind='system'`, `normalize_tag_name`). No se delega en `compile_filter`: es
  la API antigua y sus tests deben seguir pasando sin reescribirse. `filter_expr`
  y `system_tag` son **mutuamente excluyentes**: si ambos son no `None`, se
  levanta `ValueError` con mensaje en español.
- `count_present_photos()` sin argumentos sigue siendo el total **sin filtrar**
  (D8: M = total del catálogo). Con `filter_expr` aplica el mismo fragmento que
  `list_present_files` sobre `COUNT(DISTINCT f.photo_hash)`; N y M salen del
  mismo conjunto de `JOIN`/`WHERE`.
- `list_present_files` conserva columnas y orden byte a byte cuando no hay
  filtro; `LibraryLoadWorker` conserva señales, `on_first_phase`, el cierre en
  `finally`, `should_continue` y `LibraryLoadCancelled`. Se prohíbe importar Qt
  en `core/` o `storage/`, y `storage/filter_sql.py` importa solo
  `foto.core.filter_query` (y lo necesario para `ACCENT_FOLD_TABLE`).

---

## 3. Tareas

### [x] S1 — B.1: compilador puro en `src/foto/storage/filter_sql.py` (2026-11-29)

1. Crea el módulo sin Qt, sin abrir catálogo y sin estado global. Define
   `fold_sql` y `compile_filter` según § 2, con docstrings en español que
   citen D1, D4, D6, D7 y la enmienda de ADR 0006.
2. Implementa los cinco nodos del AST: `TagTerm` con `EXISTS` de etiquetas y
   `kind` opcional; `LocationTerm` y `TextTerm` con `LIKE ? ESCAPE '\'` sobre
   las listas explícitas de § 2; `And`/`Or` con paréntesis por hijo. Reutiliza
   `ACCENT_FOLD_TABLE` y `fold_accents` de `storage.tags` sin modificarlos.
3. Construye el fragmento con `AND (` … `)` y los parámetros en orden de
   recorrido. Escapa `\`, `%` y `_` del término antes de ligarlo. Comprueba con
   un caso mínimo que el número de `?` coincide con `len(parámetros)`.
4. No valid etiquetas contra `tag_catalog` (D3: eso es de la Fase C), no crea
   etiquetas, no añade negación, comodines de usuario, rangos, GPS ni filtros
   guardados (P1–P5 diferidos). No unifiques `/` con `/texto/` (P8).
5. Verificación rápida: importa el módulo en un intérprete sin PySide6 y
   ejecuta `uv run ruff check src/foto/storage/filter_sql.py`.

> Nota: `tag_kind="system"` es una extensión nueva del compilador, no una
> decisión reabierta: es lo que permite que el arranque use `parse_filter("#fav")`
> (B.3) sin cambiar el comportamiento de `system_tag='fav'` cuando existe una
> etiqueta libre llamada `fav`. Documenta el motivo en el docstring.

> Nota (2026-11-29): `fold_sql` usa `LOWER` + los 25 `REPLACE` de
> `ACCENT_FOLD_TABLE`, sin funciones SQLite personalizadas. Queda documentada en
> el docstring la limitación conocida: `LOWER` no es `casefold()` para
> mayúsculas acentuadas. El módulo importa sin PySide6 y el caso mínimo
> `#fav`/`tag_kind='system'` liga 1 parámetro por cada `?`.

### [x] S2 — B.2: API generalizada en `src/foto/storage/catalog.py` (2026-11-29)

1. Importa `FilterExpr` y `compile_filter` y amplía `list_present_files` con
   `filter_expr` y `tag_kind` sin romper la firma posicional existente. Con
   `filter_expr=None`, la consulta debe seguir siendo `_PRESENT_FILES_SQL` sin
   parámetros, byte a byte; con `system_tag` no `None`, se mantiene la rama
   histórica; con `filter_expr` no `None`, concatena el fragmento compilado
   entre `_PRESENT_FILES_FROM` y `_PRESENT_FILES_ORDER`.
2. Rechaza con `ValueError` la combinación de `system_tag` y `filter_expr`.
3. Amplía `count_present_photos(filter_expr=None, *, tag_kind=None)` para
   concatenar el mismo fragmento a `_PRESENT_COUNT_SQL`, conservando
   `COUNT(DISTINCT f.photo_hash)` y la ausencia de parámetros en la llamada
   sin filtro. `has_system_tag` y `_SYSTEM_TAG_EXISTS_ANY_SQL` no cambian.
4. No toques el esquema, las migraciones, los índices ni `_PRESENT_FILES_ORDER`.
   No hagas `EXPLAIN` ni cambies la consulta histórica «para optimizarla».

> Nota: un mismo término `#fav` del nuevo compilador y el `system_tag='fav'`
> histórico no son equivalentes por diseño (D3 vs. ADR 0006 Decisión 4).
> No «unifiques» las dos ramas: la retrocompatibilidad se mide con los tests
> actuales de `tests/test_catalog_system_tag_filter.py`.

> Nota (2026-11-29): se añade la rama `filter_expr` antes de la histórica sin
> tocar `_PRESENT_FILES_SQL`, `_SYSTEM_TAG_EXISTS_SQL`, `_PRESENT_FILES_ORDER`
> ni `_PRESENT_COUNT_SQL`. La combinación `system_tag` + `filter_expr` se
> rechaza con `ValueError` en español. Los tests actuales de catálogo pasan
> sin reescribirse.

### [x] S3 — B.3: propagación por `core/library.py` y `ui/app.py` (2026-11-29)

1. En `src/foto/core/library.py:load_from_catalog`, añade los parámetros
   opcionales `filter_expr` y `tag_kind`. Pasa `filter_expr` a
   `catalog.list_present_files`; cuando esté presente, el recorte de `grouped`
   ocurre **antes** del bucle que llama a `factory` y no se aplica la
   recomprobación en memoria reservada a `system_tag`. Conserva la guardia
   `should_continue` por foto, `LibraryLoadCancelled` sin resultados parciales,
   la resolución de disponibilidad por ubicación y el `factory` inyectado.
2. En `src/foto/ui/app.py`, amplía `_photos_from`, `_library_snapshot` y
   `load_library_phases` para reenviar el filtro. Sustituye el booleano
   `use_fav` de `load_library_phases` por una expresión
   `parse_filter("#fav")` con `tag_kind="system"` cuando haya etiqueta `fav`
   vigente (manteniendo `find_tag_in_catalog` y `catalog.has_system_tag` como
   comprobación barata), y usa `filter_expr=None` cuando no la haya.
3. Conserva en `load_library_phases`: una sola conexión `mode=ro`, el cierre en
   `finally`, `total = catalog.count_present_photos()` sin filtrar (D8), el
   orden canónico, `has_more`, `prepare_photos` en el hilo del worker, el
   callback `on_first_phase` y la fase 2 con el mismo conjunto de claves.
   `LibraryLoadWorker.load`, sus señales y `_finish_two_phase_startup` no
   cambian: al terminar esta fase, la UI debe comportarse **idénticamente**
   a hoy.
4. No cambies textos, pinned, recuentos, comandos ni teclas; no añadas el
   token `"filter"`; no escribas en los originales de la fototeca.

> Nota: la fase 1 sigue siendo ligera (ADR 0011). Si el arranque con `#fav`
> termina materializando las 25 000 fotos o cambiando el orden, es regresión:
> corrígelo antes de seguir. No reordienes globalmente en el arranque.

> Nota (2026-11-29): `use_fav` se sustituye por `parse_filter("#fav")` con
> `tag_kind="system"`, conservando la comprobación barata previa, el
> `total` sin filtrar, `prepare_photos` en el worker, las señales y el cierre
> en `finally`. Los tres ficheros de arranque pasan aislados; al ejecutarlos
> juntos reaparece el segfault intermitente de PySide6/Qt de la Fase A (una
> repetición con `-x` sí terminó en verde). No se toca código de UI ajeno a B.

### [x] S4 — B.4 y B.5: tests SQL puros y ampliación de los de catálogo (2026-11-29)

1. Crea `tests/test_filter_query_sql.py` sin `QApplication` y sin importar
   PySide6. Importa `parse_filter` y `compile_filter` y fija al menos:
   - `test_compile_tag_term_uses_visible_statuses_and_hash`: parámetro ligado,
     `confirmed`/`suggested` sí, `rejected` no, correlación por `p.hash`.
   - `test_compile_and_or_keeps_parser_precedence`: `#david, #eva #fav`
     compila con el `OR` fuera y el `AND` dentro, y los parámetros siguen el
     orden izquierda→derecha.
   - `test_compile_location_folds_accents`: `%malaga` genera la cadena de
     `REPLACE` sobre `place_*` y `%Málaga` y `%MALAGA` producen el mismo SQL y
     parámetros; sin red.
   - `test_compile_text_escapes_like_wildcards`: `/100%_ Memphis/` liga un
     parámetro con `\%`, `\_` y la barra invertida escapada, y usa
     `ESCAPE '\'`.
   - `test_compile_never_interpolates_user_text`: una consulta con comillas
     simples, `%`, `_` y `;` no introduce esos caracteres en el fragmento,
     solo en la lista de parámetros.
   - `test_compile_tag_kind_system_is_restricted`: con `tag_kind="system"` el
     fragmento contiene `t.kind = 'system'`; sin él, no.
2. Amplía `tests/test_catalog_system_tag_filter.py` (no lo reescribas) con
   casos de `filter_expr` sobre el fixture `three_photos`: una etiqueta libre
   asignada (`ensure_person_tag` o SQL directo), dos etiquetas con AND/OR,
   `%lugar` sobre `place_city` con acento escrito en la BD, `/texto/` sobre
   nombre/ruta y sobre nombre de etiqueta, una foto con dos apariciones
   (`test_filter_keeps_canonical_choice_and_other_locations` como patrón) para
   demostrar que se cuenta **una** foto por hash, `rejected` excluido, y
   `count_present_photos(filter_expr=...)` distinto del total sin filtrar.
3. Comprueba que `load_from_catalog(..., filter_expr=...)` devuelve los mismos
   hashes que `list_present_files(..., filter_expr=...)` con la fábrica
   `Photo.from_catalog`, y que un `filter_expr` desconocido (etiqueta no
   existente) devuelve lista vacía sin crear nada.
4. Verifica los ficheros sueltos antes de seguir:

   ```sh
   uv run pytest -q tests/test_filter_query.py tests/test_filter_query_sql.py \
     tests/test_catalog_system_tag_filter.py
   ```

> Nota: no pruebes UI, worker, pinned, comandos `:filter`, `/`, ni el
> indicador de actividad: son de la Fase C. No modifiques `tests/test_tags.py`,
> `tests/test_ui_tags.py` ni `tests/test_presentation.py`. La validación de
> etiquetas contra `tag_catalog` sigue siendo de la UI (D3).

> Nota (2026-11-29): 8 tests nuevos en `tests/test_filter_query_sql.py` y 9
> añadidos a `tests/test_catalog_system_tag_filter.py` (34 pasan en los tres
> ficheros de la verificación rápida). Se cubren además la exclusividad de las
> dos APIs, la creación de cero etiquetas y el conteo por hash con dos
> apariciones. La cobertura de `/texto/` usa campos raw: `photo.location` (GPS
> formateado) no tiene columna equivalente; se registra en el reporte.

### [x] S5 — Verificación: flag `--filter-sql` en el bench y medición del § 4 (2026-11-29)

1. Añade a `scripts/bench_arranque.py` un flag nuevo `--filter-sql` sin
   dependencias nuevas. Debe omitir (a), (b), (d) y los modos `--fase-b` y
   `--favoritas-primero` existentes, cuya salida **no cambia ni una línea**.
   El flag construye el banco sintético con `_construir_biblioteca`
   (25 000 fotos, 500 favoritas = 1 de cada 20) en el directorio temporal de
   siempre, inyecta en ese banco un `place_city` con acento (p. ej. `Málaga`)
   en una foto conocida para medir `%malaga`, y mide con
   `time.perf_counter`:
   - latencia de `catalog.list_present_files(filter_expr=parse_filter("#fav"))`,
     con y sin `load_from_catalog` posterior;
   - objetos materializados por `load_from_catalog(..., filter_expr=...)`
     (esperado: 500, nunca 25 000);
   - acierto de `%malaga` contra la foto con acento;
   - línea base de la carga sin filtro en la misma ejecución, para comparar.
2. Usa `--repeticiones 5` y reporta **mediana (mínimo entre paréntesis) y p95**
   de cada latencia, los contadores de materialización y el veredicto
   `OK`/`FALLA` frente a < 100 ms de mediana y 500 objetos. El directorio
   temporal se borra al terminar (`--keep` sigue funcionando); cualquier parche
   temporal se restaura en `finally`. Añade una línea de uso al docstring del
   script con el comando exacto.
3. Ejecuta, con la moderación que pide el tamaño del banco:

   ```sh
   QT_QPA_PLATFORM=offscreen uv run python scripts/bench_arranque.py \
     --fotos 25000 --repeticiones 5 --filter-sql
   uv run pytest -q
   uv run ruff check .
   ```

4. Adjunta la salida completa al reporte de § 6. Si la latencia no cumple,
   **no** reabras D7 (FTS5) ni cambies el esquema: registra el número y su
   condición de medición como desviación.

> Nota: no escribas el banco dentro del repo, no añadas `scripts/` nuevos, no
> llames a Nominatim ni a ninguna red, y no confundas este flag con el
> `--fase-b` ya existente del arranque progresivo.

> Nota (2026-11-29): desviación de enunciado. `_construir_biblioteca` marca 1
> de cada 20 fotos, con lo que 25 000 fotos producen **1250** favoritas, no
> 500 (la cifra del § 4 es una estimación). No se modifica el constructor
> porque cambiaría la salida de los modos existentes; el veredicto usa el
> valor medido 1250. La consulta `#fav` da mediana 65.1 ms (mín) / p95
> 68.4 ms, por debajo de 100 ms; con `load_from_catalog` posterior, 192.2 ms.
> `%malaga` acierta 1 foto. La fase 1 con favoritas sigue en 598.0 ms de
> mediana (1250 ítems), medida con `--favoritas-primero` en la misma sesión.

### [x] S6 — Verificación final y reporte (2026-11-29)

1. Ejecuta desde la raíz del repo:

   ```sh
   git status --short
   git diff --stat
   uv run pytest -q
   uv run ruff check .
   ```

2. Comprueba: suite completa en verde con los tests nuevos (o el total real del
   árbol), `ruff` limpio, y que los únicos ficheros nuevos son
   `src/foto/storage/filter_sql.py`, `tests/test_filter_query_sql.py` y este
   prompt; modificados, solo `src/foto/storage/catalog.py`,
   `src/foto/core/library.py`, `src/foto/ui/app.py`,
   `tests/test_catalog_system_tag_filter.py` y `scripts/bench_arranque.py`.
   Confirma que `prompts/filtro-lenguaje-consultas.md` y
   `prompts/ejecutar-filter-gramatica.md` siguen exactamente como estaban y que
   no hay cambios de esquema, ADR ni documentación de usuario.
3. Rellena § 6 con tests nuevos, total real de la suite, resultado de `ruff`,
   cifras antes/después del bench (p50 con mínimo y p95, contadores y
   veredictos) y desviaciones. **No hagas commit ni push.**

> Nota: si una verificación falla, marca la tarea como no cerrada y corrígela
> antes de continuar; no reordenes ni borres tareas del resumen.

> Nota (2026-11-29): el estado del árbol coincide con el contrato (5 ficheros
> modificados, 2 nuevos de código/tests más este prompt; sin ADR, esquema ni
> documentación de usuario). `ruff` limpio y una pasada completa de
> `uv run pytest -q` en verde (1307 tests). Otra repetición segfaultó en
> `tests/test_ui_worker_preparation.py:198` dentro del hilo worker, en
> `core/library.py:412`; el test aislado pasa y es la misma inestabilidad de
> PySide6/Qt con Python 3.15.1 registrada en la Fase A. Se documenta en § 6;
> no se modifica código de UI ajeno a B ni se hace commit/push.

---

## 4. Fuera del alcance de este prompt

- **Fase A** (`A.1`–`A.4`): no reescribas `core/filter_query.py`, los helpers de
  `storage/tags.py` ni la enmienda de ADR 0006; solo consumes su contrato.
- **Fase C** (`C.1`–`C.8`): `:filter`, `filter off`, el worker de recarga, el
  pinned «estableciendo filtro…», el token `"filter"` del indicador, la
  sustitución de `/`, la retirada de `:tag` y los tests de UI.
- **Fase D** y propuestas P1–P5 y P9: diferidas, sin autorización; no se
  implementan ni se deciden aquí. Tampoco se unifica `/` con `/texto/` (P8), no
  se persiste el filtro (P6/P7) y no se apilan filtros (P14).
- Cambios de esquema, migraciones, índices, ADR 0006/0011, ADR 0012 nuevo,
  `README.md`, `AGENT.md`, ayuda integrada ni `docs/diseno-ui.md`.
- Cambios de comandos, teclas, textos visibles, recuentos, selección, scroll ni
  apariencia; cambios en las señales de `LibraryLoadWorker` ni en
  `tests/test_ui_*.py`.
- Nuevas dependencias (en particular FTS5), red/geocodificación, commits,
  pushes, cambios de configuración de git o escritura en los originales de la
  fototeca del dueño.

---

## 5. Definición de done

- [x] `src/foto/storage/filter_sql.py`, sin Qt, compila los cinco nodos del AST
       a fragmentos `WHERE` con parámetros ligados, plegado de acentos
       compartido y escape de `%`/`_`; sin validar etiquetas ni crearlas.
- [x] `Catalog.list_present_files(filter_expr=...)` y
      `Catalog.count_present_photos(filter_expr=...)` filtran en SQL antes de
      materializar, con `COUNT(DISTINCT ...)`, conservando la ruta histórica
      `system_tag=` y la consulta sin filtro byte a byte.
- [x] `load_from_catalog`, `_photos_from`, `_library_snapshot` y
      `load_library_phases` propagan el filtro; el arranque con favoritas usa
      `parse_filter("#fav")` con `tag_kind="system"` y sigue siendo ligero, en
      dos fases y con `should_continue` intacto. Ningún cambio visible.
- [x] `tests/test_filter_query_sql.py` y la ampliación de
      `tests/test_catalog_system_tag_filter.py` cubren términos, precedencia,
      acentos, inyección, réplicas por hash, `rejected` y recuentos.
- [x] Flag `--filter-sql` ejecutado con 25 000 fotos y 5 repeticiones; salida
      con p50 (mínimo) y p95 y veredictos adjuntos, sin alterar los modos
      existentes del bench ni dejar ficheros en el repo. El constructor marca
      1 de cada 20: resultan 1250 favoritas, no 500 (desviación registrada).
- [x] Suite completa en verde en una ejecución (1307 tests) y
      `uv run ruff check .` limpio; segfault intermitente de Qt documentado;
      sin commits ni pushes y sin ficheros nuevos aparte de los indicados.

---

## 6. Reporte de ejecución (rellenado el 2026-11-29)

**Tests nuevos:** 17 (8 en `tests/test_filter_query_sql.py`: un término por
tipo de nodo, precedencia AND/OR del parser, `REPLACE` de acentos sobre las
seis columnas `place_*`, escape de `\%`, `\_` y `\\` con `ESCAPE '\'`,
no interpolación de comillas/`;`/`%`/`_`, `tag_kind='system'`, correspondencia
entre `?` y parámetros y un `REPLACE` por par de `ACCENT_FOLD_TABLE`; 9
añadidos a `tests/test_catalog_system_tag_filter.py`: etiqueta libre frente a
`system_tag`, AND/OR, `%malaga` con acento en la BD, `/texto/` sobre ruta,
metadatos y nombre de etiqueta, dos apariciones contadas como una foto,
`rejected` excluido y término desconocido sin crear nada, `count` N≠M,
paridad `load_from_catalog` ↔ `list_present_files` con `Photo.from_catalog` y
exclusividad de las dos APIs).

**Suite completa:** 1307 tests colectados (1290 previos + 17 nuevos). Una
ejecución completa de `uv run pytest -q` terminó en verde (`exit=0`); una
repetición acabó en `Segmentation fault` (`exit=139`) en
`tests/test_ui_worker_preparation.py:198` (`test_second_phase_finds_
non_favorite_without_rebuilding_index`), dentro del worker en
`core/library.py:412`. Ese test pasa aislado; es la inestabilidad intermitente
ya documentada en la Fase A (PySide6/Qt con Python 3.15.1), no una regresión
de B. No se ha tocado código de UI ajeno a B. **`uv run ruff check .`:** limpio
(`All checks passed!`).

**Cifras antes/después** (`--filter-sql`, 25 000 fotos, 5 repeticiones,
`offscreen`; mediana con mínimo entre paréntesis y p95):

| Métrica | Antes | Después | Veredicto |
| --- | ---: | ---: | --- |
| Objetos materializados con `#fav` | 25 000 (sin filtro) | 1250 | OK: 1250 es 1 de cada 20; nunca 25 000. El enunciado decía 500 (ver desviaciones). |
| Latencia de la consulta filtrada | n/a | 65.2 ms (65.1 ms) · p95 68.4 ms | OK: mediana < 100 ms. |
| Coincidencias de `%malaga` con acento en la BD | n/a | 1 foto | OK: la foto con `place_city='Málaga'`. |
| Fase 1 del arranque con favoritas | n/a (no medida en la Fase A) | 598.0 ms (588.7 ms) · 1250 ítems | OK: < 1000 ms, sigue ligera. |

Salida íntegra del modo nuevo (25 000 fotos / 5 repeticiones,
`QT_QPA_PLATFORM=offscreen`, sin originales):

```text
(f) filtro SQL (B.1–B.5):
  consulta #fav sin materializar: mediana 65.2 ms (mín 65.1 ms) · p95 68.4 ms
  consulta #fav + load_from_catalog: mediana 192.2 ms (mín 190.5 ms) · p95 194.4 ms
  load_from_catalog con #fav: mediana 126.0 ms (mín 125.0 ms) · p95 128.5 ms
  objetos materializados con #fav: 1250 (esperado 1250, nunca 25000)
  línea base sin filtro: mediana 1319.8 ms (mín 1314.6 ms) · p95 1372.4 ms · objetos materializados: 25000 (esperado 25000)
  %malaga con acento en la BD: 1 foto(s) ['sha256:0000000000000000000000000000000000000000000000000000000000000000']
  veredicto latencia < 100 ms (mediana consulta): OK
  veredicto objetos = 1250: OK
  veredicto %malaga: OK
  veredicto --filter-sql: OK
```

La construcción del catálogo (2.0 s) no se mide. El directorio temporal se
borra al terminar y los modos `--fase-b`, `--favoritas-primero`, (a), (b) y (d)
no se ejecutan en este flag. La medición de la fase 1 procede de una ejecución
separada con `--favoritas-primero --fotos 25000 --repeticiones 5` sobre el
mismo tipo de banco: primer píxel 13.5 ms, fase 1 598.0 ms, populate completo
4559.8 ms, veredicto OK.

**Desviaciones:** (1) `_construir_biblioteca` marca 1 de cada 20 fotos, así que
25 000 fotos dan **1250** favoritas y no las 500 que repite el enunciado; no se
modifica el constructor para no alterar la salida de los modos existentes del
bench y el veredicto se emite contra el valor medido. (2) `fold_sql` usa
`LOWER` de SQLite, que no es `casefold()` universal: las mayúsculas acentuadas
de la base (`Á`, `É`, …) no se bajan a minúscula y pueden no plegarse; los
caracteres del banco sintético (`Málaga`) sí coinciden y se registra la
limitación en el docstring. (3) `/texto/` cubre los campos raw de
`photo_search_text`, pero hay campos formateados sin columna equivalente:
`photo.location` (coordenadas GPS como `41.0000 N · 2.0000 E`), `aperture`
(`f/2.8`) y `focal` (`35 mm`). Se busca por lugar resuelto, hash y valores
crudos (`2.8`, `35.0`), no por esas cadenas formateadas. (4) El
segfault intermitente de Qt descrito arriba impide que la suite completa sea
reproducible en todas las repeticiones, aunque una terminó en verde y los
ficheros implicados pasan aislados. **Sin commits ni pushes.**
