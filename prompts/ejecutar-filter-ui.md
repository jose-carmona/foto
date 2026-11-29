# Prompt — Ejecutar Fase C: integración de `filter` en la UI, `/` acotado y feedback

> Prompt autocontenido y ejecutable por un agente. Cubre **solo** las tareas
> **C.1–C.8** del informe [`filtro-lenguaje-consultas.md`](filtro-lenguaje-consultas.md)
> (§§ 0, 1, 2, 3 «Fase C», 4, 5, 6, 7 y 8) y, como tarea añadida S9, **P12**
> (recarga inmediata al conmutar `f` con un filtro activo), cerrada en § 6 del
> informe y exigida por el criterio § 5.5. Parte de que la Fase A está ejecutada
> y commiteada en `431e98f` (`prompts/ejecutar-filter-gramatica.md`) y la Fase B
> en `7bd222e` (`prompts/ejecutar-filter-sql.md`): existen
> `src/foto/core/filter_query.py`, `src/foto/storage/filter_sql.py`, los helpers
> de plegado en `src/foto/storage/tags.py`, la API `filter_expr` de `Catalog` y la
> enmienda de 2026-11-29 en `docs/adr/0006-etiquetas.md`. Parte de que D1–D9 y
> P1–P14 están cerrados por el product owner (§ 6, 2026-11-29), de que P1–P5 y
> P9 quedan diferidos sin autorización, de que P10 quedó resuelta por la feature
> del indicador de actividad y de que P6–P8 y P11–P14 se implementan en A–C.
> La feature del indicador ya dejó creado `ActivityTracker`, conectado
> `busy_changed` a `StatusBar.set_busy` y **reservado** el token `"filter"`
> (`prompts/indicador-actividad-ui.md` § 3 C.5 y
> `prompts/ejecutar-indicador-actividad-fase-c.md` § 2): aquí se conecta, no se
> crea un registrador nuevo. **No reescribas ese contrato: este prompt lo
> consume y lo extiende.**
>
> **Decisiones cerradas en este prompt** (no se reabren aquí): (1) la recarga
> reutiliza `LibraryLoadWorker` —misma clase, mismas señales, una sola conexión
> `mode=ro`, `cancel()` y `should_continue`— en modo de una sola fase, sin un
> segundo pipeline de carga; (2) `/` se aplica **en memoria** sobre el conjunto
> ya filtrado en SQL, sin reconsultar por pulsación (P8); (3) una etiqueta
> desconocida en una expresión compuesta **rechaza toda la consulta** y deja el
> filtro anterior intacto, sin crear etiquetas (D3); (4) P12 se implementa como
> tarea explícita S9; (5) no se añade un flag nuevo al bench: la verificación
> usa tests de UI, los contadores del worker y el flag `--filter-sql` ya
> existente.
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
| S1 | C.1: vocabulario `:filter` / `:filter off` en `src/foto/ui/commands.py` | [x] 2026-11-29 |
| S2 | C.2: despacho en `window.py` y validación de etiquetas (D3) | [x] 2026-11-29 |
| S3 | C.3: recarga en segundo plano con `LibraryLoadWorker` y reemplazo de estado | [x] 2026-11-29 |
| S4 | C.4: pinned «estableciendo filtro…» y token `"filter"` del indicador | [x] 2026-11-29 |
| S5 | C.5: `/` acotado e incremental sobre el resultado filtrado (P8) | [x] 2026-11-29 |
| S6 | C.6: `filter off` / `:filter` sin argumento; efecto solo de sesión (P6/P7) | [x] 2026-11-29 |
| S7 | C.7: ayuda, `docs/diseno-ui.md`, `README.md`, `AGENT.md` y notas de ADR | [x] 2026-11-29 |
| S8 | C.8: reescritura y ampliación de los tests de UI | [x] 2026-11-29 |
| S9 | P12: recarga inmediata al conmutar `f` con filtro activo | [x] 2026-11-29 |
| S10 | Verificación, tests completos, medición y reporte | [x] 2026-11-29 |

---

## 0. Misión

Estado medido del que se parte (informe § 1 y reportes de las fases A y B;
árbol `7bd222e`):

| Operación | Coste / valor medido | Dónde ocurre hoy |
| --- | ---: | --- |
| Tests colectados | 1307 (1290 previos + 17 de la Fase B) | `uv run pytest --collect-only -q`, `offscreen` |
| Comandos en `ui.commands.COMMANDS` | 8 | `q`, `quit`, 3 `:sort`, `tag`, `locations`, `help` |
| Comandos `:filter` | 0 | no hay entrada ni despacho |
| Estado del filtro | en memoria | `PhotoWindow._tag_filter`, `_set_tag_filter`, `_apply_filter` |
| Funciones de matching en memoria | 2 | `ui/presentation.py:photo_matches_tag_name` e índice `needle in documento` |
| Worker de carga | 1, dos fases | `ui/app.py:LibraryLoadWorker` (`loaded`, `library_complete`, `failed`) |
| Recarga por filtro | 0 | cambiar `:tag` solo cambia visibilidad; no reconstruye `self.photos` |
| Objetos materializados con `#fav` (25 000 fotos) | 1250 (medido; el informe estimaba 500) | `core/library.py:load_from_catalog` vía `filter_expr` |
| Latencia de la consulta `#fav` | 65.2 ms mediana (mín 65.1), p95 68.4 | `scripts/bench_arranque.py --filter-sql` |
| Token `"filter"` del indicador | reservado, sin llamadas | `ui/activity.py:ActivityTracker` (Fase C del indicador) |
| Pinned al filtrar | `etiqueta: <nombre>` | `PhotoWindow._set_tag_filter` |

