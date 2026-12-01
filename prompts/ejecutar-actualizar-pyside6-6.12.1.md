# Prompt — Ejecutar la actualización a PySide6 6.12.1 y verificar el segfault

> Prompt autocontenido y ejecutable por un agente. Se ejecuta **solo cuando
> PySide6 6.12.1 esté publicado en PyPI**. No modifica código de la aplicación:
> actualiza la restricción de dependencias y el lock, y comprueba con la suite
> completa que el segfault descrito en § 0 ha desaparecido.
>
> **Seguimiento.** Este fichero es el registro de tareas. Al terminar cada una:
> márcala `[x]` con la fecha y, si hubo desviaciones del enunciado, añade debajo
> una línea `> Nota (fecha): …`. No reordenes ni borres tareas; si aparece una
> pendiente nueva, añádela al final con el mismo formato. Una tarea solo está
> cerrada con la verificación correspondiente en verde. **No hagas `git commit`
> ni `git push`:** los cambios quedan en el árbol a la espera de confirmación.

## Resumen de estado

| Tarea | Alcance | Estado |
| --- | --- | --- |
| S1 | Comprobar que 6.12.1 está publicada y trae los arreglos | Hecho 2026-12-01 |
| S2 | Subir el mínimo en `pyproject.toml` y actualizar `uv.lock` | Hecho 2026-12-01 |
| S3 | Verificar el segfault: 10 corridas normales + 5 con GC agresivo | NO CERRADA — FALLA 2026-12-01 |
| S4 | Reporte y cierre | Hecho 2026-12-01 (solo reporte; segfault no resuelto) |

---

## 0. Misión (el por qué)

El 2026-11-27 apareció un `Fatal Python error: Segmentation fault` (exit 139)
al ejecutar la suite completa, en un entorno **Python 3.15.1 x86_64 + PySide6
6.12.0 + Qt 6.12.0** en macOS (`QT_QPA_PLATFORM=offscreen`). El fallo es
intermitente: se observó una vez en una corrida normal y una de cada tres con
el recolector de basura forzado; el módulo implicado pasa aislado.

Dos volcados de `faulthandler` coinciden en la causa:

- El hilo que falla es el **hilo de la UI**, dentro de `QApplication.processEvents()`
  (o de `ThumbnailDelegate.paint`, `src/foto/ui/grid.py:127`), y la pila de Python
  dice `Garbage-collecting`.
- La pila C muestra `_Py_HandlePending` → `_make_pending_calls` → el manejador
  de borrado en hilo principal de Shiboken (`mainThreadDeletionHandler`), que
  acaba en el destructor del wrapper de un `QLabel` o en una llamada a puntero
  nulo (`0x0`).
- El `QThread` del worker de carga aparece en el volcado solo porque
  `faulthandler` vuelca todos los hilos; **no es el hilo que falla**, y los tests
  ya aseveran que ese hilo termina correctamente.

El diagnóstico apunta a un bug de la capa Shiboken con Python 3.15, no al código
del proyecto. El changelog de **PySide6 6.12.1** (commit `72777c1`, rama de
desarrollo; aún no publicado el 2026-11-27, cuando PyPI marcaba 6.12.0 como
última versión) incluye correcciones que encajan con los volcados:

- `PYSIDE-3221`: Shiboken6 da soporte a Python 3.15.
- `PYSIDE-3473`: el atributo *delete-in-main-thread* no tenía efecto en clases
  derivadas de Python (como `ThumbnailDelegate`).
- `PYSIDE-3479`: doble borrado de widgets en ciertos layouts.
- `PYSIDE-3515`: relaciones padre/hijo incorrectas de las heurísticas del generador.
- `PYSIDE-3517`: crash en Python 3.15 al pasar un temporal a `QTimer.singleShot`.

**Objetivo:** actualizar a 6.12.1 y demostrar, con 15 corridas limpias de la
suite (10 normales + 5 con GC agresivo), que el fallo ya no se reproduce. Si
aparece aunque sea una corrida con crash, **no se da por resuelto**: se adjunta
el volcado y se detiene el trabajo sin aplicar mitigaciones locales.

---

## 1. Lectura obligatoria antes de tocar código

1. `AGENT.md` — reglas no negociables: originales intactos, sin dependencias
   nuevas sin justificar, sin `git commit`/`push` sin permiso, sin tocar ADRs ni
   documentación de diseño sin autorización.
