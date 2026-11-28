# Prompt — Ejecutar Fase C: conexión de las fuentes de trabajo

> Prompt autocontenido y ejecutable por un agente. Cubre **solo** las tareas
> **C.1–C.6** del informe [`indicador-actividad-ui.md`](indicador-actividad-ui.md)
> (§§ 0, 1, 3 «Fase C», 4, 5, 6, 7 y 8). Parte de que D1–D6 están cerradas por el
> product owner (§ 6 del informe), de que **D7** se ejecutó en la Fase A
> ([`ejecutar-indicador-actividad-fase-a.md`](ejecutar-indicador-actividad-fase-a.md),
> `ActivityTracker`) y de que **D9 y D10** se ejecutaron en la Fase B
> ([`ejecutar-indicador-actividad-fase-b.md`](ejecutar-indicador-actividad-fase-b.md),
> `ActivityIndicator` a 110 ms, `reduced_motion_enabled()`, `StatusBar.set_busy`).
> **Aquí se cierran D8 (agregación por lote/generación, no por tarea) y D11 (sin
> retardo de visibilidad)** con las decisiones de § 2. La Fase D sigue sin
> autorizar y C.5 es solo contrato: no se implementa la recarga por filtro.
> **No reescribas el contrato: este prompt lo consume y lo extiende.**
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
| S1 | C.1: token `"catalog"` en `src/foto/ui/app.py` | [x] 2026-11-29 |
| S2 | C.2: token `"populate"` en `src/foto/ui/window.py` | [x] 2026-11-29 |
| S3 | C.3: señal `busy` de `ThumbnailService` + token `"thumbnails"` | [x] 2026-11-29 |
| S4 | C.4: token `"viewer"` en la decodificación del visor | [x] 2026-11-29 |
| S5 | C.5: contrato del token `"filter"` (sin implementación) | [x] 2026-11-29 |
| S6 | C.6: tests de transiciones, agregación y medición del contador | [x] 2026-11-29 |
| S7 | Verificación de la suite, `ruff` y reporte | [x] 2026-11-29 |

---

## 0. Misión

Estado medido partiendo del informe § 1 y de los reportes de las fases A y B
(§ 6 de cada prompt), verificado de nuevo en este árbol (`8d0adb7`):

| Operación | Coste / valor medido | Dónde ocurre hoy |
| --- | ---: | --- |
| Tests colectados | 1273 | `QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q` |
| Registrador de ocupación | presente | `ActivityTracker` en `ui/activity.py` (Fase A) |
| Widget y delegación | presentes | `ActivityIndicator` + `StatusBar.set_busy` (Fase B) |
| Fuentes que encienden el indicador | 0 | ninguna llamada a `begin()`/`set_busy(True)` fuera de los tests |
| Emisiones reales de `busy_changed` | 0 | no hay productor en la aplicación |
| Tokens reservados por el contrato | 5 | `catalog`, `populate`, `thumbnails`, `viewer`, `filter` (§ 3 C.1–C.5) |

**Objetivo de este prompt:** que el indicador se encienda por fin con trabajo
real —worker del catálogo, populate por lotes, miniaturas y decodificación del
visor— y se apague en éxito, error y cancelación **sin transiciones espurias**,
con un solo token agregado por lote/generación, sin tocar textos visibles,
recuentos, teclas ni la prioridad prompt > error > ayuda > recuento. Al terminar
la Fase C el cambio pedido queda completo; la quinta fuente (`"filter"`) queda
solo como nombre reservado para el informe de filtros.

**Cifras de partida:** 1273 tests colectados, suite en verde en el reporte de la
Fase B (con *segfaults* intermitentes previos conocidos en
`test_ui_two_phase_startup.py`, ver S7). No hay script de bench en el repositorio
y no se añade uno: la medición de C.6 es el **contador de transiciones** de
`ActivityTracker.transition_count` sobre el banco sintético de los tests. Las
cifras de latencia (< 100 ms), coste del `QTimer` (~9 fps) y transiciones del
informe § 4 son **hipótesis**: esta fase las mide o las deja marcadas como no
medidas, pero no las da por verificadas sin evidencia. Compara siempre con el
número real de tests del árbol, no con el 1254 del informe ni con el 1273 de
aquí si ha cambiado.

---

## 1. Lectura obligatoria antes de tocar código

1. `AGENT.md` — reglas no negociables: originales intactos, sin Qt en
   `core/`/`storage/`, sin dependencias nuevas, sin `git commit`/`push` sin
   permiso, identificadores en inglés, docstrings y textos en español.
2. `README.md` — alcance, arquitectura y roadmap. Para cambios de UI, también
   `docs/diseno-ui.md`, en particular la subsección «Indicador de actividad»
   que la Fase A añadió tras «Apertura de la sesión».
3. `prompts/indicador-actividad-ui.md` — §§ 0, 1, 3 (Fase C), 4, 5, 6 (D1–D11),
   7 y 8. Es el contrato; no lo edites.
