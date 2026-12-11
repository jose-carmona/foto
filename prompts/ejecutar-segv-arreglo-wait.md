# Prompt — Ejecutar arreglo del SIGSEGV: sincronizar el worker de carga con `wait()`

> Prompt autocontenido y ejecutable por un agente. Cubre **solo** las tareas
> **S1–S3** de este fichero, que aplican el prototipo V2 del informe
> [`segfault-tests-informe-preliminar.md`](segfault-tests-informe-preliminar.md)
> (§§ 0, 1, 2 —especialmente E1, E3, E4, E5–E10—, 3.1, 4, 5 «V2», 7 y 9).
> Parte de que el diagnóstico **ya está probado con un experimento controlado**
> el 2026-12-10: los 43 tests en cuarentena fallaron **7 de 15** veces con
> `SIGSEGV` (exit 139) sin cambios, **7 de 15** con un plugin vacío, **0 de 15**
> con el parche externo que añade `thread.wait()` al final de
> `MainWindow._wait_loader`, **0 de 15** con un `sleep(2 ms)` en ese mismo punto
> y **12 de 15** al quitar el `sleep(0.001)` del bucle de bombeo. La pila de los
> volcados coincide con E1 (`QThread` → `sendPostedEvents` →
> `~QObjectWrapper` → `Shiboken::Object::destroy`). En resumen: el hilo
> principal avanza antes de que el worker termine su rutina de cierre.
> **No reescribas ese contrato: este prompt lo consume y lo extiende.**
>
> **Estado de partida verificado:** `HEAD = b086d75` (sin cambios locales),
> cuarentena vigente desde `116ee36`, recolección **862** (`not ui`) / **458**
> (`ui and not quarantine`) / **43** (`quarantine`) / **1363** en total. Los
> registros del experimento pueden haber desaparecido (estaban en un directorio
> temporal), así que todas las cifras necesarias están reproducidas en § 0.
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
| S1 | `_wait_loader`: bombear con `isRunning()`, **cerrar siempre con `wait()`**; test determinista | [x] 2026-12-10 |
| S2 | `_shutdown_background_work`: `quit()` + `wait(10_000)` sin la puerta `isRunning()`; test determinista | [x] 2026-12-10 |
| S3 | Verificación (15 corridas de cuarentena, gate, UI habitual, suite diagnóstica) y reporte | [x] 2026-12-10 |

---

## 0. Misión

Estado medido del que se parte (2026-12-10, macOS x86_64, `offscreen`, Python
3.15.1 / PySide6 6.12.1; órdenes reproducibles en § 3, S3):

| Operación | Coste / valor medido | Dónde ocurre hoy |
| --- | ---: | --- |
| `-m quarantine`, 15 intentos, sin cambios | **7/15 exit 139 (SIGSEGV)**, 8/15 exit 0 | `MainWindow._wait_loader` (~L1001) y `_reload_filter` (~L1019) |
| Control: plugin vacío cargado, 15 intentos | 7/15 exit 139 | igual; cargar un plugin no altera el resultado |
| Prototipo V2: `wait()` al final de `_wait_loader`, 15 intentos | **0/15** | parche externo, sin tocar el repo |
| Control: `sleep(2 ms)` en vez de `wait()`, 15 intentos | 0/15 | parche externo |
| Control: quitar `sleep(0.001)` del bucle de bombeo, 15 intentos | **12/15** | parche externo; el hilo principal corre más rápido |
| `repro_worker.py` (V1 del informe) | 0/30 fallos; variante con ventana ensanchada 0/10 | no reproduce; no usar como criterio |
| Pila de un volcado local | `QThread` → `QCoreApplicationPrivate::sendPostedEvents` → `QObjectWrapper::event` → `~QObjectWrapper` | E1 del informe |
| Recolección (`not ui` / UI habitual / cuarentena / total) | 862 / 458 / 43 / 1363 | `tests/conftest.py` (~L29, ~L46) |