2. `pyproject.toml` (línea de `dependencies`) y `uv.lock` — estado actual de
   PySide6 y de sus paquetes asociados.
3. Este prompt, § 0 (diagnóstico), § 3 (tareas) y § 4 (fuera de alcance).
4. Antes de empezar, comprueba el estado del repositorio (`git status --short`)
   y ejecuta la verificación disponible (`uv run pytest -q`, `uv run ruff check .`).
   Registra el número real de tests: no asumas que sigue siendo 1254.

No se modifica código fuente, tests ni documentación del proyecto.

---

## 2. Estado de dependencias que debe quedar al terminar

```toml
# pyproject.toml
dependencies = [
    "PySide6>=6.12.1",   # antes: "PySide6>=6.7"
    "platformdirs>=4.2",
]
```

En `uv.lock`, las versiones resueltas de `PySide6`, `PySide6_Essentials`,
`PySide6_Addons` y `shiboken6` deben ser `6.12.1`. La versión importada en
tiempo de ejecución debe confirmarlo (§ 3, S2). El intérprete sigue siendo
Python 3.15.1: **no se cambia de versión de Python** en este prompt.

---

## 3. Tareas

### [x] S1 — Comprobar que 6.12.1 está publicada y trae los arreglos (2026-12-01)

1. Consulta PyPI y comprueba tanto la versión latest como la existencia del
   release `6.12.1`:

   ```sh
   python3 -c "import json,urllib.request; d=json.load(urllib.request.urlopen('https://pypi.org/pypi/PySide6/json')); print('latest:', d['info']['version']); print('6.12.1 publicada:', '6.12.1' in d['releases'])"
   ```

2. Comprueba que los paquetes que se resuelven junto con `PySide6` también
   tienen release `6.12.1` (si falta alguno, el lock no podrá completarse):

   ```sh
   python3 -c "import json,urllib.request; ps=['PySide6','PySide6_Essentials','PySide6_Addons','shiboken6']; [print(p, '6.12.1' in json.load(urllib.request.urlopen(f'https://pypi.org/pypi/{p}/json'))['releases']) for p in ps]"
   ```

3. Comprueba el changelog oficial de la versión y que aparecen los cinco IDs
   de § 0:

   ```sh
   curl -fsSL https://raw.githubusercontent.com/qtproject/pyside-pyside-setup/dev/doc/changelogs/changes-6.12.1 \
       | grep -E 'PYSIDE-(3221|3473|3479|3515|3517)'
   ```

   Si la ruta `dev` no existe, prueba el árbol `master` o
   `https://code.qt.io/cgit/pyside/pyside-setup.git/plain/doc/changelogs/changes-6.12.1`.

> Nota (2026-12-01): comprobado vía `dev`; los cinco IDs aparecen (3515 dos veces).
> La verificación base previa (`uv run pytest -q`, con 6.12.0 instalada) reprodujo
> el `Fatal Python error: Segmentation fault` en la pila de `QObjectWrapper` /
> `QApplication::notify`, coherente con § 0. `uv run ruff check .` limpio.

4. **Condición de parada:** si `6.12.1` no está publicada, si falta algún
   paquete asociado o si el changelog no contiene esos arreglos, **detente
   aquí**: deja el repositorio intacto, registra lo comprobado en § 6 y no
   continúes con S2. No intentes instalar versiones de develop ni wheels de
   Qt proporcionados por terceros.

### [x] S2 — Subir el mínimo en `pyproject.toml` y actualizar `uv.lock` (2026-12-01)

1. Cambia en `pyproject.toml` la entrada `"PySide6>=6.7"` por
   `"PySide6>=6.12.1"`. No toques ninguna otra dependencia ni la versión de
   Python requerida.
2. Regenera el lock y sincroniza el entorno:

   ```sh
   uv lock
   uv sync
   ```

3. Confirma las versiones efectivas y que Qt sigue siendo 6.12.x:

   ```sh
   uv run python -c "from importlib.metadata import version; print({p: version(p) for p in ('PySide6','PySide6_Essentials','PySide6_Addons','shiboken6')})"
   uv run python -c "import PySide6, PySide6.QtCore as q; print(PySide6.__version__, q.qVersion())"
   ```

   Las cinco versiones de paquete deben ser `6.12.1`; `qVersion()` debe
   empezar por `6.12.`. Si algo resuelve a otra versión, corrige el lock antes
   de pasar a S3 y anota la desviación.