4. `prompts/ejecutar-indicador-actividad-fase-a.md` — § 2 (API que consumes:
   `begin`, `end`, `clear`, `active`, `transition_count`) y § 6 (reporte).
   `prompts/ejecutar-indicador-actividad-fase-b.md` — § 2 (API que consumes:
   `ActivityIndicator`, `StatusBar.set_busy`, `reduced_motion_enabled`) y § 6.
   **No reescribas** `ui/activity.py`, `ui/panels.py`, `ui/theme.py` ni sus
   tests.
5. `docs/adr/0011-arranque-progresivo.md` — contexto de la carga en dos fases y
   de la cancelación cooperativa. `docs/adr/0001-configuracion.md` — la
   configuración se lee fuera de la UI; por eso aquí no se lee `config.toml`.
   **Ninguno se modifica.**
6. Código real, localizando por **nombre de función** (las líneas son una foto y
   pueden desplazarse):
   - `src/foto/ui/app.py`: `MainWindow.__init__` (~626), `_start_library_load`
     (~678), `_shutdown_background_work` (~706), `_on_library_loaded` (~741),
     `_on_library_complete` (~793), `_finish_two_phase_startup` (~819),
     `_on_library_failed` (~833), `closeEvent` (~849).
   - `src/foto/ui/window.py`: `PhotoWindow.__init__` (~366), `_populate_grid`
     (~676), `append_photos` (~739), `_populate_next_batch` (~951),
     `_finish_populate` (~973), `_cancel_populate` (~1012),
     `set_library_loading` (~1078), `set_photos` (~1144),
     `_ensure_image_loaded` (~1779), `_on_image_loaded` (~1795),
     `_on_image_failed` (~1812), `shutdown_background_work` (~2519).
   - `src/foto/ui/thumbnails.py`: `ThumbnailSignals` (~167),
     `ThumbnailService.__init__` (~224), `load_visible` (~251), `cancel_all`
     (~264), `shutdown` (~273), `_dispatch` (~279), `_on_loaded` (~301),
     `_on_failed` (~308).
   - `src/foto/ui/panels.py`: `StatusBar.set_busy` (~624) y
     `StatusBar.retheme` (~628) — se consumen, **no se tocan**.
   - `src/foto/ui/activity.py`: `ActivityTracker` (~24) — se consume, **no se
     modifica**; el contador ya existe (`transition_count`).
7. Tests de referencia: `tests/test_activity.py` (contador y transiciones),
   `tests/test_ui_status_bar.py` (timer y textos con `busy=True`),
   `tests/test_ui_progressive.py`, `tests/test_ui_two_phase_startup.py` y
   `tests/test_ui_worker_preparation.py` (los tres se amplían en S6), además de
   las factorías de `tests/ui_factories.py` y `write_image` en
   `tests/conftest.py`.

Antes de modificar nada, comprueba el estado del repositorio y ejecuta la
verificación disponible:

```sh
git status --short
uv run pytest -q
uv run ruff check .
```

`prompts/indicador-actividad-ui.md`, `prompts/filtro-lenguaje-consultas.md` y
`prompts/ejecutar-indicador-actividad-fase-a.md` están sin seguimiento: son
ficheros del dueño, **no los modifiques** salvo este prompt, que se actualiza
como registro de tareas. `prompts/ejecutar-indicador-actividad-fase-b.md` sí está
versionado y tampoco se toca. Registra el total real de tests; no asumas que
sigue siendo 1273.

---

## 2. API que debe quedar al terminar

```python
# src/foto/ui/activity.py — SIN CAMBIOS; se consume tal cual
#   tracker.busy_changed -> StatusBar.set_busy   (conectado en MainWindow)

# src/foto/ui/app.py — MainWindow: dueño del registrador
self.activity: ActivityTracker
def _on_thumbnails_busy(self, busy: bool) -> None: ...

# src/foto/ui/window.py — PhotoWindow: parámetro nuevo, opcional
def __init__(..., activity: ActivityTracker | None = None) -> None: ...
def _begin_activity(self, token: str) -> None: ...   # no-op si no hay tracker
def _end_activity(self, token: str) -> None: ...     # no-op si no hay tracker

# src/foto/ui/thumbnails.py — ThumbnailService: señal agregada por generación
busy = Signal(bool)   # emite solo en transiciones 0↔1 de tareas activas
```

**Decisiones cerradas en este prompt:**

- **D8 — agregación:** un token por **lote/generación**, nunca por
  `QRunnable`. `ThumbnailService.busy` se gobierna por `len(self._running)` y
  emite solo cuando pasa de 0 a >0 o de >0 a 0; `MainWindow` traduce esa señal
  al token `"thumbnails"`. Para la decodificación del visor, un único token
  `"viewer"` mientras `_loading_keys` no esté vacío. Se descarta un token por
  tarea: produciría decenas de parpadeos por pasada.
- **D11 — retardo:** **ninguno**. No hay retardo de visibilidad ni de apagado;
  `busy_changed` gobierna directamente `set_busy`. «Al cesar el trabajo, ocultar»
  es literal. Si D-a se aprobara después, sería otra feature.