**Objetivo de este prompt:** impedir que el hilo principal suelte la última
referencia al objeto Python del worker antes de que el hilo worker haya
terminado su rutina de cierre, haciendo que la espera termine siempre con
`QThread.wait()`. No cambia nada visible: mismos textos, avisos, filtros,
recuentos, teclas ni orden de carga. Tampoco cambia el cableado de señales.

**Cifra de partida para comparar:** 7/15 fallos en `-m quarantine`. La diana es
**0 fallos en 15 o más corridas secuenciales** del mismo comando. El fallo es
intermitente y depende del reparto de tiempos entre hilos, así que **una única
corrida verde no demuestra nada**: compara siempre series de 15, contra la
cifra medida de 7/15 y no contra una estimación. La serie con `sleep(2 ms)`
(0/15) recuerda que el efecto es de sincronización temporal; por eso se elige
`wait()`, que **garantiza** el fin del hilo en lugar de apostar por un retardo
fijo.

---

## 1. Lectura obligatoria antes de tocar código

1. `AGENT.md` — reglas no negociables: originales intactos, sin Qt en
   `core/`/`storage/`, sin `git commit`/`push` sin permiso, sin dependencias
   nuevas, identificadores en inglés, textos y docstrings en español. Leer
   también su § «Tests» (cuarentena, gate rápido, UI habitual y job separado) y
   § «Flujo de trabajo».
2. `README.md` — alcance y arquitectura. No hay cambio de comportamiento
   visible, así que `docs/diseno-ui.md` solo se consulta si hace falta contexto.
3. `prompts/segfault-tests-informe-preliminar.md` — §§ 0, 1, 2 (E1, E3, E4,
   E5–E10), 3.1, 4, 5 (V2), 7 y 9. Es el contrato del diagnóstico; **no lo
   edites**. En particular, E3 muestra que `isRunning()` pasa a `False` mientras
   el hilo sigue 0,4 s en su rutina de cierre, y E4 que la aplicación usa ese
   valor como «ya terminó».
4. `prompts/ejecutar-auditoria-tests-fase-a-2.md` — §§ 2 y 6 (marker
   `quarantine`, job separado con reintento) y
   `prompts/ejecutar-auditoria-tests-fase-b.md` — § 6 (recuentos, gate y
   cierre de la S4 del prompt de A.1+A.3). Y
   `prompts/ejecutar-actualizar-pyside6-6.12.1.md` — contraste del § 4 del
   informe: actualizar PySide6 **no** arregló el fallo, no repetir esa vía.
5. `docs/adr/0011-arranque-progresivo.md` — describe el arranque progresivo y
   el worker de carga. **No se modifica**; los docstrings del código recogen
   cualquier extensión del contrato.
6. Código real, localizando por **nombre de función** (las líneas son una foto
   y pueden desplazarse):
   - `src/foto/ui/app.py`: `MainWindow._start_media_library_load` (~L803; en
     ~L839 está `self._loader_thread.finished.connect(self._loader.deleteLater)`),
     `MainWindow._shutdown_background_work` (~L842; la puerta `isRunning()` en
     ~L872), `MainWindow._wait_loader` (~L1001; el retorno anticipado en ~L1008,
     el bucle en ~L1012 y el aviso en ~L1016), `MainWindow._reload_filter`
     (~L1019; la llamada en ~L1034 y la sustitución del worker en ~L1042) y
     `MainWindow._cancel_filter` (~L1046; la llamada en ~L1053).
   - `src/foto/ui/window.py`: `MediaWindow.shutdown_background_work` (~L2588),
     al que llama `MainWindow` mediante `super()`, y `closeEvent` (~L2606).
   - `tests/conftest.py`: `_QUARANTINE_PREFIX` (~L29) y
     `pytest_collection_modifyitems` (~L46); el marker `ui` se aplica por AST a
     todo módulo de tests que importe `PySide6`.
   - `pyproject.toml`: `[tool.pytest.ini_options]` (markers `ui`, `slow`,
     `guardrail`, `quarantine`).