**Objetivo de este prompt:** que `:filter` sustituya a `:tag` sin alias, que la
biblioteca en memoria pase a ser **solo el resultado de la consulta SQL**, que
`/` quede acotado a ese resultado, que la UI anuncie «estableciendo filtro…» y
encienda el token `"filter"` del indicador mientras consulta, y que `filter off`
restaure todas las fotos y el orden canónico sin persistir nada. Es el único
punto del informe con cambios visibles de texto, comandos y teclas; el arranque
en dos fases, `f`, los recuentos «N de M», la prioridad de mensajes y el
contrato comandos ↔ documentación deben conservarse.

**Cifras de partida para comparar** (`scripts/bench_arranque.py --filter-sql`,
25 000 fotos, 5 repeticiones, `offscreen`; reporte de la Fase B § 6): consulta
`#fav` 65.2 ms de mediana (mín 65.1) con 1250 objetos materializados; consulta +
materialización 192.2 ms; carga sin filtro 1319.8 ms con 25 000 objetos. El
informe § 4 **estima** 500 objetos y **hipótesis** de latencia < 100 ms: la
medición real dio 1250 objetos porque `_construir_biblioteca` marca 1 de cada
20. **Compara contra lo medido, no contra la estimación.** No se añade un flag
de bench: la recarga se mide con los contadores del worker y con
`len(window.photos)` antes/después de `:filter`, sobre el banco sintético de los
tests o, si hay una biblioteca real autorizada, en una pasada solo de lectura.

---

## 1. Lectura obligatoria antes de tocar código

1. `AGENT.md` — reglas no negociables: originales intactos, sin Qt en
   `core/`/`storage/`, sin dependencias nuevas, sin `git commit`/`push` sin
   permiso, identificadores en inglés, docstrings y textos en español.
2. `README.md` — alcance, arquitectura y roadmap. Por ser un cambio de UI, lee
   también `docs/diseno-ui.md`, en particular «Búsqueda», «Línea de comandos»,
   «Modos» y «Indicador de actividad».
3. `prompts/filtro-lenguaje-consultas.md` — §§ 0, 1, 2, 3 (Fase C), 4, 5, 6, 7
   y 8. Es el contrato; **no lo edites**: es fichero del dueño.
4. `prompts/ejecutar-filter-gramatica.md` — § 2 (AST, `parse_filter`,
   `FilterSyntaxError`, plegado) y § 6. `prompts/ejecutar-filter-sql.md` — § 2
   (`compile_filter`, `list_present_files(filter_expr=...)`, `count_present_photos`,
   `tag_kind`) y § 6 (cifras del bench). Son las precondiciones ejecutadas;
   consume su contrato, **no los modifiques ni reescribas** `core/filter_query.py`,
   `storage/filter_sql.py` ni los helpers de plegado.
5. `prompts/indicador-actividad-ui.md` § 3 C.3–C.5 y
   `prompts/ejecutar-indicador-actividad-fase-c.md` §§ 2 y 6: el
   `ActivityTracker` ya vive en `MainWindow.activity`, `busy_changed` ya está
   conectado a `StatusBar.set_busy` y el token `"filter"` está reservado. No
   crees otro tracker, señal, hilo ni temporizador.
6. `docs/adr/0006-etiquetas.md` — nota de enmienda de 2026-11-29, Decisiones 5,
   11 y 13. La enmienda ya registró D1–D9 y P1–P14: S7 solo añade notas de
   retirada total de `:tag`, sin reescribir decisiones históricas ni crear ADR
   0012. `docs/adr/0011-arranque-progresivo.md` queda intacto.
7. Código real, localizando por **nombre de función** (las líneas son una foto y
   pueden desplazarse):
   - `src/foto/ui/commands.py`: `COMMANDS` (~18).
   - `src/foto/ui/window.py`: `PhotoWindow.__init__` (~367), `_begin_activity`
     (~616), `_end_activity` (~621), `_populate_grid` (~701), `append_photos`
     (~759), `_matches_filter` (~1076), `set_library_loading` (~1107),
     `set_photos` (~1173), `_open_search` (~1417), `_update_counts` (~1885),
     `_update_empty_state` (~1914), `_apply_filter` (~1954), `_commit_search`
     (~2037), `_cancel_prompt` (~2047), `_run_command` (~2063),
     `_handle_tag_command` (~2093), `_set_tag_filter` (~2133), `_handle_escape`
     (~2366), `_apply_photo_update` (~2472), `_toggle_favorite` (~2523),
     `shutdown_background_work` (~2557).
   - `src/foto/ui/app.py`: `load_library_phases` (~389), `LibraryLoadWorker`
     (~548) con `loaded`/`library_complete`/`failed`, `load`, `cancel`,
     `MainWindow.__init__` (~650), `_start_library_load` (~714),
     `_shutdown_background_work` (~742), `_on_library_loaded` (~781),
     `_on_library_complete` (~833), `_finish_two_phase_startup` (~864),
     `_on_library_failed` (~879).
   - `src/foto/ui/panels.py`: `StatusBar.set_pinned`, `show_error`,
     `set_busy`, `_apply_message_text` — se consumen, **no se tocan**.
   - `src/foto/ui/presentation.py`: `find_tag_in_catalog` (~70),
     `photo_search_text` (~351), `build_search_index` (~387),
     `TAG_VISIBLE_STATUSES` (~25).
   - `src/foto/core/filter_query.py`: `parse_filter`, `FilterSyntaxError` — se
     consumen. `src/foto/storage/catalog.py`: `count_present_photos` y
     `list_present_files` — se consumen, no se cambian.