- **Dos desviaciones del informe C.1/C.4, cerradas aquí con recomendación:**
  1. El informe dice `end("catalog")` solo en `_finish_two_phase_startup` y
     `_on_library_failed`. Ese método **no se llama cuando no hay fase 2**
     (`has_more == False`), así que el token quedaría colgado en el arranque
     normal. Se añade `end("catalog")` en `_on_library_complete` cuando
     `not self._has_more` (S1). `end` es idempotente, así que un cierre doble no
     produce transición extra.
  2. El informe cita `window.py:_request_image`; en este árbol esa función se
     llama **`_ensure_image_loaded`**. Se usa el nombre real (S4) y se anota la
     diferencia en el reporte.

**Invariantes del contrato:**

- El tracker se crea en `MainWindow.__init__` **antes** de `super().__init__`
  (para poder pasarlo a `PhotoWindow`) y se conecta a `self.status.set_busy`
  **justo después** de `super().__init__` y **antes** de cualquier `begin`.
  No se crea ningún otro tracker ni señal hacia la barra.
- `PhotoWindow` acepta `activity` como parámetro **keyword-only** con valor
  por defecto `None`; los dos helpers `_begin_activity`/`_end_activity` no hacen
  nada cuando es `None`. La demo (`prototype.py`) y los tests que construyen
  `PhotoWindow` siguen funcionando sin cambios.
- Tokens en juego: `"catalog"`, `"populate"`, `"thumbnails"` y `"viewer"`.
  `"filter"` queda **reservado** (S5), sin llamadas `begin`/`end` en este prompt.
- `begin`/`end` llegan **solo al tracker**; `set_library_loading`, `set_pinned`,
  `show_message`, `show_error`, `refresh_right` y los recuentos quedan
  carácter a carácter. El texto y el indicador son dos canales independientes.
- El tracker se manipula **solo desde el hilo de UI**. La señal `busy` de
  `ThumbnailService` se emite desde slots del hilo de UI (`_dispatch`,
  `_on_loaded`, `_on_failed`, `cancel_all`), nunca desde `ThumbnailTask.run`.
- `busy_changed` emite solo en 0↔1; `transition_count` es la métrica de C.6.
  Como los tokens se solapan (por ejemplo, `"populate"` empieza mientras
  `"catalog"` sigue activo), **un arranque continuo produce una sola subida y
  una sola bajada**, no una por fuente. La hipótesis «1 para `catalog` + 1 para
  `populate`» del informe § 4 se contrasta con la medición y se corrige en el
  reporte de este prompt; no se edita el informe.
- No se crean hilos ni temporizadores nuevos: se reutilizan el `QThread` del
  worker, el `QThreadPool` de miniaturas, el de decodificación y el `QTimer` de
  110 ms de la Fase B.

---

## 3. Tareas

### [x] S1 — C.1: token `"catalog"` en `src/foto/ui/app.py` (2026-11-29)

1. Importa `ActivityTracker` de `foto.ui.activity`. Al inicio de
   `MainWindow.__init__`, antes de `super().__init__(...)`, crea
   `self.activity = ActivityTracker()` y pasa `activity=self.activity` en la
   llamada a `super().__init__`.
2. Inmediatamente después de `super().__init__(...)`, conecta
   `self.activity.busy_changed.connect(self.status.set_busy)`.
   **Antes** de esa conexión no debe existir ninguna llamada a `begin`.
3. Llama a `self.activity.begin("catalog")` justo antes de
   `self._start_library_load(library_path, resolved_dir)`. Las dos líneas
   previas —`set_library_loading(True)` y
   `status.set_pinned("cargando el catálogo…")`— **no cambian**.
4. Llama a `self.activity.end("catalog")` en `_on_library_failed` (antes del
   `QMessageBox`) y en `_finish_two_phase_startup` (junto a
   `set_library_loading(False)`, antes del trabajo de recálculo). `end` es
   idempotente: un cierre duplicado no emite nada.
5. Cubre el hueco de una sola fase: en `_on_library_complete`, antes de la
   guardia `if self._load_cancelled or not self._has_more: return`, añade
   `if not self._has_more: self.activity.end("catalog")`. Así el token se
   libera también cuando la fase 1 ya era la biblioteca completa. Con
   cancelación, `clear()` de S1.6 cubre el cierre; `end` no altera el contador.
6. Llama a `self.activity.clear()` al entrar en `_shutdown_background_work`,
   antes de cancelar el worker y de las esperas acotadas. Cubre `Ctrl+q`, `:q`,
   `aboutToQuit` y `closeEvent`, igual que ya cubre al worker y al servicio de
   miniaturas. Es idempotente junto con los `end` anteriores.
7. Verifica con `git diff -- src/foto/ui/app.py` que el diff se limita a la
   importación, la creación y conexión del tracker, los tres `end`, el `begin`,
   el `clear` y el parámetro `activity=` en `super().__init__`. No toques
   `LibraryLoadWorker`, sus señales ni los textos.

> Nota: el worker ya entrega `library_complete` una sola vez en éxito, fallo y
> cancelación (§ «Contrato de señales» de `LibraryLoadWorker`). No añadas una
> señal nueva ni un `end` dentro del hilo del worker: el tracker vive en la UI.