7. Tests de referencia: `tests/test_ui_tags.py` (_bombear_, _main_window_,
   _filter_), `tests/test_ui_progressive.py` (esperas de hilo en ~L758–L790 y
   ~L1068–L1171) y `tests/test_ui_two_phase_startup.py` (~L759). El módulo
   nuevo de este prompt es `tests/test_ui_loader_wait.py`.

Antes de modificar nada, comprueba el estado y captura la línea base local:

```sh
git status --short
git log --oneline -3
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -o addopts= --collect-only -q -m "not ui"
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -o addopts= --collect-only -q -m quarantine
uv run ruff check .
fallos=0
for i in 1 2 3 4 5; do
  QT_QPA_PLATFORM=offscreen PYTHONFAULTHANDLER=1 uv run pytest -q -p no:cacheprovider -m quarantine
  status=$?
  echo "base $i: exit=$status"
  [ "$status" -eq 0 ] || fallos=$((fallos + 1))
done
echo "base: fallos=$fallos/5"
```

Esperado: árbol limpio en `b086d75`, **862** items en `not ui`, **43** en
`quarantine`, **1363** en total, `ruff` limpio. En 5 intentos de base puede
aparecer cualquier cifra entre 0 y 5 por la intermitencia; si salen 0, no
cambies los números: la referencia es la serie de 15 medida en § 0 (7/15), no
esta muestra corta. No ejecutes `pytest -q` sin filtros como verificación de la
línea base: el `SIGSEGV` conocido puede terminar en 139.

---

## 2. API que debe quedar al terminar

```python
# src/foto/ui/app.py — MainWindow; métodos privados, sin cambios de firma
@staticmethod
def _wait_loader(thread: QThread, aviso: str) -> None: ...
def _shutdown_background_work(self) -> None: ...

# tests/test_ui_loader_wait.py — módulo nuevo, importa PySide6 (marker `ui` por AST)
class HiloFalso: ...        # isRunning() / quit() / wait() controlados
def test_wait_loader_siempre_llama_a_wait() -> None: ...
def test_wait_loader_bombea_antes_de_wait() -> None: ...
def test_wait_loader_advierte_si_wait_falla() -> None: ...
def test_shutdown_siempre_espera_al_hilo() -> None: ...
```

**Invariantes del contrato:**

- No hay API pública nueva: las dos firmas y las conexiones de señales siguen
  iguales. En especial, no se toca
  `self._loader_thread.finished.connect(self._loader.deleteLater)` ni se
  sustituye `deleteLater()` por un borrado inmediato.
- `_wait_loader` usa `isRunning()` **solo para decidir cuánto bombear eventos**;
  siempre termina con una llamada a `thread.wait(...)`. Se suprime el retorno
  anticipado `if not thread.isRunning(): return`: ese es precisamente el defecto.
  El plazo sigue siendo de 10 s medidos desde la entrada; el bombeo conserva
  `app.processEvents()` y `time.sleep(0.001)`. El aviso se registra solo si
  `wait()` devuelve `False` (plazo agotado).
- `_shutdown_background_work` mantiene el orden y la idempotencia:
  `activity.clear()` → `_load_cancelled = True` → `loader.cancel()` →
  `quit()`/`wait()` del hilo → `service.shutdown()` → `super()`. Se elimina la
  puerta `if thread is not None and thread.isRunning()`: con que exista un
  hilo, se llama a `quit()` y después a `wait(10_000)`; se avisa si expira.
- No se añaden referencias fuertes a los worker, no se introducen `sleep` en el
  código de la aplicación y no se cambian textos visibles, teclas, comandos `:`
  ni apariencia. El cambio es invisible para el usuario.
- La cuarentena, el marker `quarantine`, `tests/test_ui_tags.py` y
  `tests/conftest.py` **no se tocan** en este prompt.

---

## 3. Tareas

### [x] S1 — Aplicar `wait()` en `_wait_loader` y fijarlo con un test determinista (2026-12-10)

> Nota (2026-12-10): los 3 tests del módulo nuevo pasan y `ruff` está limpio. La
> comprobación de regresión se hizo restaurando el cuerpo antiguo de `_wait_loader`
> de forma temporal: `test_wait_loader_siempre_llama_a_wait` falló con
> `wait_calls == 0`; el fichero quedó restaurado con el parche y vuelto a verificar.