8. Tests de referencia: `tests/test_ui_commands.py`, `test_ui_search.py`,
   `test_ui_tags.py`, `test_ui_documented_features.py` (`_documented_commands`,
   `_command_names`), `test_ui_retired_features.py`, `test_ui_progressive.py`,
   `test_ui_two_phase_startup.py`, `test_ui_locations.py`,
   `test_ui_worker_preparation.py`, `test_ui_status_bar.py`, `test_activity.py`,
   `tests/ui_factories.py` y `tests/conftest.py:write_image`.

Antes de modificar nada, comprueba el estado del repositorio y ejecuta la
verificación disponible:

```sh
git status --short
uv run pytest -q
uv run ruff check .
```

`prompts/filtro-lenguaje-consultas.md`, los dos prompts de ejecución de A y B y
los prompts del indicador son ficheros del dueño: **no los modifiques** salvo
este prompt, que se actualiza como registro de tareas. Registra el total real de
tests; no asumas que sigue siendo 1307. Es conocido el segfault intermitente de
PySide6/Qt con Python 3.15.1 en tests de UI con hilo/worker: si reaparece,
documenta la incidencia, comprueba los ficheros aislados y no cambies código de
UI ajeno a C para «arreglarlo».

---

## 2. API que debe quedar al terminar

```python
# src/foto/ui/commands.py — retirada total de "tag", sin alias
COMMANDS = (
    ...,
    Command("filter", "filtrar fotos (:filter <expresión>)"),
    Command("filter off", "quitar el filtro"),
    ...,
)

# src/foto/core/filter_query.py — SIN CAMBIOS; se consume tal cual
expr = parse_filter(argument)            # None para "" / "off"
# FilterExpr = TagTerm | LocationTerm | TextTerm | And | Or

# src/foto/ui/app.py — worker existente, modo filtro (una sola fase)
class LibraryLoadWorker(QObject):
    def __init__(
        self,
        library_path: Path,
        metadata_dir: Path,
        *,
        filter_expr: FilterExpr | None = None,
    ) -> None: ...
    # señales intactas: loaded, library_complete, failed
    # cancel() y should_continue intactos; sin resultados parciales

# src/foto/ui/app.py — MainWindow: mismo worker para arranque y recarga
def _start_library_load(
    self, library_path: Path, metadata_dir: Path, *, filter_expr=None
) -> None: ...
def _reload_filter(self, expr: FilterExpr | None) -> None: ...
def _on_filter_loaded(self, photos, tags, locations, total, has_more, prepared) -> None: ...
def _on_filter_complete(self, remaining, prepared) -> None: ...
def _on_filter_failed(self, message: str) -> None: ...

# src/foto/ui/window.py — PhotoWindow: estado y hook de recarga
self._filter_expr: FilterExpr | None
def _handle_filter_command(self, argument: str) -> None: ...
def _reload_filter(self, expr: FilterExpr | None) -> None: ...  # override en MainWindow
def _matches_filter(self, photo, needle: str) -> bool: ...     # ya sin tag_filter
```

**Invariantes del contrato:**

- `COMMANDS` pasa de 8 a 9 entradas: `tag` se retira y se sustituye por
  `filter`, más la entrada literal `filter off` que exige
  `tests/test_ui_documented_features.py:_command_names` (parsea cada celda de la
  tabla como nombre completo, separando por `,` y `/`). La gramática con `#`,
  `,` y paréntesis se documenta **fuera** de la tabla (S7).
- `MainWindow` es el único dueño del worker y del tracker. `PhotoWindow` guarda
  `_filter_expr` y llama a `self._reload_filter(expr)`, método que `MainWindow`
  sobrescribe para lanzar el worker; la implementación base de `PhotoWindow` (demo
  y tests sin catálogo) informa con `status.show_error` de que el filtro requiere
  catálogo. No se añade un camino de carga síncrono en producción ni se
  duplica el pipeline de `load_library_phases`.
- El worker en modo filtro usa **una sola conexión `mode=ro`**, cierra en
  `finally`, respeta `should_continue`, lanza `LibraryLoadCancelled` sin entregar
  parciales y emite `library_complete` una sola vez como hoy. La fase 2 de
  favoritas **no se activa** en modo filtro (`has_more=False`): el resultado de
  la consulta es la biblioteca completa de la sesión. `tag_kind=None` (taxonomía
  plana, P13); el arranque `#fav` sigue usando `tag_kind="system"` exactamente
  como en la Fase B.
- `filter_expr` y el filtro de arranque no se apilan (P14): un nuevo `:filter`
  sustituye al anterior. `Esc` o un nuevo `:filter` cancelan la consulta en curso
  (D9): `loader.cancel()`, `end("filter")` y, si hay una nueva expresión, se
  lanza esa. Tras cancelar sin sustitución, queda vigente el filtro anterior y su
  pinned; nunca se muestran resultados parciales.
- `ActivityTracker` no se modifica: `begin("filter")` justo antes de lanzar la
  consulta y `end("filter")` en `loaded`/`complete`/`failed` y en cancelación;
  `begin` es idempotente, `end` de token desconocido no hace nada y
  `_shutdown_background_work` ya llama a `clear()`. Cero transiciones espurias:
  no se abre el token para validar etiquetas ni para un filtro que no llega a
  lanzarse.
- La prioridad de capas de `StatusBar._apply_message_text` (error > mensaje >
  ayuda > pinned) y `refresh_right` se conservan. `set_busy` y el glifo de
  movimiento reducido son competencia del indicador ya integrado: no se tocan.