> Nota (2026-11-29): se aplica la desviación C.1 del § 2 —`end("catalog")` en
> `_on_library_complete` cuando `not self._has_more`— porque el arranque de una
> sola fase nunca llama a `_finish_two_phase_startup`. La conexión
> `busy_changed` → `status.set_busy` va justo tras `super().__init__`, antes del
> `begin("catalog")`; la señal `busy` del servicio se conecta junto a `loaded`
> y `failed`, antes de la primera petición de miniaturas.

### [x] S2 — C.2: token `"populate"` en `src/foto/ui/window.py` (2026-11-29)

1. Importa `ActivityTracker` para la anotación. Añade a la firma de
   `PhotoWindow.__init__` el parámetro keyword-only
   `activity: ActivityTracker | None = None` y guarda `self._activity = activity`.
   Añade los dos helpers privados `_begin_activity(token)` y `_end_activity(token)`
   de § 2 cerca de `__init__`, con docstrings en español y sin lógica adicional.
2. En `_populate_grid`: sustituye la llamada interna `self._cancel_populate()`
   por `self._cancel_populate(end_token=False)` (ver paso 5) y, justo después de
   `self._populate_active = True`, llama a `self._begin_activity("populate")`.
   `set_photos` entra aquí; **no hace falta** un `begin` separado en
   `set_photos`.
3. En `append_photos`: justo después de `self._populate_active = True`, llama a
   `self._begin_activity("populate")`. El retorno anticipado
   `if not photos: return` sigue sin abrir token: no hay trabajo.
4. En `_finish_populate`: llama a `self._end_activity("populate")` inmediatamente
   después de `self._populate_active = False` y **antes** de ejecutar
   `state.on_done()` y antes de la cadena de `pending`/`append_photos`. Así la
   sesión anterior se cierra antes de abrir la fase 2 y no queda token huérfano.
5. Cambia la firma de `_cancel_populate` a
   `_cancel_populate(self, *, end_token: bool = True)`. Con `end_token=True`
   (la vía por defecto, la que usa `shutdown_background_work`) llama a
   `self._end_activity("populate")` junto a `_populate_active = False`. Con
   `end_token=False` (solo la llamada interna de `_populate_grid`) no libera el
   token: una sesión que sustituye a otra no debe producir un apagado y un
   encendido espurios en el mismo instante. Documenta el motivo en el docstring.
6. **No toques** `_populate_range`, el intervalo de `_populate_timer`, los
   umbrales `POPULATE_SYNC_LIMIT`/`POPULATE_BATCH_SIZE`, `_snapshot_populate_filter`,
   `_library_loading`, los recuentos ni ningún texto. Comprueba el diff de este
   archivo: solo el parámetro, los helpers, los cuatro puntos de token, el
   parámetro de `_cancel_populate` y su docstring.

> Nota: `begin` es idempotente en el registrador (D7), pero eso no basta para
> ocultar un `end` intermedio: el `end_token=False` del paso 5 es lo que evita
> sumar dos transiciones al contador al abrir una sesión nueva. C.6 lo fija con
> un test.

> Nota (2026-11-29): además del `end_token=False`, el `begin("populate")` de
> `_populate_grid` va protegido por `if ordered:`. El constructor de
> `PhotoWindow` llama a `_populate_grid([])` **dentro** de `super().__init__`,
> antes de que `MainWindow` pueda conectar `busy_changed`: sin esa guardia la
> ventana vacía abriría y cerraría un token y el contador arrancaría en 3 en
> vez de 1, contradiciendo el test de aceptación de S6. Es la misma regla que
> el retorno anticipado de `append_photos`: sin ítems no hay trabajo que
> informar.

### [x] S3 — C.3: señal `busy` de `ThumbnailService` y token `"thumbnails"` (2026-11-29)

1. En `src/foto/ui/thumbnails.py`, añade `busy = Signal(bool)` a
   `ThumbnailService` (junto a `loaded`/`failed`) e inicializa
   `self._busy = False` en `__init__`. Añade un método privado
   `_set_busy(self, busy: bool)` que solo emita cuando `busy != self._busy` y
   actualice el campo; docstring en español que cite D8.
2. Actualiza la señal en estos cinco puntos, y solo en ellos:
   - `_dispatch`: si ha iniciado al menos un `ThumbnailTask`, `_set_busy(True)`.
   - `_on_loaded`: tras `self._running.discard(key)`, si `not self._running`,
     `_set_busy(False)`; hacerlo **antes** de `self._dispatch()` para que una
     nueva tanda pueda volver a encender con una sola subida.
   - `_on_failed`: mismo patrón que `_on_loaded` (el resultado fallido también
     es trabajo que termina).
   - `cancel_all`: tras `self._running.clear()`, `_set_busy(False)`; la
     generación se descarta y no se esperan más resultados en la UI.
   - `shutdown`: no añadas emisión propia; ya llama a `cancel_all`.
   Los resultados de generaciones obsoletas siguen descartándose con el `return`
   existente y no tocan `busy`.
3. En `src/foto/ui/app.py:MainWindow.__init__`, conecta
   `service.busy.connect(self._on_thumbnails_busy)` justo después de las
   conexiones de `service.loaded` y `service.failed`, antes de que exista la
   primera petición de miniaturas. Define el slot:

   ```python
   def _on_thumbnails_busy(self, busy: bool) -> None:
       if busy:
           self.activity.begin("thumbnails")
       else:
           self.activity.end("thumbnails")
   ```