> Nota (2026-12-01): los cuatro paquetes exigidos resuelven 6.12.1 y
> `qVersion()` = 6.12.1. Desviación: `uv lock` también actualizó los paquetes
> asociados transitivos `pyside6-pdf` 6.12.0.140 → 6.12.1.140 y
> `pyside6-webengine` 6.12.0.140 → 6.12.1.140 (dependencias de `pyside6`).

### [ ] S3 — Verificar que el segfault ha desaparecido

1. Crea el ensayo de estrés de GC **fuera del repositorio** (no añadas
   scripts al repo):

   ```sh
   TMP_GC=$(mktemp -d)
   cat > "$TMP_GC/sitecustomize.py" <<'EOF'
   import gc
   gc.set_threshold(1, 1, 1)
   EOF
   ```

2. Ejecuta **10 corridas completas normales**, desde la raíz del repo, con
   volcado de faulthandler activado y salida a ficheros temporales:

   ```sh
   for i in $(seq 1 10); do
     QT_QPA_PLATFORM=offscreen PYTHONFAULTHANDLER=1 uv run pytest -q \
       > "$TMP_GC/normal_$i.log" 2>&1
     status=$?
     echo "normal $i: exit=$status $(tail -1 "$TMP_GC/normal_$i.log")"
   done
   ```

3. Ejecuta **5 corridas completas con GC agresivo**, anteponiendo el
   `sitecustomize` anterior al `PYTHONPATH`:

   ```sh
   for i in $(seq 1 5); do
     QT_QPA_PLATFORM=offscreen PYTHONFAULTHANDLER=1 PYTHONPATH="$TMP_GC" uv run pytest -q \
       > "$TMP_GC/gc_$i.log" 2>&1
     status=$?
     echo "gc $i: exit=$status $(tail -1 "$TMP_GC/gc_$i.log")"
   done
   ```

4. Comprueba de forma explícita que no hubo crash en ninguna de las 15 corridas:

   ```sh
   grep -l -E 'Segmentation fault|Fatal Python error' "$TMP_GC"/*.log || echo "sin crashes"
   uv run ruff check .
   ```

5. **Criterio de aceptación:** las 15 corridas terminan con exit 0, ningún log
   contiene `Segmentation fault` ni `Fatal Python error`, todos reportan el
   total real de tests en verde y `uv run ruff check .` está limpio. Si una
   sola corrida falla, conserva su log completo, marca la tarea como no cerrada
   y **no continúes**: no apliques mitigaciones locales (retener callables de
   `QTimer.singleShot`, evitar `deleteLater()` ni cambiar delegates) sin
   autorización expresa.

> Nota (2026-12-01): **no cerrada**. Con 6.12.1 instalada, 10 de 15 corridas
> terminan en exit 139 con `Fatal Python error: Segmentation fault` (6 normales
> y 4 con GC agresivo); 5 terminan en exit 0. Los 10 logs de crash se conservan
> en `/private/var/folders/qs/gg68y96s39vfxkj7bhy6bdt80000gn/T/opencode/foto-gc.OG9xUN/`
> junto con `sitecustomize.py`. El volcado sigue mostrando
> `Shiboken::Object::destroy` → `QObjectWrapper::~QObjectWrapper` →
> `QApplication::notify` → `sendPostedEvents`, con la pila de Python en
> `tests/test_ui_tags.py` (`_bombear`/`_filter`) o `tests/test_ui_map.py`
> (`_make_window`), y el `QThread` de carga de la UI en el volcado. Total real:
> 1321 tests por corrida. Detenido aquí según § 0 y S3.5: sin mitigaciones
> locales.

### [x] S4 — Reporte y cierre (2026-12-01)

1. Rellena § 6 con: resultado de S1 (URLs consultadas y fecha de publicación),
   diff de `pyproject.toml` y `uv.lock`, versiones antes/después, los 15
   resultados de S3 (exit y última línea de cada log), el resultado del `grep`
   y de `ruff`, y las desviaciones.
2. **No hagas commit ni push.** Deja `pyproject.toml` y `uv.lock` modificados
   y listos para revisión.