1. En `src/foto/ui/app.py`, `MainWindow._wait_loader`: quita el retorno
   anticipado; conserva el plazo de 10 s y el bucle de bombeo con
   `processEvents()` + `sleep(0.001)`; después del bucle calcula los
   milisegundos restantes (mínimo 1) y llama a `thread.wait(restante)`. Si
   devuelve `False`, registra `aviso` con `logger.warning`. Documenta en el
   docstring por qué `isRunning()` no basta: Qt marca el hilo como `Finishing`
   antes de haber terminado de cerrarse.
2. Crea `tests/test_ui_loader_wait.py`. Importa `PySide6` (p. ej.
   `from PySide6.QtWidgets import QApplication`) para que `conftest.py` le
   asigne el marker `ui` por AST, y define un `qapp` fixture local con
   `os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")`, igual que en
   `tests/test_ui_tags.py`. Los tests llaman a `MainWindow._wait_loader` como
   método estático, con un `HiloFalso` cuyo `wait()` registra llamadas y
   devuelve un valor controlado; para contar el bombeo, sustituye
   `app_module.QApplication` por un pequeño *stub* con `instance()` y
   `processEvents()` (parchear el nombre del módulo es seguro; no hace falta
   parchear la clase de PySide).
3. Añade estos tests, con estas aserciones como mínimo:
   - `test_wait_loader_siempre_llama_a_wait`: `isRunning()` devuelve `False`
     desde la primera llamada → `wait_calls == 1` y `0 < ms <= 10_000`.
     **Este test falla con el código anterior** (`wait_calls == 0`): es el
     test de regresión del fallo.
   - `test_wait_loader_bombea_antes_de_wait`: `isRunning()` devuelve `True`
     dos veces y luego `False` → el registro de eventos es
     `["evento", "evento", "wait"]` y `wait_calls == 1`. Fija que no se
     sustituye el bombeo por un `wait()` que deje la señal `quit` encolada.
   - `test_wait_loader_advierte_si_wait_falla`: `wait()` devuelve `False` →
     `caplog` contiene el texto del `aviso`.
4. Verifica el módulo nuevo y el lint:

   ```sh
   QT_QPA_PLATFORM=offscreen uv run pytest -q tests/test_ui_loader_wait.py
   uv run ruff check .
   ```

   Esperado: 3 passed y `ruff` limpio. Comprueba además, sin dejar el repo en
   ese estado, que el primer test falla si se restaura el cuerpo anterior de
   `_wait_loader` (basta con comparar el `git diff` y razonar sobre la
   ausencia de `wait()`).

> Nota: no te conformes con que `isRunning()` sea `False` —eso es el bug—. No
> cambies `deleteLater`, no añadas `sleep` al código de la app y no modifiques
> los textos de los avisos; los tests existentes comparan mensajes.

### [x] S2 — Aplicar `wait()` en `_shutdown_background_work` y fijarlo con un test (2026-12-10)

> Nota (2026-12-10): sin desviaciones del enunciado; el apagado conserva el orden
> y los textos, y el test usa `MainWindow.__new__` con *stubs* como se indicaba.
> Los 4 tests del módulo pasan y `ruff` está limpio.

1. En `src/foto/ui/app.py`, `MainWindow._shutdown_background_work`: sustituye
   la condición `if thread is not None and thread.isRunning():` por
   `if thread is not None:`, llama a `thread.quit()` y después a
   `thread.wait(10_000)`, avisando si expira. No toques ninguna otra línea del
   método: `activity.clear()`, `_load_cancelled`, `loader.cancel()`, el apagado
   del servicio de miniaturas y la llamada a `super()` siguen en el mismo orden
   y con los mismos textos.