- `/` no se unifica con `/texto/` (P8). `search_text` es el término **incremental**
  sobre el resultado ya filtrado en SQL: `_matches_filter` solo mira el índice;
  un segundo `/` sustituye el anterior y `Esc` retira solo lo incremental.
  `filter off` es el único modo de quitar el filtro. Recuentos: N = visibles
  bajo filtro+búsqueda, M = `count_present_photos()` sin filtrar (D8), que el
  worker ya entrega como `total`.
- Nada se persiste (P6/P7): `filter off` es solo de sesión y el siguiente
  arranque vuelve a aplicar `#fav` (ADR 0011 intacto). `:tag` desaparece sin
  alias (P11); no se crean etiquetas (D3); no hay negación, comodines de usuario,
  rangos, GPS, filtros guardados ni autocompletado (P1–P5 y P9 diferidos).

---

## 3. Tareas

### [x] S1 — C.1: vocabulario `:filter` y `:filter off` (2026-11-29)

1. En `src/foto/ui/commands.py:COMMANDS`, retira `Command("tag", …)` y añade
   `Command("filter", "filtrar fotos (:filter <expresión>)")` y
   `Command("filter off", "quitar el filtro")` en la misma posición. No añadas
   `Command("filter <expresión>")`: la tabla documenta nombres de comando, no
   ejemplos con términos de usuario.
2. Conserva las otras siete entradas carácter a carácter y el orden de la tabla.
   La descripción de `filter` no incluye `#`, `,` ni paréntesis para no romper
   `_command_names`.
3. Añade en `tests/test_ui_retired_features.py` un test estilo
   `test_tag_command_has_no_trace` que compruebe que `":tag"` no aparece en
   `src/foto/ui/*.py`, `docs/diseno-ui.md` ni `src/foto/resources/ayuda.md`, y
   que `":filter"` sí aparece en la tabla de comandos de la ayuda.
4. Verifica en solitario: `uv run pytest -q tests/test_ui_documented_features.py tests/test_ui_retired_features.py`.

> Nota: P11 es retirada total, sin alias. `:tag` debe caer en «comando
> desconocido»; no lo reenvíes a `filter`.

### [x] S2 — C.2: despacho y validación de etiquetas (2026-11-29)

1. En `src/foto/ui/window.py:_run_command`, sustituye la rama `tag`/`tag ` por
   `filter`/`filter ` y delega en `_handle_filter_command(command[6:].strip())`.
   Las ramas `q`, `quit`, `help`, `locations` y `sort` no cambian.
2. Crea `_handle_filter_command(argument)`:
   - `parse_filter(argument)`; con `FilterSyntaxError` muestra
     `status.show_error(str(exc))` (mensaje y `.offset` carácter a carácter) y
     **no** cambia el filtro ni lanza recarga.
   - Con `expr is None` (`off`, cadena vacía) llama a `_reload_filter(None)`
     (S6).
   - Valida **todos** los `TagTerm` del AST contra `self.tag_catalog` con
     `find_tag_in_catalog` (D3); normaliza con `normalize_filter_term` y compara
     con el nombre normalizado del catálogo. Si cualquier etiqueta falta,
     muestra `etiqueta desconocida: <nombre>` y aborta **toda** la consulta: el
     filtro activo y su pinned quedan intactos. Sin vocabulario (demo/tests),
     aplica la misma excepción que `_handle_tag_command`: normalizar sin crear.
   - Guarda `self._filter_expr = expr` solo después de validar y llama a
     `self._reload_filter(expr)`.
3. Elimina `_handle_tag_command`, `_deactivate_tag_filter` y `_set_tag_filter`
   o conviérte los puntos que aún se usen (p. ej. el arranque con `fav`) para
   que fijen `_filter_expr` **sin** llamar a `_apply_filter` con lógica de
   etiqueta. `set_photos`, `append_photos` y `_finish_two_phase_startup` no deben
   revivir un `_tag_filter` anterior: el estado del filtro lo decide el worker
   que entrega los datos.
4. Reescribe en `tests/test_ui_tags.py` los tests que llaman literalmente
   `_run_command("tag …")` para usar `:filter` con un `MainWindow` sembrado, y
   añade: precedencia `#david, #eva #fav`, error de sintaxis exacto, etiqueta
   desconocida en una expresión compuesta sin cambio de estado, y `:tag` como
   comando desconocido.

> Nota: el parser es puramente sintáctico (Fase A) y no abre catálogo: la
> validación es exclusivamente de la UI. No muevas `find_tag_in_catalog` a
> `core/` ni modifiques `storage/tags.py`.

### [x] S3 — C.3: recarga en segundo plano y reemplazo de estado (2026-11-29)

> Nota (2026-11-29): `load_library_phases` recibe también el keyword
> `single_phase` y el worker el flag `filter_mode`, para que `filter off`
> (expresión `None`) use la misma fase única que una consulta con expresión.
> `_start_library_load` añade `filter_mode` para elegir los slots sin confundir
> «off» con el arranque. La espera del worker anterior bombea eventos: un
> `QThread.wait()` directo deja encolada la señal `library_complete → quit`.

1. En `src/foto/ui/app.py`, amplía `LibraryLoadWorker.__init__` con
   `filter_expr: FilterExpr | None = None` y haz que `load()` elija el camino:
   con `filter_expr is not None`, llama a `load_library_phases(...,
   filter_expr=..., should_continue=..., on_first_phase=...)` en modo de una
   sola fase (`has_more=False`, sin fase 2 de favoritas); sin él, conserva el
   camino actual byte a byte. Mismas señales, `cancel()` y bloque `finally`.