> Nota (2026-12-01): se rellena § 6 con el resultado real (FALLA). El alcance de
> esta tarea se limita al reporte: la verificación de S3 no está en verde, por lo
> que la actualización **no se da por resuelta**. No se han aplicado
> mitigaciones, no hay commits ni pushes y no se han añadido ficheros al repo.

---

## 4. Fuera del alcance de este prompt

- Cambios de código fuente, tests, `README.md`, `AGENT.md`, `docs/` ni ADRs.
- Cambio de versión de Python (se mantiene 3.15.1) ni de otras dependencias.
- Instalación de versiones de desarrollo, wheels externos o parches de Shiboken.
- Mitigaciones locales del segfault; solo se aplicarían previa autorización si
  S3 falla con 6.12.1 ya instalada.
- Añadir scripts al repositorio: los logs y el `sitecustomize` viven en `/tmp`.
- `git commit`, `git push` o cambios de configuración de git.

---

## 5. Definición de done

- [ ] S1 confirma que 6.12.1 está publicada en PyPI, que los paquetes asociados
      también lo están y que el changelog contiene `PYSIDE-3221`, `3473`,
      `3479`, `3515` y `3517`. (Si no, el prompt se detuvo aquí.)
- [ ] `pyproject.toml` exige `PySide6>=6.12.1` y `uv.lock` resuelve 6.12.1 en
      los cuatro paquetes; la versión importada y `qVersion()` lo confirman.
- [ ] 10 corridas normales + 5 con GC agresivo, las 15 con exit 0 y sin
      `Segmentation fault` ni `Fatal Python error`.
- [ ] `uv run ruff check .` limpio y suite completa en verde en todas las
      corridas (con el total real de tests registrado).
- [ ] § 6 rellenado, sin commits ni pushes y sin ficheros nuevos en el repo.

---

## 6. Reporte de ejecución (2026-12-01)

**Publicación comprobada:** 2026-12-01 · PyPI latest `6.12.1` · release
`6.12.1` `sí` · paquetes asociados `PySide6_Essentials`, `PySide6_Addons` y
`shiboken6` con release `6.12.1` · changelog
`https://raw.githubusercontent.com/qtproject/pyside-pyside-setup/dev/doc/changelogs/changes-6.12.1`
con `PYSIDE-3221`, `PYSIDE-3473`, `PYSIDE-3479`, `PYSIDE-3515` y `PYSIDE-3517`.

**Versiones:**

| Paquete | Antes | Después |
| --- | --- | --- |
| PySide6 | 6.12.0 | 6.12.1 |
| PySide6_Essentials | 6.12.0 | 6.12.1 |
| PySide6_Addons | 6.12.0 | 6.12.1 |
| shiboken6 | 6.12.0 | 6.12.1 |
| Qt (`qVersion()`) | 6.12.0 | 6.12.1 |

También se actualizaron los paquetes transitivos `pyside6-pdf`
6.12.0.140 → 6.12.1.140 y `pyside6-webengine` 6.12.0.140 → 6.12.1.140.

**Diff de dependencias:** en `pyproject.toml`, `"PySide6>=6.7"` →
`"PySide6>=6.12.1"` (única línea tocada). En `uv.lock`: el specifier de
`pyside6` y las versiones/wheels de `pyside6`, `pyside6-addons`,
`pyside6-essentials`, `pyside6-pdf`, `pyside6-webengine` y `shiboken6` pasan de
6.12.0 a 6.12.1 (las variantes `-pdf`/`-webengine`, a 6.12.1.140). Sin cambios
en la versión de Python ni en otras dependencias.

**Verificación del segfault** (1321 tests por corrida; `Fatal Python error`
presente en 10 de los 15 logs):

| Ensayo | Corridas | exits 0 | `Segmentation fault` / `Fatal Python error` | Veredicto |
| --- | ---: | ---: | --- | --- |
| Normales | 10 | 4 | 6 | FALLA |
| GC agresivo (`1,1,1`) | 5 | 1 | 4 | FALLA |
| `uv run ruff check .` | 1 | 1 | — | OK |

Resultados individuales (exit; última línea del log):