4. No modifiques `ThumbnailTask.run`, la caché, el tamaño del pool ni la lógica
   de generación. No emitas `busy` desde el hilo de trabajo. Sin dependencias
   nuevas y sin un temporizador de retardo (D11).

> Nota: `_emit_if_alive` sigue protegiendo los emits de `ThumbnailTask`; la
> señal `busy` no necesita ese guardián porque se emite en el hilo de UI.

### [x] S4 — C.4: token `"viewer"` en la decodificación del visor (2026-11-29)

1. En `src/foto/ui/window.py`, usa el nombre real de la función que el informe
   llama `_request_image`: **`_ensure_image_loaded`** (~1779). Añade al inicio
   la guardia `if self._closing: return` (misma disciplina que
   `_request_visible_thumbnails`) para que una decodificación residual tras el
   apagado no vuelva a encender el token.
2. Tras `self._loading_keys.add(key)`, llama a
   `self._begin_activity("viewer")`. El token es agregado: con varias fotos en
   vuelo solo hay una posesión, no una por clave.
3. En `_on_image_loaded` y `_on_image_failed`, tras
   `self._loading_keys.discard(key)`, si `not self._loading_keys` llama a
   `self._end_activity("viewer")`. En `_on_image_loaded` hazlo **antes** de
   `_prefetch_neighbors(photo)`: si el prefetch inicia una carga nueva, el token
   se vuelve a abrir limpiamente. La delegación interna a `_on_image_failed`
   (pixmap nula) es segura porque `end` es idempotente.
4. Los aciertos de caché (`key in self._image_cache` en `_ensure_image_loaded`)
   siguen sin crear token: no hay trabajo que informar. No toques
   `ImageLoadTask`, el tamaño de `_loader_pool`, el prefetch ni los mensajes de
   error.

> Nota: `MainWindow._shutdown_background_work` ya llama a `clear()` (S1) y
> `PhotoWindow.shutdown_background_work` pone `_closing = True` y vacía el pool.
> La guardia del paso 1 evita que una señal tardía reabra `"viewer"` después del
> apagado; C.6 lo comprueba.

> Nota (2026-11-29): se usa el nombre real `_ensure_image_loaded` (~1809),
> frente al `_request_image` que cita el informe § 3 C.4. El significado y el
> punto de inserción del token son los mismos; el informe no se edita.

### [x] S5 — C.5: contrato del token `"filter"` (sin implementación) (2026-11-29)

1. Junto a la creación del tracker en `MainWindow.__init__`, añade un
   comentario o docstring corto en español con los cinco nombres reservados
   (`catalog`, `populate`, `thumbnails`, `viewer`, `filter`) y la nota de que
   `"filter"` es contrato de la futura recarga por filtro
   (`prompts/filtro-lenguaje-consultas.md`, P10 y C.4) y **no se implementa en
   esta feature**. No es código ejecutable.
2. Verifica que no existe ninguna llamada `begin("filter")` ni `end("filter")`
   y que `prompts/filtro-lenguaje-consultas.md` sigue intacto en `git status`.
   No modifiques ese informe ni el informe de esta feature.

> Nota: C.5 fija solo el nombre para que la feature posterior pueda engancharse
> al mismo registrador. Cualquier implementación de recarga por filtro exige su
> propio prompt de ejecución (informe § 8, paso 5).

### [x] S6 — C.6: tests, contador de transiciones y medición (2026-11-29)

Amplía los tres ficheros indicados (sin crear ficheros nuevos de test). Usa los
fixtures `qapp`/`progresivo` y el bombeo de eventos `_bombear` ya existentes:
nunca esperas fijas con `sleep` largo ni pruebas de reloj.

1. En `tests/test_ui_progressive.py`, al menos:
   - `test_activity_starts_on_first_begin_and_stops_on_success`: construye
     `MainWindow` con un catálogo sembrado (patrón existente), comprueba nada
     más construirlo `activity.active == frozenset({"catalog"})`,
     `transition_count == 1` y el `QTimer` de `status.activity` activo; bombea
     hasta que `active` esté vacío y comprueba `transition_count == 2`, timer
     detenido y `active == frozenset()`.
   - `test_activity_stops_on_failure`: inyecta el fallo del worker con el
     patrón ya usado en ese fichero (`monkeypatch` sobre
     `app_module.load_library_phases` o sobre `LibraryLoadWorker.load`) y fija
     una sola bajada: `active` vacío y exactamente una transición nueva.
   - `test_activity_stops_on_cancel_and_shutdown`: con el worker pausado por un
     `threading.Event`, llama a `_shutdown_background_work()` (y también emite
     `QApplication.instance().aboutToQuit` en otra repetición), comprueba
     `active` vacío, timer detenido e idempotencia al repetir la llamada.
   - `test_populate_replacement_does_not_blink`: con un tracker explícito en un
     `PhotoWindow` y `progresivo`, encadena dos `set_photos`; comprueba que no
     aparece una transición `False` intermedia entre el cierre de una sesión y
     la apertura de la siguiente (`_cancel_populate(end_token=False)`).
   - `test_thumbnails_busy_is_aggregated_per_generation`: conecta una lista a
     `ThumbnailService.busy`, usa una factoría de tareas falsa o imágenes
     temporales con `write_image`, y comprueba que un `load_visible` con cientos
     de ítems produce exactamente `[True, False]` (D8), no una subida por
     miniatura; `cancel_all()` emite a lo sumo un `False`.
   - `test_viewer_token_is_aggregated_and_ignores_cache`: con `make_photo` y
     tareas falsas de `ImageLoadTask`, dos `_ensure_image_loaded` consecutivos
     dejan un solo token `"viewer"` y no suman transiciones; al terminar la
     última carga el token se libera; un acierto de caché no lo abre.