2. Amplía `load_library_phases` con el parámetro keyword-only `filter_expr`:
   cuando no sea `None`, usa `_library_snapshot(..., filter_expr=...)` con
   `tag_kind=None`, mantiene `total = catalog.count_present_photos()` sin filtrar
   (D8), `prepare_photos` en el hilo del worker y una sola conexión; no calcula
   `favorite_filter` ni la fase 2. El camino de arranque sin el parámetro sigue
   idéntico (ADR 0011, Fase B).
3. Define en `PhotoWindow` el hook `_reload_filter(expr)` con una implementación
   base que informa (`status.show_error`) de que el filtro requiere catálogo:
   la demo y los tests sin `MainWindow` siguen funcionando sin un worker.
   Factoriza `_start_library_load(library_path, metadata_dir, *,
   filter_expr=None)` para crear el worker, el `QThread` y las conexiones,
   conectando las señales a los slots de arranque o a los nuevos slots de filtro
   según el modo. Implementa `MainWindow._reload_filter(expr)`: cancela y espera
   el worker anterior si sigue vivo, descarta sus señales tardías, guarda la
   expresión pendiente y lanza el nuevo con `_start_library_load(...,
   filter_expr=expr)`.
4. En los slots `_on_filter_loaded` / `_on_filter_complete` / `_on_filter_failed`,
   ignora señales de cargas canceladas; al terminar, reemplaza `self.photos`,
   `_search_index`, `_grid_items`, `_visible_keys_cache`,
   `_visible_positions_by_key`, selección, `_total_count` y pinned llamando a
   `set_photos(..., prepared=...)`, y cierra el token `"filter"` (el `begin` se
   añade en S4). Usa el
   `total` del worker para «N de M». No acumules el resultado de una fase 2 ni
   restaures un filtro anterior desde `set_photos`/`append_photos`.
5. Verifica con un test que, tras `:filter #fav`, `len(window.photos)` es el
   número de favoritas del banco y ninguna foto de fuera del filtro está en
   `self.photos` ni en el `_search_index`.

> Nota: una sola conexión `mode=ro` y un solo worker por consulta; `cancel()` es
> cooperativo y `LibraryLoadCancelled` no entrega parciales. No crees un
> `FilterLoadWorker`, un segundo `QThread` ni una consulta síncrona en el hilo de
> UI. No reordienes globalmente en el arranque.

### [x] S4 — C.4: feedback «estableciendo filtro…» y token `"filter"` (2026-11-29)

1. Justo antes de lanzar la consulta en `_reload_filter`:
   `self.activity.begin("filter")`, `status.set_pinned("estableciendo filtro…")`
   y `set_library_loading(True)` si la rejilla queda vacía. El texto y el
   indicador son dos canales independientes: `begin` no escribe texto y
   `set_pinned` no enciende el indicador.
2. En resultado: pinned `filtro: <expresión>` (texto introducido, recortado) y
   `end("filter")`; en `off`, pinned vacío; en error, `status.show_error(str(exc))`
   y `end("filter")`; en cancelación por `Esc`, nuevo `filter` o apagado,
   `end("filter")` y pinned del filtro vigente. `clear()` del apagado cubre
   también el token. Sin `QTimer`, `QPropertyAnimation` ni hilo nuevo.
3. Conserva la prioridad error > mensaje > ayuda > pinned y `refresh_right`:
   un `show_message` temporal no debe borrar el error ni el pinned definitivo.
   No toques `ui/activity.py`, `ui/panels.py` ni `ui/theme.py`.
4. Añade tests que fijen: pinned durante la consulta (worker pausado con un
   `threading.Event`), pinned final, error, cancelación y **una sola subida y
   una sola bajada** de `busy_changed` por recarga (contador de transiciones).

> Nota: el token `"filter"` ya está reservado en la feature del indicador; no
> lo renombres ni lo dupliques. Con movimiento reducido el glifo ya queda quieto:
> no añadas lógica de animación aquí.

### [x] S5 — C.5: `/` acotado e incremental sobre el filtro (2026-11-29)

> Nota (2026-11-29): además de `needle in _search_index`, `_matches_filter`
> comprueba pertenencia a `_filter_keys` (el conjunto de claves entregado por
> la consulta SQL). Sin esa comprobación la fase 2 del arranque en dos fases
> haría visibles las fotos no favoritas que ADR 0011 añade después. No se
> comparan nombres de etiqueta en la UI ni se reconsulta la BD por tecla.

1. En `window.py:_matches_filter`, elimina el parámetro/estado de etiqueta: la
   visibilidad es solo `needle in self._search_index.get(photo.key, "")`.
   `_apply_filter` deja de leer `_tag_filter` y `_note_filter_change` solo
   registra el texto de búsqueda. El índice se construye en `set_photos` sobre
   el conjunto ya filtrado en SQL: ninguna foto fuera del filtro existe en
   `self.photos`.
2. `filter /texto/` sigue siendo un término persistente del filtro (compilado en
   SQL por la Fase B). `/` es un término **incremental** que se ANDa con él: un
   segundo `/` sustituye `search_text` (no acumula), `Esc` retira solo lo
   incremental y deja el filtro intacto, y `filter off` es el único modo de
   quitar el filtro. No unifiques ambos caminos (P8).
3. `_update_counts` muestra «N de M» con M = `_total_count` del catálogo y N =
   visibles bajo filtro+búsqueda (D8), y `_update_empty_state` usa textos de
   «Sin coincidencias» acotados al filtro activo, sin menciones a `:tag`.