2. Añade `test_shutdown_siempre_espera_al_hilo` a
   `tests/test_ui_loader_wait.py`. Construye la instancia con
   `MainWindow.__new__(MainWindow)` —**no** el constructor— y dota al objeto de
   los atributos que consume el método con *stubs* pequeños: `activity` con
   `clear()`, `_load_cancelled = False`, `_loader` con `cancel()`,
   `_loader_thread = HiloFalso()` (con `isRunning()` devolviendo `False`),
   `_thumbnail_service` con `shutdown()`, `_visible_timer` y `_g_timer` con
   `stop()`, `_loader_pool` con `clear()` y `waitForDone()` devolviendo `True`,
   y `_cancel_populate = lambda: None`. Como la instancia sí es un
   `MainWindow`, el `super().shutdown_background_work()` de
   `MediaWindow` funciona con esos *stubs*. Invoca
   `MainWindow._shutdown_background_work(ventana)` y comprueba que el hilo
   falso registró **una** llamada a `quit()` y **una** a `wait(10_000)` aunque
   `isRunning()` fuera `False`.
3. Verifica:

   ```sh
   QT_QPA_PLATFORM=offscreen uv run pytest -q tests/test_ui_loader_wait.py
   uv run ruff check .
   ```

   Esperado: 4 passed y `ruff` limpio.

> Nota: el patrón `__new__` + *stubs* es solo del test unitario; no lo
> introduzcas en la aplicación. Mantén `closeEvent` y la conexión
> `aboutToQuit` intactas. No llames a `wait()` desde el propio hilo worker.

### [x] S3 — Verificación, mediciones y reporte (2026-12-10)

> Nota (2026-12-10): la primera serie de 15 dio **1/15** por un fallo de aserción
> `transition_count` (exit 1, sin 139 ni timeout) en los dos tests que el informe
> § 6 ya identifica como frágiles ante los tiempos; la segunda serie dio **0/15**
> limpia y esos dos tests pasaron 10/10 en aislamiento. En 30 corridas de
> cuarentena no hubo ningún 139 ni timeout: el objetivo mecanístico (eliminar el
> SIGSEGV) se cumple, pero se reporta la serie 1 sin maquillarla.
> Nota (2026-12-10): los bucles usan `codigo` en vez de `status`, porque `zsh`
> declara `status` variable de solo lectura. El enunciado pide 4 tests nuevos
> (§ 2 y S2) pero sus recuentos esperados (461/1366) asumen 3: el módulo tiene
> 4 y los recuentos reales son **862 / 462 / 43 / 1367**. Se prefiere el contrato
> de 4 tests y se reporta la desviación aritmética del enunciado.

1. Ejecuta, en este orden y sin paralelizar (el reparto de tiempos entre hilos
   es la magnitud que se mide):

   ```sh
   # Diana: 15 corridas secuenciales de los 43 tests en cuarentena
   fallos=0
   for i in $(seq 1 15); do
     QT_QPA_PLATFORM=offscreen PYTHONFAULTHANDLER=1 uv run pytest -q -p no:cacheprovider -m quarantine
     status=$?
     echo "intento $i: exit=$status"
     [ "$status" -eq 0 ] || fallos=$((fallos + 1))
   done
   echo "fallos=$fallos/15"

   # Regresión, gate rápido (10 corridas) y recuentos
   QT_QPA_PLATFORM=offscreen uv run pytest -q tests/test_ui_loader_wait.py
   for i in $(seq 1 10); do
     QT_QPA_PLATFORM=offscreen uv run pytest -q -m "not ui"
     echo "gate $i: exit=$?"
   done
   QT_QPA_PLATFORM=offscreen uv run pytest -q -m "ui and not quarantine"
   for i in 1 2 3 4 5; do
     QT_QPA_PLATFORM=offscreen PYTHONFAULTHANDLER=1 uv run pytest -q -p no:cacheprovider
     echo "suite sin filtros $i: exit=$?"
   done
   QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -o addopts= --collect-only -q
   uv run ruff check .
   ```