| Corrida | exit | Última línea |
| --- | ---: | --- |
| normal_1 | 0 | `......................... [100%]` |
| normal_2 | 139 | `Extension modules: shiboken6.Shiboken, PySide6.QtCore, PySide6.QtGui, PySide6.QtWidgets, PySide6.QtTest (total: 5)` |
| normal_3 | 139 | `Extension modules: … (total: 5)` |
| normal_4 | 139 | `Extension modules: … (total: 5)` |
| normal_5 | 139 | `Extension modules: … (total: 5)` |
| normal_6 | 0 | `......................... [100%]` |
| normal_7 | 139 | `Extension modules: … (total: 5)` |
| normal_8 | 0 | `......................... [100%]` |
| normal_9 | 139 | `Extension modules: … (total: 5)` |
| normal_10 | 0 | `......................... [100%]` |
| gc_1 | 139 | `Extension modules: … (total: 5)` |
| gc_2 | 139 | `Extension modules: … (total: 5)` |
| gc_3 | 139 | `Extension modules: … (total: 5)` |
| gc_4 | 0 | `......................... [100%]` |
| gc_5 | 139 | `Extension modules: … (total: 5)` |

**Veredicto:** NO RESUELTO. Con 6.12.1 instalada el segfault sigue
reproduciéndose incluso en corridas normales (6 de 10). Detenido según § 0 y
S3.5, sin mitigaciones locales.

**Grep:** `grep -l -E 'Segmentation fault|Fatal Python error' "$TMP_GC"/*.log`
devuelve los 10 logs de crash (`normal_2`, `normal_3`, `normal_4`, `normal_5`,
`normal_7`, `normal_9`, `gc_1`, `gc_2`, `gc_3`, `gc_5`). Los 15 logs completos y
el `sitecustomize.py` se conservan en
`/private/var/folders/qs/gg68y96s39vfxkj7bhy6bdt80000gn/T/opencode/foto-gc.OG9xUN/`.

**Volcado adjunto (gc_1.log, representativo; la pila de Python varía entre
`tests/test_ui_tags.py::_bombear`/`_filter` y `tests/test_ui_map.py::_make_window`):**

```
Fatal Python error: Segmentation fault

Current thread 0x00007ff8584071c0 (most recent call first):
  File "/Users/jose/wrk/foto/tests/test_ui_tags.py", line 173 in _bombear
  File "/Users/jose/wrk/foto/tests/test_ui_tags.py", line 195 in _filter
  File "/Users/jose/wrk/foto/tests/test_ui_tags.py", line 549 in test_filter_command_normalizes_case_and_substitutes
  ...
  File "/Users/jose/wrk/foto/.venv/bin/pytest", line 10 in <module>

Current thread's C stack trace (most recent call first):
  Binary file "…/python3.15", at _Py_DumpStack+0x42
  Binary file "…/python3.15", at faulthandler_dump_c_stack+0x3f
  Binary file "…/python3.15", at faulthandler_fatal_error+0x12d
  Binary file "/usr/lib/system/libsystem_platform.dylib", at _sigtramp+0x1d
  Binary file '<unknown>' [0xaaaaaaaaaaaaaaaa]
  Binary file "…/shiboken6/libshiboken6.abi3.6.12.dylib", at _ZN8Shiboken6Object7destroyEP9SbkObjectPv+0x41
  Binary file "…/PySide6/QtCore.abi3.so", at _ZN14QObjectWrapperD0Ev+0x3f
  Binary file "…/QtCore.framework/Versions/A/QtCore", at _ZN7QObject5eventEP6QEvent+0xaf
  Binary file "…/PySide6/QtCore.abi3.so", at _ZN14QObjectWrapper5eventEP6QEvent+0x9b
  Binary file "…/QtWidgets.framework/Versions/A/QtWidgets", at _ZN19QApplicationPrivate13notify_helperEP7QObjectP6QEvent+0x134
  Binary file "…/QtWidgets.framework/Versions/A/QtWidgets", at _ZN12QApplication6notifyEP6QEvent+0x208
  Binary file "…/PySide6/QtWidgets.abi3.so", at _ZN19QApplicationWrapper6notifyEP6QEvent+0xa7
  Binary file "…/QtCore.framework/Versions/A/QtCore", at _ZN16QCoreApplication9sendEventEP7QObjectP6QEvent+0xae
  Binary file "…/QtCore.framework/Versions/A/QtCore", at _ZN23QCoreApplicationPrivate16sendPostedEventsEP7QObjectiP11QThreadData+0x224
```

El `QThread` de carga (`src/foto/ui/app.py` → `load_library_phases` →
`storage/catalog.py::open_read_only`) aparece en el volcado de todos los logs,
como en § 0.