4. Añade tests que demuestren que una foto con el mismo nombre que otra, pero
   fuera del filtro, **nunca** aparece en los resultados de `/`, que un segundo
   `/` sustituye al anterior y que `Esc` no quita el filtro.

> Nota: no recompiles SQL por tecla de `/`. La búsqueda se resuelve en memoria
> sobre el resultado ya materializado; recargar por cada pulsación rompería D9.

### [x] S6 — C.6: `filter off` y `:filter` sin argumento (2026-11-29)

1. Trata `parse_filter("off")` y `parse_filter("")` como `None` (ya lo hace la
   Fase A): ambos llaman a `_reload_filter(None)`, que recarga todas las fotos
   sin filtro y con el orden canónico que entrega `prepare_photos`, con el mismo
   feedback de S4.
2. El efecto es **solo de sesión** (P6/P7): no se escribe configuración, no se
   toca el filtro `fav` del arranque y ADR 0011 sigue intacto. Un nuevo arranque
   vuelve a aplicar `filter #fav`. `filter off` no apila ni se recuerda (P14).
3. Añade tests de: `off` restaura el total y el orden canónico, `filter` sin
   argumento hace lo mismo, y arranque tras `off` con favoritas sigue ligero y
   en dos fases.

> Nota: no introduzcas persistencia de ningún tipo (ni `QSettings`, ni
> `config.toml`, ni columnas nuevas). `off` es solo un `filter_expr=None`.

### [x] S7 — C.7: documentación y contrato comandos ↔ ayuda (2026-11-29)

> Nota (2026-11-29): en `ayuda.md` la gramática va como párrafo en negrita,
> no como un `###` nuevo: `help_sections()` indexa cualquier encabezado que
> empiece por `##` y un `###` rompía el contrato del índice de ayuda con
> `tests/test_ui_help.py`. En `docs/diseno-ui.md` sí es una subsección `####`,
> fuera de la tabla de comandos que parsea `_command_names`.

1. En `src/foto/resources/ayuda.md` y `docs/diseno-ui.md`, sustituye la fila de
   `:tag` en la **tabla de comandos** por `filter` / `filter off`, con la misma
   semántica que el código. Añade una subsección nueva «Lenguaje de consulta»
   **fuera de la tabla** con la gramática (`#`, `%`, `/texto/`, espacio = AND,
   coma = OR, paréntesis, `off`) y ejemplos como `#david, #eva #fav` y
   `%madrid`; `_command_names` separa celdas por `,` y `/` y no entiende
   `#david, #eva`.
2. Actualiza los textos que sigan anunciando `:tag` como filtro en
   `docs/diseno-ui.md` (incluida la sección de etiquetas), `README.md` (las
   referencias de filtrado por etiqueta), `AGENT.md` (estado actual) y
   `docs/adr/0009-indexado-apple-photos.md`. En `docs/adr/0006-etiquetas.md`,
   añade una nota corta de retirada total allí donde `:tag` aparece como filtro,
   conservando el texto histórico y sin cambiar decisiones cerradas. No se crea
   ADR 0012 ni se edita ADR 0011.
3. Comprueba `rg -n ':tag' README.md AGENT.md docs src`: no debe quedar ninguna
   mención viva a `:tag` como comando fuera de notas históricas explícitas de
   retirada en los ADR. La tabla de comandos, la ayuda integrada y `COMMANDS`
   deben seguir en paridad bidireccional (`test_ui_documented_features.py`).
4. Actualiza el texto de estado vacío de `_update_empty_state` para que ya no
   diga «:tag sin nombre quita el filtro».

> Nota: la gramática se documenta fuera de la tabla de comandos; meter `#david,
> #eva` en una celda rompe el parser de `_command_names`. No reescribas el
> informe `prompts/filtro-lenguaje-consultas.md`.

### [x] S8 — C.8: tests de UI (2026-11-29)

> Nota (2026-11-29): los tests que antes pilaban el filtro por nombre de
> etiqueta ahora siembran un catálogo real y ejercitan `:filter` con
> `MainWindow`, o fijan directamente el conjunto de claves del SQL en la
> ventana base. El segfault intermitente de PySide6 apareció durante la
> ejecución de varios ficheros; se repitió la ejecución y cada fichero aislado
> pasó, sin cambiar código ajeno a C para «arreglarlo».

1. Reescribe los tests que llaman literalmente `_run_command("tag …")` en
   `tests/test_ui_tags.py`, `tests/test_ui_progressive.py`,
   `tests/test_ui_two_phase_startup.py`, `tests/test_ui_locations.py` y
   `tests/test_ui_documented_features.py`. Usa el patrón existente de
   `MainWindow` con catálogo sembrado y bombeo de eventos (_bombear/qapp), nunca
   `sleep` largo ni reloj.
2. Añade cobertura de: pinned «estableciendo filtro…» y pinned final; `off` y
   `:filter` sin argumento; `/` acotado y sustitución incremental; cancelación
   por `Esc` y por nuevo `filter` sin resultados parciales; token `"filter"` con
   una sola transición; recuentos «N de M» con M del catálogo; y retirada total
   de `:tag`. No dupliques los tests de geometría, movimiento reducido ni textos
   de `tests/test_ui_status_bar.py` (Fase B del indicador).