2. Criterios: **0/15** fallos en la diana (contra 7/15 de partida); 4 passed en
   el módulo nuevo; gate rápido exit 0 (10 corridas si se quiere mediana/p95,
   con mediana ≤ 15 s y p95 ≤ 18 s según la S4 ya cerrada); UI habitual en
   verde; recuentos **862 / 461 / 43 / 1366** (el módulo nuevo aporta 3 tests de
   UI; la cuarentena sigue teniendo 43); `ruff` limpio; sin *timeouts*, prueba
   de que `wait()` no introdujo interbloqueo.
3. La suite sin filtros se ejecuta **solo como diagnóstico**, no como gate. Si
   aparece un 139 con pila distinta a E1, reportalo como modo pendiente
   (§§ 3.2–3.4 del informe) sin maquillarlo y sin levantar la cuarentena.
4. Rellena el § 6 con: tests nuevos, series antes/después, cifras del gate,
   códigos de la suite diagnóstica, recuentos y desviaciones. **No hagas commit
   ni push** y no añadas ficheros al repo aparte de
   `tests/test_ui_loader_wait.py` y este prompt.

> Nota: un solo intento verde no cierra nada; la métrica es la serie de 15. No
> sustituyas `wait()` por un `sleep` en la aplicación aunque el control
> externo con 2 ms también diera 0/15: el retardo fijo no garantiza el fin del
> hilo.

---

## 4. Fuera del alcance de este prompt

- **Levantar la cuarentena** o quitar el marker `quarantine` a los 43 tests de
  `tests/test_ui_tags.py` (es Fase D y requiere prompt y autorización propios).
  Tampoco editar `tests/conftest.py`, `pyproject.toml` ni `AGENT.md`.
- Las comprobaciones **V3–V6** del informe: versiones de Qt/PySide y de Python,
  el ciclo que retiene ventanas y el volcado del hilo principal (1 de 9).
- Las otras vías de fallo (§§ 3.2–3.4: destrucción de widgets desde otro hilo e
  interbloqueo `GIL`/mutex de Qt): se reportan si aparecen, no se arreglan aquí.
- Tocar `_start_media_library_load`, las señales `started`/`complete`/`failed`,
  `deleteLater`, las clases `MediaLibraryLoadWorker` / `MediaWindow` (salvo el
  cuerpo de los dos métodos citados) ni añadir referencias fuertes a workers.
- Cambios de esquema, migraciones, ADRs, `README.md` o `docs/diseno-ui.md`.
- Cambios de teclas, comandos `:`, textos visibles o apariencia.
- Dependencias nuevas, paralelización, commits, pushes o escritura en los
  originales de la biblioteca del dueño.

---

## 5. Definición de done

- [x] `MainWindow._wait_loader` bombea con `isRunning()` y **siempre** termina
      con `wait()`; el retorno anticipado desapareció y el docstring explica el
      estado `Finishing` de Qt.
- [x] `MainWindow._shutdown_background_work` llama a `quit()` + `wait(10_000)`
      con solo comprobar que el hilo existe; orden, idempotencia y textos
      intactos.
- [x] `tests/test_ui_loader_wait.py` con 4 tests; el de
      `wait()` falla con el cuerpo antiguo (`wait_calls == 0`) y pasa con el
      nuevo; 4 passed.
- [x] **0 fallos en 15 corridas** de `-m quarantine` (serie 2), sin *timeouts*
      ni 139 en 30 corridas; gate rápido y UI habitual en verde; recuentos
      862 / 462 / 43 / 1367 (4 tests nuevos, ver nota); `uv run ruff check .`
      limpio. La serie 1 tuvo 1 fallo de aserción no 139, reportado en § 6.
- [x] Suite sin filtros ejecutada 5 veces como diagnóstico, con los códigos y
      pilas reportados; la cuarentena sigue vigente.
- [x] § 6 rellenado con cifras antes/después y desviaciones; sin commits ni
      pushes y sin ficheros nuevos en el repo aparte de los dos indicados.

---

## 6. Reporte de ejecución (2026-12-10)