2. En `tests/test_ui_two_phase_startup.py`, al menos:
   - `test_indicator_stays_on_across_both_phases`: con el worker pausado entre
     fases, verifica que `"populate"` puede entrar y salir mientras `"catalog"`
     sigue activo sin que `busy_changed` pase por `False`; subida única al
     arrancar y bajada única al cerrar `_finish_two_phase_startup`.
   - `test_single_phase_releases_catalog_token`: catálogo sin favoritas
     (`has_more == False`) — comprueba que `_on_library_complete` libera
     `"catalog"` y el timer se detiene (desviación S1.5).
3. En `tests/test_ui_worker_preparation.py`, al menos:
   - `test_prepared_phases_do_not_add_transitions`: con datos `prepared` del
     worker y el populate diferido, comprueba que la fase 2 encadenada desde
     `_finish_populate` no añade transiciones espurias y que `active` queda
     vacío al terminar.
4. No dupliques los tests de textos, geometría ni movimiento reducido de
   `tests/test_ui_status_bar.py` (Fase B); limita los nuevos a ocupación.
   Ningún test debe modificar la fototeca del dueño ni los originales.
5. **Protocolo de medición del informe § 4 (C.6):** registra el valor de
   `transition_count` antes y después de cada escenario, con cinco repeticiones
   sobre el banco sintético de los tests, y reporta **mediana y p95** de las
   transiciones observadas (no solo el mínimo). Contrasta las cinco hipótesis
   de la tabla del § 4: pérdida/duplicado de tokens, parpadeo de miniaturas,
   desplazamiento de recuentos (ya cubierto en Fase B), prioridad de mensajes
   (ya cubierta) y glifo quieto con movimiento reducido (ya cubierto). Las
   hipótesis de latencia < 100 ms y ~9 fps quedan **sin medir** salvo que se
   mida explícitamente con un banco fuera del repositorio; no se afirman como
   verificadas. Si hay una biblioteca real disponible, se puede hacer una
   pasada **solo de lectura** sin tocar originales; si no, anota «no medida» y
   el motivo en § 6.

> Nota: los *segfaults* intermitentes de `test_ui_two_phase_startup.py` documentados
> en la Fase B son inestabilidad previa del entorno (se reprodujeron en `HEAD`
> pristine). Si reaparecen, repite la ejecución requerida y regístralo en § 6;
> no cambies el código para «arreglar» ese fallo en esta feature.

> Nota (2026-11-29): 9 tests nuevos (6 + 2 + 1) sobre los 1273 previos, 1282
> colectados. La medición del contador se hace con un banco sintético **fuera
> del repositorio** (cinco repeticiones por escenario, mediana y p95), sin
> añadir script ni fichero de test nuevo al árbol. La instantánea «antes» de los
> escenarios de arranque/error/cancelación se toma justo después de construir
> `MainWindow`, cuando `catalog` ya tiene la posesión: por eso su delta es 1
> (la bajada) y el ciclo completo es 2 (subida en el constructor + bajada).
> Desviación de S6.3: no se emite la señal global `aboutToQuit` en el test de
> cancelación —la suite completa tiene ventanas de otros tests conectadas y
> T2.9 documenta que toca objetos Qt destruidos—; se invoca el mismo handler
> que esa señal conecta y se comprueba su idempotencia. La conexión real ya
> está cubierta por `test_quit_mid_load_cancels_the_worker_about_to_quit`.

### [x] S7 — Verificación y reporte (2026-11-29)

1. Ejecuta desde la raíz del repo:

   ```sh
   git status --short
   git diff --stat
   QT_QPA_PLATFORM=offscreen uv run pytest -q \
     tests/test_activity.py tests/test_ui_status_bar.py \
     tests/test_ui_progressive.py tests/test_ui_two_phase_startup.py \
     tests/test_ui_worker_preparation.py
   uv run pytest -q
   uv run ruff check .
   ```

2. Comprueba: suite completa en verde con el total real de tests (1273 previos
   más los nuevos, o el total que haya), `ruff` limpio, y que los únicos
   ficheros modificados son `src/foto/ui/app.py`, `src/foto/ui/window.py`,
   `src/foto/ui/thumbnails.py`, los tres ficheros de tests ampliados y este
   prompt como registro. Confirma que `src/foto/ui/activity.py`,
   `src/foto/ui/panels.py`, `src/foto/ui/theme.py`, `docs/diseno-ui.md`, los ADRs
   y los prompts del dueño siguen intactos.