3. Ningún test modifica la fototeca del dueño ni los originales; usa `tmp_path`
   y `write_image`. Verifica los ficheros sueltos antes de seguir:

   ```sh
   QT_QPA_PLATFORM=offscreen uv run pytest -q \
     tests/test_ui_commands.py tests/test_ui_search.py tests/test_ui_tags.py \
     tests/test_ui_documented_features.py tests/test_ui_retired_features.py \
     tests/test_ui_progressive.py tests/test_ui_two_phase_startup.py \
     tests/test_ui_locations.py
   ```

> Nota: el *segfault* intermitente ya documentado es inestabilidad previa del
> entorno; repite la ejecución y regístralo, no cambies código para «arreglarlo».

### [x] S9 — P12: recarga inmediata al conmutar `f` (2026-11-29)

1. En `window.py:_toggle_favorite`, tras la escritura persistida correcta y con
   el estado optimista ya aplicado, si `self._filter_expr is not None`, llama a
   `self._reload_filter(self._filter_expr)` con el mismo feedback de S4. La foto
   debe desaparecer al desfavoritarla bajo `#fav` sin intervención del usuario.
   Con cambio solo en memoria (demo/tests sin conexión) no hay recarga.
2. Si `toggle_favorite` falla, revierte el cambio optimista como hoy, muestra el
   error y **no** recarga. Si el catálogo devuelve un estado distinto del
   optimista, aplica el estado final antes de recargar.
3. Añade tests para el arranque con `#fav` y para `:filter #fav`: desfavoritar
   la foto actual reduce `len(window.photos)` y elimina su clave de
   `_visible_keys_cache`; favoritar una foto ausente del filtro bajo `off` no
   dispara recarga innecesaria.

> Nota: no escribas en los originales y no cambies la semántica de `f` (ADR
> 0006): la escritura inmediata y la reversión ante fallo se conservan. La
> recarga es una consecuencia de «solo hay fotos del filtro en memoria».

### [x] S10 — Verificación, medición y reporte (2026-11-29)

1. Ejecuta desde la raíz del repo:

   ```sh
   git status --short
   git diff --stat
   QT_QPA_PLATFORM=offscreen uv run pytest -q \
     tests/test_filter_query.py tests/test_filter_query_sql.py \
     tests/test_catalog_system_tag_filter.py tests/test_ui_search.py \
     tests/test_ui_tags.py tests/test_ui_documented_features.py \
     tests/test_ui_retired_features.py tests/test_ui_progressive.py \
     tests/test_ui_two_phase_startup.py
   uv run pytest -q
   uv run ruff check .
   ```

2. Comprueba: suite completa en verde con el total real de tests (1307 previos
   más los nuevos, o el total que haya), `ruff` limpio y que los únicos ficheros
   modificados son `src/foto/ui/{commands,window,app}.py`, los ficheros de tests
   indicados, los tres ficheros de documentación de usuario, las notas de ADR y
   este prompt como registro. Confirma que `core/filter_query.py`,
   `storage/filter_sql.py`, `storage/catalog.py`, `core/library.py`,
   `ui/activity.py`, `ui/panels.py`, `ui/theme.py`, ADR 0011, los ADR 0012 y los
   prompts del dueño siguen intactos; sin cambios de esquema ni dependencias.
3. Sin flag de bench nuevo: reporta `len(window.photos)` y el tiempo hasta el
   pinned «estableciendo filtro…» y hasta el resultado en cinco repeticiones
   sobre el banco sintético de los tests (mediana, mínimo y p95), y compara con
   las cifras medidas de la Fase B (`--filter-sql`: 65.2 ms de consulta, 1250
   objetos). Si el tiempo de recarga no cumple el objetivo de fluidez, regístralo
   como desviación: **no** reabras D7 (FTS5) ni cambies el esquema. Puedes
   ejecutar `--filter-sql` para reconfirmar la línea base, sin modificar el
   script.
4. Rellena el § 6 con tests nuevos, total real de la suite, resultado de `ruff`,
   cifras antes/después, contadores del worker y desviaciones. **No hagas commit
   ni push.**

> Nota: si una verificación falla, marca la tarea como no cerrada y corrígela
> antes de continuar; no reordenes ni borres tareas del resumen.

---

## 4. Fuera del alcance de este prompt

- **Fase A** (`A.1`–`A.4`) y **Fase B** (`B.1`–`B.5`): no reescribas
  `core/filter_query.py`, los helpers de `storage/tags.py`,
  `storage/filter_sql.py`, la API de `Catalog`, `core/library.py` ni la enmienda
  de ADR 0006; solo consumes su contrato. La ampliación de `load_library_phases`
  en S3 es una extensión de `ui/app.py`, no un cambio de esquema ni de SQL.
- **Fase D** y propuestas P1–P5 y P9: diferidas, sin autorización. No se
  implementan ni se deciden aquí: sin negación, comodines de usuario, rangos,
  GPS, filtros guardados ni autocompletado con `Tab`.
- Persistencia del filtro (P6/P7), unificación de `/` con `/texto/` (P8),
  apilamiento de filtros (P14), taxonomía por tipo (P13) ni resolución por GPS
  (P4). `P10` ya está resuelta: no se amplía el texto fijado ni se añade un
  widget nuevo.
- Cambios de esquema, migraciones, índices, FTS5, ADR 0011, ADR 0012 nuevo, red,
  geocodificación ni dependencias nuevas.
- Cambios en `ui/activity.py`, `ui/panels.py`, `ui/theme.py`, `storage/`,
  `core/`, `tests/test_activity.py`, `tests/test_ui_status_bar.py` ni en los
  modos existentes de `scripts/bench_arranque.py`: no se añade ningún flag.
- `git commit`, `git push`, cambios de configuración de git y escritura en los
  originales de la fototeca del dueño.