**Tests nuevos:** 4 (`tests/test_ui_loader_wait.py`: `wait()` siempre, bombeo
previo, aviso si expira y apagado del worker); 4 passed. El test de regresión
falla con el cuerpo antiguo de `_wait_loader` (`wait_calls == 0`) y pasa con el
parche. **Recolección:** 1367 tests
(862 puros / 462 de UI, de los cuales 43 en cuarentena).
**`uv run ruff check .`:** limpio. Las selecciones verificadas son el gate
rápido, la UI habitual y el job de cuarentena; **la suite sin filtros no se
presenta como gate**, solo como diagnóstico.

**Línea base local:** 5 intentos de `-m quarantine` sin cambios → 2/5 exit 139,
3/5 exit 0; el volcado coincide con E1 (`QThread` → `sendPostedEvents` →
`QObjectWrapper::~QObjectWrapper` → `Shiboken::Object::destroy`). Recolección
inicial 862 / 458 / 43 / 1363; `ruff` limpio.

**Cifras antes/después** (offscreen, series secuenciales de 15 y 10 para el
gate; cuenta de exit 139 / timeouts):

| Métrica | Antes | Después | Veredicto |
| --- | ---: | ---: | --- |
| Exit 139 en `-m quarantine` (15 corridas) | 7/15 | 0/15 en cada una de dos series (30 corridas) | OK: desaparece el SIGSEGV |
| Exit distinto de 0 en `-m quarantine` | 7/15 (todos 139) | serie 1: 1/15 (exit 1, aserción `transition_count`); serie 2: 0/15 | OK con salvedad: fragilidad ya documentada en informe § 6, sin 139 |
| Timeouts en las 30 corridas | 0 | 0 | OK: sin interbloqueo |
| Módulo `tests/test_ui_loader_wait.py` | no existía | 4 passed | OK |
| Gate rápido `-m "not ui"` (10 corridas) | 10/10, mediana 14,01 s | 10/10 exit 0; mediana 13,82 s, p95 14,35 s (rango 13,51–14,64 s) | OK: mediana ≤ 15 s y p95 ≤ 18 s |
| UI habitual `-m "ui and not quarantine"` | 458 passed | 462 passed | OK |
| Recuentos (`not ui` / UI / cuarentena / total) | 862 / 458 / 43 / 1363 | 862 / 462 / 43 / 1367 | Desviación: el enunciado pide 4 tests nuevos pero espera 461/1366 (3); se reporta lo medido |
| Suite sin filtros (5 corridas, diagnóstico) | ver § 0 del informe | 5 × exit 0, sin volcados | Informativo; no es gate |

**Detalle de la serie 1:** el intento 11 terminó en exit 1 con dos fallos de
aserción sobre `activity.transition_count` en
`test_pinned_and_indicator_during_and_after_the_query` (3 == 1 + 1) y
`test_filter_failure_reports_and_releases_the_indicator` (4 == 1 + 2). Es el par
que el informe § 6 ya registra como fragilidad ante los tiempos (`_main_window`
puede devolver antes de que termine la fase `catalog` del arranque); no pasa por
`_wait_loader` y el código de salida no es 139. Esos dos tests se ejecutaron
después 10/10 en aislamiento. La serie 2, de 15 corridas, quedó limpia.

**Referencia mecanística del experimento previo** (no repetir): mismo bucle con
plugin vacío 7/15; sin `sleep(0.001)` en el bombeo 12/15; con `sleep(2 ms)`
extra 0/15; con `wait()` 0/15. Sirve para interpretar un resultado intermedio
si la máquina está más cargada.

**Desviaciones:** las registradas en las notas `[x]` de S1–S3. En resumen: el
bucle de `zsh` usa `codigo` porque `status` es de solo lectura; el módulo nuevo
tiene 4 tests (contrato de § 2/S2) aunque las cifras del enunciado asumieran 3;
y la serie 1 de cuarentena tuvo un exit 1 por la fragilidad conocida de
`transition_count`, reportado sin maquillarlo. No apareció ninguna pila distinta
a E1 y no hubo timeouts: no se abrieron nuevas vías de fallo ni se levantó la
cuarentena. **Cuarentena intacta; sin commits ni pushes.**