3. Rellena § 6 con tests nuevos, total real de la suite, resultado de `ruff`, el
   diff de los tres módulos, las cifras del contador (mediana y p95) y las
   desviaciones —en particular las dos de § 2 y la corrección de la hipótesis
   del § 4 sobre las transiciones en el arranque—. **No hagas commit ni push.**

> Nota: si una verificación falla, marca la tarea como no cerrada y corrígela
> antes de continuar; no reordenes ni borres tareas del resumen.

---

## 4. Fuera del alcance de este prompt

- **Fase A** (`A.1`–`A.3`) y **Fase B** (`B.1`–`B.4`): no reescribas
  `activity.py`, `panels.py`, `theme.py`, `docs/diseno-ui.md` ni sus tests; solo
  consumes su contrato (`begin`/`end`/`clear`/`transition_count`,
  `StatusBar.set_busy`, `reduced_motion_enabled`).
- **Fase D** (D-a retardo mínimo, D-b preferencia de movimiento reducido en la
  app, D-c patrón por tipo de trabajo): refinamientos condicionados, sin
  autorización. D11 queda cerrado en «ningún retardo».
- **C.5 implementada**: no se añade `begin("filter")`/`end("filter")`, no se
  toca `prompts/filtro-lenguaje-consultas.md` ni se abre un camino de recarga.
- Cambios en `canvas.py`, `grid.py`, `help.py`, `locations.py`, `commands.py`,
  `prototype.py` ni en ningún módulo que no sea `app.py`, `window.py`,
  `thumbnails.py` y los tres tests indicados.
- Cambios de esquema, migraciones, ADRs, `README.md`, `AGENT.md`, ayuda
  integrada, tablas de comandos, teclas, textos visibles, recuentos, prioridad
  de mensajes ni umbrales de populate.
- Nuevos hilos, temporizadores, `QPropertyAnimation`, `QSettings`, lectura de
  `config.toml` desde la UI, nuevas dependencias, commits, pushes, cambios de
  configuración de git o escritura en los originales de la fototeca del dueño.

---

## 5. Definición de done

- [x] `MainWindow` crea el `ActivityTracker`, conecta `busy_changed` a
      `StatusBar.set_busy` antes de cualquier `begin`, y gestiona `"catalog"`
      en arranque de una y dos fases, en error y en `clear()` de salida.
- [x] `PhotoWindow` acepta el tracker opcional y gestiona `"populate"` en los
      dos puntos de activación, en `_finish_populate` (antes de encadenar la
      fase 2) y en `_cancel_populate` con `end_token=False` en el reemplazo.
- [x] `ThumbnailService.busy` emite solo en transiciones 0↔1 por
      lote/generación y `MainWindow` lo traduce al token `"thumbnails"`.
- [x] `"viewer"` se abre de forma agregada en `_ensure_image_loaded` y se cierra
      cuando `_loading_keys` se vacía; los aciertos de caché no lo abren.
- [x] `"filter"` queda solo como contrato documentado; ningún prompt del dueño
      ni el informe de filtros se modifica.
- [x] Tests nuevos que fijen subida/bajada únicas, cero transiciones espurias en
      error, cancelación, reemplazo de populate y encadenamiento de fases, y
      agregación de miniaturas y visor; contador y cifras del § 4 reportados con
      mediana y p95 (o marcados como no medidos con motivo).
- [x] Suite completa en verde con el total real de tests y
      `uv run ruff check .` limpio.
- [x] § 6 rellenado; sin commits ni pushes y sin ficheros nuevos en el repo
      aparte de este prompt.

---

## 6. Reporte de ejecución (rellenar al terminar)

**Tests nuevos:** 9 (`tests/test_ui_progressive.py`: 6 — subida en el primer
`begin` y bajada única en éxito, fallo y cancelación/salida idempotente,
reemplazo de `populate` sin parpadeo, `busy` de miniaturas agregado por
generación con 300 ítems y cancelación, y token `viewer` agregado que ignora
caché y señales tardías; `tests/test_ui_two_phase_startup.py`: 2 — indicador
encendido a lo largo de las dos fases y liberación de `catalog` en arranque de
una sola fase; `tests/test_ui_worker_preparation.py`: 1 — la fase 2 preparada y
diferida no añade transiciones). **Suite completa:** 1282 tests colectados
(`QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q`: 1273 previos + 9),
suite en verde en la ejecución final. **`uv run ruff check .`:** limpio
(`All checks passed!`).