---

## 5. Definición de done

- [x] `COMMANDS` expone `filter` y `filter off`, sin rastro de `:tag`, con el
       contrato ayuda ↔ `docs/diseno-ui.md` en verde en los dos sentidos.
- [x] `:filter` parsea, valida todas las etiquetas contra `tag_catalog` sin
       crearlas y rechaza la consulta completa ante un error de sintaxis o una
       etiqueta desconocida, sin tocar el filtro vigente.
- [x] La recarga usa el mismo `LibraryLoadWorker` en modo de una sola fase, con
       cancelación cooperativa, sin resultados parciales y con `self.photos` y
       el índice reducidos al resultado SQL.
- [x] «estableciendo filtro…» aparece antes de la consulta y el token `"filter"`
       enciende y apaga una sola vez en resultado, error y cancelación, sin
       nuevos hilos, temporizadores ni widgets.
- [x] `/` es incremental sobre el resultado filtrado, un segundo `/` sustituye
       al anterior, `Esc` quita solo lo incremental y `filter off` es el único
       modo de quitar el filtro; recuentos «N de M» con M del catálogo.
- [x] `filter off` y `:filter` sin argumento restauran todas las fotos y el
       orden canónico, sin persistencia y con el arranque `#fav` intacto.
- [x] Ayuda, `docs/diseno-ui.md`, `README.md`, `AGENT.md` y las notas de ADR
       actualizadas; gramática documentada fuera de la tabla de comandos.
- [x] P12: desfavoritar bajo `#fav` recarga y elimina la foto al instante, con
       la reversión y el mensaje de error intactos.
- [x] Suite completa en verde con el total real de tests y
       `uv run ruff check .` limpio; medición y § 6 rellenados; sin commits ni
       pushes y sin ficheros nuevos en el repo.

---

## 6. Reporte de ejecución (2026-11-29)

**Tests nuevos:** 13 (`tests/test_ui_tags.py`: precedencia del AST en la UI,
error de sintaxis exacto, etiqueta desconocida en expresión compuesta sin
cambio de estado, retirada del comando antiguo, resultado SQL en memoria,
fijado e indicador durante/tras la consulta, fallo, cancelación, `/` acotado,
`off` solo de sesión, recarga por `f`; `tests/test_ui_retired_features.py`:
`test_tag_command_has_no_trace`). **Suite completa:** 1320 passed (los 1307
previos siguen en verde; 1320 = 1307 + 13). **`uv run ruff check .`:** limpio.

**Cifras antes/después** (banco sintético de 25 000 fotos, 1250 favoritas, 5
repeticiones, `offscreen`; mediana con mínimo entre paréntesis y p95):

| Métrica | Antes | Después | Veredicto |
| --- | ---: | ---: | --- |
| Objetos `Photo` en memoria tras `:filter #fav` | 25 000 | 1250 (1250) | OK: solo el resultado SQL |
| Tiempo hasta «estableciendo filtro…» | n/a | 25,0 ms (0,3) · p95 26,3 ms | OK: texto inmediato |
| Tiempo hasta el resultado | n/a | 502,1 ms (342,1) · p95 535,7 ms | OK: consulta 65,9 ms + populate de 1250 ítems |
| Transiciones de `busy_changed` por recarga | 0 | 2 (una subida, una bajada) | OK: sin transiciones espurias |
| Coincidencias de `/` fuera del filtro | posibles | 0 | OK: test con dos fotos del mismo nombre |

Línea base reconfirmada con `scripts/bench_arranque.py --filter-sql
--repeticiones 5 --fotos 25000`: consulta `#fav` sin materializar 65,9 ms de
mediana (mín 65,7; p95 69,1), consulta + materialización 192,9 ms y 1250
objetos. Frente a la Fase B (65,2 ms) la consulta se mantiene; frente a la
estimación de 500 objetos del informe § 4, el banco real sigue dando 1250
porque `_construir_biblioteca` marca 1 de cada 20. El tiempo hasta el resultado
incluye el populate de la rejilla, no solo la consulta: es el coste de
reemplazar la biblioteca completa, no una regresión del SQL.

**Verificaciones.** `tests/test_ui_documented_features.py` +
`tests/test_ui_retired_features.py`: en verde (S1). Subconjunto S8 de ocho
ficheros de UI: 225 tests en verde. Subconjunto S10 y suite completa: 1320 en
verde; `uv run ruff check .` sin incidencias. `git status --short` muestra
solo los ficheros previstos (`ui/{commands,window,app}.py`, retoque de un
docstring en `presentation.py`, tests indicados, ayuda/diseño/README/AGENT y
notas de ADR); `core/filter_query.py`, `storage/filter_sql.py`,
`storage/catalog.py`, `core/library.py`, `ui/activity.py`, `ui/panels.py`,
`ui/theme.py`, ADR 0011 y los prompts del dueño siguen intactos. Sin cambios
de esquema ni dependencias. El segfault intermitente de PySide6 con Python
3.15.1 apareció en la verificación inicial, en varias ejecuciones del
subconjunto S10 y en 2 de 4 ejecuciones completas; los ficheros aislados y
una ejecución completa posterior pasaron sin cambios de código ajenos a C.

**Desviaciones:** las registradas en las notas `[x]` de S1–S10: espera al
worker anterior bombeando eventos, flags `single_phase`/`filter_mode` para
que `off` también sea una sola fase, `_filter_keys` para conservar el arranque
en dos fases, y el párrafo en negrita de la ayuda para no romper el índice de
secciones. **Sin commits ni pushes.**