**Desviaciones:** (S1) la verificación base con 6.12.0 ya reprodujo el
segfault; (S2) `uv lock` actualizó además `pyside6-pdf` y `pyside6-webengine`;
(S3) fallo del bucle por `status` ser variable de solo lectura en zsh, repetido
con `exit_code` y reutilizando el mismo directorio temporal; S3 NO CERRADA por
10 crashes de 15; (S4) reporte rellenado con veredicto FALLA. **Sin commits ni pushes.**

---

### Situación actual (2026-12-01)

**Estado:** trabajo detenido en S3 (NO CERRADA). PySide6 6.12.1 está instalado,
`pyproject.toml` y `uv.lock` están modificados y listos para revisión, y el
segfault sigue sin resolverse. No se han aplicado mitigaciones locales, no hay
`git commit` ni `git push` y no hay ficheros nuevos en el repo. El intérprete
sigue siendo Python 3.15.1 x86_64 (`uv run python` → 3.15.1).

**Diagnóstico añadido tras el reporte:** el fallo está en el puente
C++↔Python de Shiboken, no en la lógica de la aplicación. Dos modos:

- **Modo A (8/10 crashes):** hilo worker, dentro de `QApplication.processEvents()`
  → `sendPostedEvents()` → `QObject::event()` (entrega de un `DeferredDelete`)
  → `QObjectWrapper::~QObjectWrapper()` → `Shiboken::Object::destroy()` con el
  puntero `0xaaaaaaaaaaaaaaaa` (memoria ya liberada). Candidato directo:
  `src/foto/ui/app.py:808`, `self._loader_thread.finished.connect(self._loader.deleteLater)`.
  El worker es un `QObject` sin parent (`:630`, `:788`) movido al hilo worker
  (`:792`); `finished` se emite desde ese hilo, así que la conexión es directa y
  el `deleteLater()` se encola en el event loop que se está apagando, mientras
  que el `quit()` de `:805-806` depende de que el hilo principal siga haciendo
  `processEvents()`.
- **Modo B (2/10 crashes):** hilo principal, dentro de
  `ThumbnailDelegate.paint` (`src/foto/ui/grid.py:148` y `:156`) durante un
  repaint de `QListWidget` en `tests/test_ui_map.py`.

**Agravantes identificados:** `_reload_filter` (`app.py:988-1013`) cancela y
espera al worker anterior (`:970-986`), pero no desconecta señales ni borra el
`QThread` previo antes de sobrescribir `self._loader`/`_loader_thread` (`:1011`);
en varios volcados hay dos workers simultáneos. Hay conexiones globales nunca
desconectadas —`app.aboutToQuit` (`app.py:723`) y
`styleHints().colorSchemeChanged` (`window.py:633`)—, reconocidas como problema
en `tests/test_ui_progressive.py:1449-1452`. Las ventanas de los tests se
`close()` sin `deleteLater()`/`destroy()`, con una única `QApplication` compartida
por 20 fixtures `qapp`.

**Experimentos de comprobación (solo en `/tmp`, sin cambios en el repo):**
`gc.disable()` no reduce los crashes (4/5 frente a 4/5 con GC normal), así que
el recolector de Python no es el disparador. Un test suelto falla 1 de 6 veces,
pero el módulo completo 4 de 5: el fallo depende del estado acumulado y del
orden de los tests.

**Opciones abiertas, pendientes de autorización (ninguna aplicada):**

1. Ejecutar con Python 3.12/3.13 y PySide6 6.12.1, y revalidar las 15 corridas.
2. Mover el `deleteLater()` del worker a un slot del hilo principal y hacer
   `wait()`/desconectar señales antes de sustituir el worker en `_reload_filter`.
3. Desconectar `aboutToQuit` y `colorSchemeChanged` al cerrar la ventana.
4. Cerrar las ventanas de los tests con `deleteLater()` y drenar eventos en el
   teardown.
5. Sustituir los `QTimer.singleShot(0, self._método)` (`panels.py:146`,
   `window.py:626-632`, `help.py:485`) por un `QTimer` con parent y
   `timeout.connect(...)`.
6. Preparar un reproducer mínimo para reportar el fallo aguas arriba.

**Siguiente paso:** a la espera de decisión sobre qué opción aplicar.