| Ítem verificado | Resultado |
| --- | --- |
| Diff de `src/foto/ui/app.py` | +31 líneas: import de `ActivityTracker`, creación del tracker antes de `super()`, conexión de `busy_changed` justo después, `activity=` en `super()`, `begin("catalog")`, `end` en `_on_library_complete`/`_finish_two_phase_startup`/`_on_library_failed`, `clear()` al entrar en el apagado y slot `_on_thumbnails_busy`. Textos, `LibraryLoadWorker` y señales intactos. |
| Diff de `src/foto/ui/window.py` | +41/−3: parámetro keyword-only `activity`, helpers `_begin_activity`/`_end_activity`, tokens en `_populate_grid`/`append_photos`/`_finish_populate` y `_cancel_populate(end_token=False)`, guardia `_closing` y token `viewer` en `_ensure_image_loaded`/`_on_image_loaded`/`_on_image_failed`. Umbrales, recuentos, textos, `ImageLoadTask`, pools y prefetch intactos. |
| Diff de `src/foto/ui/thumbnails.py` | +27: señal `busy`, `_set_busy` con docstring D8, y actualización en `_dispatch`, `_on_loaded`, `_on_failed` y `cancel_all` (`shutdown` heredero de `cancel_all`). `ThumbnailTask.run`, caché, generación y tamaño del pool intactos. |
| Transiciones en arranque (una y dos fases) | Contador medido: ciclo completo = 2 (una subida y una bajada) en ambos casos, frente a la hipótesis «1 para `catalog` + 1 para `populate`» del § 4. Los tokens se solapan, así que `populate` entra y sale sin emitir: la hipótesis se **corrige**, no el informe. |
| Error, cancelación y salida | Una bajada nueva (`active` vacío, timer parado); `clear()` y `end` idempotentes al repetir el apagado. Cubre `closeEvent` y el mismo handler de `aboutToQuit`. |
| Agregación D8 / D11 | 300 miniaturas ⇒ exactamente `[True, False]`; `cancel_all()` ⇒ a lo sumo un `False` extra. Dos decodificaciones ⇒ un solo token `viewer`. Sin retardo de visibilidad ni de apagado (D11): ningún `QTimer` ni hilo nuevo. |
| C.5 | Solo comentario de contrato con los cinco nombres en `MainWindow.__init__`; ninguna llamada `begin("filter")`/`end("filter")`; `prompts/filtro-lenguaje-consultas.md`, `prompts/indicador-actividad-ui.md` y el informe de esta feature intactos salvo el propio registro. |
| Ficheros modificados | `src/foto/ui/{app,window,thumbnails}.py`, los tres tests indicados y este prompt. `activity.py`, `panels.py`, `theme.py`, `docs/diseno-ui.md`, ADRs, README, AGENT y prompts del dueño intactos. Sin ficheros nuevos en el repo. |

**Cifras del contador** (banco sintético fuera del repo, cinco repeticiones por
escenario; mediana con p95 entre paréntesis; p95 por rango nearest-rank):

| Escenario | Delta medido | Mediana (p95) |
| --- | --- | ---: |
| Arranque de una fase — desde el `begin` de `catalog` | `[1, 1, 1, 1, 1]` | 1 (1) |
| Arranque de dos fases — desde el `begin` de `catalog` | `[1, 1, 1, 1, 1]` | 1 (1) |
| Fallo del worker — desde el `begin` de `catalog` | `[1, 1, 1, 1, 1]` | 1 (1) |
| Cancelación + apagado — desde el `begin` de `catalog` | `[1, 1, 1, 1, 1]` | 1 (1) |
| Reemplazo de `populate` (desde cero) | `[2, 2, 2, 2, 2]` | 2 (2) |
| Lote de 300 miniaturas (desde cero) | `[2, 2, 2, 2, 2]` | 2 (2) |
| Decodificación del visor, dos fotos (desde cero) | `[2, 2, 2, 2, 2]` | 2 (2) |

Los cuatro primeros escenarios toman la instantánea «antes» justo después de
construir `MainWindow`, cuando `catalog` ya posee el token (contador = 1): el
delta 1 es la bajada, así que el ciclo completo es **2** transiciones. **Latencia
< 100 ms y ~9 fps del QTimer:** no medidas; no hay banco de rendimiento en el
repositorio y esta fase no añade uno, y `offscreen` no reproduce Wayland ni
macOS. **Biblioteca real:** no medida; no se dispone de una fototeca del dueño
y la regla de originales intactos prohíbe usarla sin autorización.

**Desviaciones:** las registradas en las notas `[x]` de S1–S7. En particular:
arranque de una fase con `end("catalog")` en `_on_library_complete` (S1, D1 del
§ 2); nombre real `_ensure_image_loaded` frente a `_request_image` del informe
(S4); solapamiento de tokens ⇒ una sola subida y una sola bajada en el arranque,
frente a la hipótesis «1 + 1» del § 4 (no se edita el informe); guardia
`if ordered:` en `_populate_grid` para no abrir un token en la ventana vacía del
constructor (S2); y no emisión de la señal global `aboutToQuit` en el test de
cancelación por la inestabilidad T2.9 ya documentada (S6). Durante S7 apareció
el *segfault* intermitente conocido —GC del hilo principal frente al worker de
SQLite, en `test_ui_two_phase_startup.py` y `test_ui_tag_regions.py`—: una
ejecución de la línea base y numerosas repeticiones de la verificación
abortaron con él. Se confirmó que es inestabilidad previa del entorno: con el
GC desactivado pasan los 1282 tests y con solo los cambios de fuente también;
no se cambió código para «arreglarlo». La ejecución requerida
`QT_QPA_PLATFORM=offscreen uv run pytest -q` se repitió hasta terminar en verde
con los 1282 tests (y `uv run ruff check .`, limpio). **Sin commits ni pushes.**
