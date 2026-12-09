# Informe preliminar — Volcado de memoria (SIGSEGV) en la suite de tests

- **Fecha:** 2026-12-08 (investigación iniciada el 2026-12-07)
- **Ámbito:** `src/foto/ui/app.py` (`MediaLibraryLoadWorker`, `MainWindow`,
  `_start_media_library_load`, `_shutdown_background_work`, `_wait_loader`,
  `_reload_filter`, `_cancel_filter`), `src/foto/ui/window.py`,
  `tests/test_ui_tags.py`, `tests/test_ui_map.py`; fuentes de Qt 6.12.1 y de
  PySide6/Shiboken 6.12.1, leídos para interpretar las pilas nativas.
- **Estado:** informe **preliminar de evidencias**. La investigación sigue en
  curso: la causa que aquí se propone está sustentada por las evidencias pero
  **aún no se ha verificado con un experimento controlado** (§ 5). No se ha
  modificado código de la aplicación; la anotación del 10-dic (§ 9) documenta la
  situación provisional tras la cuarentena de `test_ui_tags.py`.
- **Objetivo:** explicar por qué la suite de tests termina de forma intermitente
  con `Fatal Python error: Segmentation fault` (código de salida 139) desde
  finales de noviembre, en qué momento se produce y por qué, y dejarlo por
  escrito antes de proponer el arreglo.
- **Relacionado:** `prompts/ejecutar-actualizar-pyside6-6.12.1.md` (intento
  previo, que no resolvió el fallo; su diagnóstico se contrasta en § 4),
  `prompts/auditoria-suite-tests.md` (estrategia de tiers) y
  `prompts/ejecutar-auditoria-tests-fase-a-2.md` (cuarentena documentada; su
  ejecución se registra en § 9).

> **Convención de este informe.** Cada afirmación lleva una marca:
> **[medido]** observado en esta máquina, con el comando para repetirlo;
> **[fuente]** leído en el fuente de la versión que se cita;
> **[hipótesis]** explicación que encaja con las evidencias y que todavía no se
> ha confirmado con un experimento.

---

## 0. Resumen

La suite muere por un **uso de memoria ya liberada** (*use-after-free*) en la
destrucción del objeto que carga el catálogo. En 8 de los 9 volcados nativos
analizados, el hilo que falla es el **hilo worker** del catálogo, en la última
instrucción de su rutina de cierre, borrando el objeto C++
`MediaLibraryLoadWorker`. En ese momento el objeto Python asociado a ese objeto
C++ ya no existe: Python lo había liberado antes **[medido]**.

La causa propuesta es una **carrera entre dos hilos** **[hipótesis]**:

1. La aplicación espera a que termine el hilo worker usando
   `QThread.isRunning()`.
2. En las versiones de Qt instaladas, `isRunning()` pasa a `False` **antes** de
   que el hilo termine de cerrarse: el borrado del worker ocurre después
   **[medido]**.
3. El hilo principal, creyendo que el worker ya no existe, suelta la última
   referencia a su objeto Python y Python lo libera **[medido]**, mientras el
   hilo worker todavía va a utilizarlo para invalidarlo **[medido]**.

No se ha encontrado ninguna evidencia de que el fallo dependa de la versión de
Python (3.15). Apunta a un defecto de sincronización propio de la aplicación
que se hizo patente al añadir la recarga por `:filter`. Por eso actualizar
PySide6 de 6.12.0 a 6.12.1 no podía resolverlo.

Quedan una segunda vía de fallo y un interbloqueo relacionados (§ 3.2 y § 3.3),
y seis comprobaciones experimentales por hacer (§ 5).

---

## 1. Entorno y reproducción

| Elemento | Valor |
| --- | --- |
| Árbol | commit `b697a98`, sin cambios locales |
| Intérprete | Python 3.15.1 x86_64 (gestionado por `uv`) |
| Qt / PySide6 / Shiboken | 6.12.1 (`qVersion()` = 6.12.1) |
| Sistema | macOS 15.8.3, `QT_QPA_PLATFORM=offscreen` |
| Suite completa | 1321 tests; 6 de 10 corridas terminan en 139 (cifras del intento anterior) |
| Módulo `tests/test_ui_tags.py` | 43 tests; **3 de 5 corridas terminan en 139** **[medido]** |

**Comando de reproducción** (desde la raíz del repo):

```sh
QT_QPA_PLATFORM=offscreen PYTHONFAULTHANDLER=1 uv run pytest -q tests/test_ui_tags.py; echo "exit=$?"
```

El fallo depende del encadenado temporal entre hilos, así que la proporción
varía: con instrumentación ligera se han obtenido entre 2 y 5 fallos de cada 6
corridas, según el día y la técnica de observación.

---

## 2. Evidencias

### E1. Dónde falla **[medido]**

Hay 9 informes nativos de macOS del 7-dic (12:30–12:36), generados por otros
trabajos sobre el repo, en `~/Library/Logs/DiagnosticReports/python3.15-*.ips`
(macOS va retirando los antiguos a `Retired/`). En los 9, la pila del hilo que
falla es la misma:

```
_pthread_start
QThreadPrivate::start            (sin símbolo; identificado por el fuente de Qt)
QThreadPrivate::finish           (sin símbolo; idem)
QCoreApplicationPrivate::sendPostedEvents
QCoreApplication::sendEvent
QApplication::notify → QApplicationPrivate::notify_helper
QObjectWrapper::event → QObject::event
QObjectWrapper::~QObjectWrapper  →  Shiboken::Object::destroy   (en 3 de los 9)
dirección no válida 0xaaaaaaaaaaaaaaaa
```

- **8 de 9**: el hilo se llama `QThread`. Es el hilo worker del catálogo,
  entregando su evento de borrado diferido (`DeferredDelete`).
- **1 de 9**: el hilo principal, dentro de un *callback* diferido de CPython
  (`_Py_HandlePending` → `_make_pending_calls`) invocado desde
  `QWidgetWrapper::paintEvent`. Sin explicar (§ 3.4).

Los dos fotogramas sin símbolo son funciones internas de Qt sin exportar; se
han identificado por correspondencia con el fuente de Qt 6.12.1, donde
`QThreadPrivate::finish()` es la única vía que llega a
`sendPostedEvents(DeferredDelete)` desde el arranque de un hilo.

### E2. El hilo worker está en su rutina de cierre **[fuente]**

`src/corelib/thread/qthread_unix.cpp` de Qt 6.12.1:

```cpp
void QThreadPrivate::finish(bool calledFromExit)
{
    ...
    d->threadState = QThreadPrivate::Finishing;
    locker.unlock();
    emit thr->finished(QThread::QPrivateSignal());
    QCoreApplication::sendPostedEvents(nullptr, QEvent::DeferredDelete);
    QThreadStoragePrivate::finish(&d->data->tls, calledFromExit);
    ...
}
```

Es decir: Qt marca el hilo como «cerrándose», **después** emite `finished()` y
**después** ejecuta los borrados diferidos de ese hilo. En la aplicación, el
borrado del worker está cableado justo ahí
(`MainWindow._start_media_library_load`):

```python
self._loader_thread.finished.connect(self._loader.deleteLater)
```

Por eso el objeto C++ del worker se borra dentro de la rutina de cierre de su
hilo.

### E3. `isRunning()` deja de ser verdadero antes de que el hilo acabe **[medido]**

Comprobación aislada sobre el Qt instalado, sin código de la aplicación
(`repro/comprobacion_qt.py`): un hilo cuyo slot de `finished` (conexión directa)
duerme 0,4 s.

```
2. isRunning()=False · isFinished()= True (aún en rutina de cierre)
   wait() devolvió True tras 0.404 s de espera
```

`isRunning()` ya devuelve `False` mientras el hilo sigue 0,4 s trabajando, y
solo `wait()` espera a que termine de verdad. `src/corelib/thread/qthread.cpp`
de Qt 6.12.1:

```cpp
bool QThread::isRunning() const  { ... return d->threadState == QThreadPrivate::Running; }
bool QThread::isFinished() const { ... return d->threadState >= QThreadPrivate::Finishing; }
```

La documentación de la propia clase lo advierte: «el hilo puede seguir
ejecutándose durante un tiempo arbitrario después de emitirse `finished()`;
para sincronizar con todos los efectos del hilo, llama a `wait()` y comprueba
que devuelve `true`». El estado `Finishing` no aparece en las ramas 6.7 y 6.8 de
Qt y sí en las ramas 6.9 a 6.12 **[fuente]**.

### E4. La aplicación usa `isRunning()` como «el hilo ya terminó» **[fuente]**

En `src/foto/ui/app.py`:

- `MainWindow._wait_loader` (añadido en `60859f0`, 29-nov, con la integración de
  `:filter`):

  ```python
  if not thread.isRunning():
      return
  ...
  while thread.isRunning() and time.monotonic() < limite:
      app.processEvents()
      time.sleep(0.001)
  ```

- `MainWindow._shutdown_background_work`: solo espera si el hilo «sigue
  ejecutándose»:

  ```python
  if thread is not None and thread.isRunning():
      thread.quit()
      if not thread.wait(10_000):
          logger.warning("el worker de carga no terminó en 10 s")
  ```

En ambos casos, si el hilo ya está en el estado «cerrándose», la aplicación
continúa sin esperar a que el worker haya sido destruido.

### E5. El objeto destruido es el worker y su objeto Python ya estaba liberado **[medido]**

Dos sesiones con `lldb`, con el asignador normal de memoria (una tercera, con
el depurador de memoria, se describe en E6). Ambas terminaron en el fallo:

```sh
QT_QPA_PLATFORM=offscreen lldb --batch -o "process handle SIGSEGV -s true -p false" \
  -o run -o "bt 14" -o "register read rax rbx rdi" \
  -- .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_ui_tags.py
```

- El objeto C++ que se está destruyendo es de la clase `MediaLibraryLoadWorker`
  (tipo leído de la memoria del objeto Python).
- En una sesión, la memoria del objeto Python era legible y su contador de
  referencias valía **0**. Un objeto vivo nunca tiene recuento 0.
- En otra, el mismo objeto tenía sobrescrito un campo con un valor ajeno
  (`0xffffffff00000008`): la memoria ya la usaba otra asignación.

### E6. La memoria del objeto Python está marcada como liberada **[medido]**

Con el depurador de memoria de CPython (que rellena con `0xdd` la memoria que
libera):

```sh
QT_QPA_PLATFORM=offscreen PYTHONMALLOC=debug uv run pytest -q tests/test_ui_tags.py
```

Resultados: 4 fallos de 5 corridas y, en la sesión de `lldb`, los seis
primeros valores de 8 bytes del objeto eran `0xdddddddddddddddd`. La
instrucción que falla es la primera lectura de
`Shiboken::Object::clearReferences`:

```
-> movq 0x10(%rax), %r14      ; rax = 0xdddddddddddddddd
```

Es la prueba de que Python liberó ese objeto antes de que Shiboken lo usara.

### E7. Shiboken usa el objeto Python sin protegerlo **[fuente]**

Destructor que genera Shiboken 6.12.1 para las clases de Qt con funciones
virtuales:

```cpp
QObjectWrapper::~QObjectWrapper()
{
    auto *wrapper = Shiboken::BindingManager::instance().retrieveWrapper(this);
    Shiboken::Object::destroy(wrapper, this);
}
```

- `retrieveWrapper` devuelve un puntero **prestado** (sin incrementar el
  contador de referencias) y sin retener el *GIL* (el mutex global del
  intérprete).
- `Object::destroy` solicita el *GIL* y después trabaja con ese puntero.

Entre ambas llamadas, el hilo principal puede quedarse con el *GIL* y liberar
el objeto.

### E8. PySide no retiene el objeto Python del worker **[medido]**

En PySide6 6.12.1, conectar una señal a un método de un `QObject` no mantiene
vivo su objeto Python (`repro/comprobacion_qt.py`):

```
1. wrapper del worker vivo tras conectar y soltar la referencia: False
```

Las referencias al wrapper del worker son, por tanto, solo
`MainWindow._loader` y las variables locales de `_reload_filter` y
`_cancel_filter`.

### E9. Cuándo se liberan los wrappers de los worker **[medido]**

Con un plugin de diagnóstico externo (un `weakref` por worker) se comprobó que:

- Los worker sustituidos por una recarga se liberan en el hilo principal al
  volver de `_reload_filter` (36 worker creados; de 29 a 31 liberados en las
  corridas que terminaron).
- El último worker de cada test sobrevive al test porque su ventana lo
  referencia.

### E10. Retener el objeto Python del worker evita el fallo **[medido, con reservas]**

Un plugin de diagnóstico que, entre otras cosas, guardaba una referencia fuerte
a cada worker produjo **0 fallos en 6 corridas**. No es una prueba limpia:
ese plugin añadía también una conexión más a `finished` y escrituras a disco,
que alteran los tiempos. Es un indicio coherente con la causa propuesta, no una
confirmación.

### E11. Las ventanas de los tests sobreviven al test y las recoge el recolector de ciclos **[medido]**

Los tests cierran sus ventanas con `close()`, que solo las oculta. Sus objetos
Python siguen vivos después de terminar el test y se liberan cuando el
recolector de ciclos de Python hace una pasada, en un momento y en un hilo
cualesquiera. Se ha observado al recolector liberando el último worker de una
ventana de un test anterior desde **un hilo worker**, mientras ese hilo cargaba
otro catálogo. Que esto se deba a un ciclo de referencias entre la ventana y
sus hijos, y cuál es ese ciclo, no está identificado **[hipótesis]**.

### E12. Interbloqueo entre el *GIL* y un mutex de Qt **[medido]**

Una de las corridas observadas se quedó colgada. La muestra de pilas con
`sample` mostró dos hilos esperando uno al otro:

| Hilo | Qué tiene | Qué espera |
| --- | --- | --- |
| Principal | el *GIL* (dentro de `setStyleSheet` llamado desde Python) | el mutex global de conexiones de Qt, en `QObject::connectImpl` |
| Worker | ese mutex de Qt (dentro de `QObject::~QObject`) | el *GIL*, en `QThreadWrapper::disconnectNotify` |

Que el hilo principal retenga el *GIL* se deduce de que es el único otro hilo
activo y de que está dentro de una llamada de Python a C++ **[hipótesis]**.
Solo se ha capturado una vez y bajo `lldb`.

### E13. Cronología **[medido]**

| Fecha | Commit | Hecho |
| --- | --- | --- |
| 2026-10-24 | `71321e6` | `uv.lock` ya fija PySide6 6.12.0 |
| 2026-11-21 | `470a71d` | Arranque progresivo: aparece el hilo worker y `finished.connect(...deleteLater)` |
| 2026-11-27 | — | Primer volcado registrado |
| 2026-11-29 | `60859f0` | Integración de `:filter`: aparece `_wait_loader` y la sustitución del worker |
| 2026-12-01 | `47ba9a0` | Actualización a 6.12.1, sin efecto |

El intérprete 3.15.1 lleva instalado desde el 24-oct.

---

## 3. Diagnóstico preliminar

### 3.1. Modo dominante (8 de 9 volcados): carrera al cerrar el hilo worker

**[hipótesis]**, compatible con E1 a E10:

1. El usuario cambia el filtro. `MainWindow._reload_filter` cancela el worker
   anterior y llama a `_wait_loader`, que bombea eventos hasta que
   `isRunning()` sea falso.
2. Al procesar los eventos, la señal final del worker provoca `quit()` en su
   hilo. El hilo sale de su bucle, Qt lo marca «cerrándose» e
   `isRunning()` pasa a `False`.
3. `_wait_loader` devuelve. El hilo worker, mientras tanto, está en
   `finish()`: emite `finished`, se ejecuta `deleteLater()` y empieza a borrar
   el objeto C++ del worker. Su destructor obtiene el puntero al objeto Python
   y pide el *GIL*.
4. El hilo principal, que tiene el *GIL*, sigue ejecutando: crea el worker
   nuevo (`self._loader = ...`) y, al volver de `_reload_filter`, suelta la
   variable local `anterior`, la última referencia al objeto Python del worker
   anterior.
5. Python libera ese objeto. Como el objeto C++ aún era válido, además lo
   borra él mismo desde el hilo principal.
6. El hilo worker consigue el *GIL* y continúa el paso 3 con el puntero del
   objeto ya liberado: lee memoria libre y el proceso recibe `SIGSEGV`.

El reparto del *GIL* decide el resultado: si el hilo worker llega antes, todo
termina bien; por eso el fallo es intermitente y cambia con la carga de la
máquina. En el paso 5 hay además un **doble borrado** posible del mismo objeto
C++ (un borrado en cada hilo), no observado directamente.

### 3.2. Segunda vía: objetos de Qt destruidos fuera del hilo principal

**[hipótesis]**, a partir de E11. Las ventanas y sus widgets solo se destruyen
cuando el recolector de ciclos decide, a veces en un hilo worker. Qt exige
destruir los widgets en el hilo principal. Esto encaja con los volcados del
27-nov, que ocurrían en el hilo principal con la pila de Python en
«Garbage-collecting» y en el manejador de Shiboken que aplaza esos borrados al
hilo principal. No se ha reproducido de forma aislada.

### 3.3. Tercera vía: interbloqueo

**[hipótesis]**, a partir de E12. Es la misma carrera de 3.1 vista de otra
forma: el hilo principal sigue trabajando mientras el hilo worker aún se está
cerrando, y cada uno retiene lo que el otro necesita. Se manifestaría como una
corrida que no termina, no como un volcado.

### 3.4. Sin explicar

El volcado del hilo principal con `_make_pending_calls` (1 de 9) no tiene
explicación todavía. El candidato es el mecanismo de Shiboken 6.12.1 que aplaza
al hilo principal el borrado de widgets liberados desde otro hilo, ahora
también para las clases derivadas de Python (arreglo PYSIDE-3473).

---

## 4. Contraste con el diagnóstico del intento anterior

`prompts/ejecutar-actualizar-pyside6-6.12.1.md` atribuía el fallo a un defecto
de Shiboken con Python 3.15 y confiaba en los arreglos de 6.12.1. Esta
investigación sugiere otra cosa:

| Afirmación anterior | Evidencia actual |
| --- | --- |
| El fallo está en el puente Shiboken/Python 3.15 | El desenlace ocurre en Shiboken, pero el desencadenante es que la aplicación sigue sin esperar al hilo (E3, E4). No se ha encontrado ninguna dependencia de la versión de Python; falta confirmarlo (§ 5, V4) |
| El hilo del worker «no es el hilo que falla» (§ 0 del prompt; el propio prompt lo corrigió después en su addendum) | En 8 de 9 volcados nativos sí es el hilo que falla (E1) |
| El recolector de Python no es el disparador | Coincide para el modo dominante; sí interviene en la segunda vía (E11) |
| Opción abierta 1: cambiar de versión de Python | No se espera que sirva (sin verificar) |
| Opción abierta 2: esperar con `wait()` antes de sustituir el worker | Es la dirección correcta para el modo dominante |

---

## 5. Comprobaciones pendientes

Ninguna se ha ejecutado todavía. Todas se pueden hacer fuera del repositorio.

| # | Comprobación | Resultado esperado si la causa es la propuesta |
| --- | --- | --- |
| V1 | Reproducer mínimo con el cableado de la aplicación, sin ella (`repro/repro_worker.py`) | Falla |
| V2 | Prototipo del arreglo: esperar con `thread.wait()` en vez de `isRunning()`, aplicado desde un plugin externo | 0 fallos en 15 corridas o más |
| V3 | Mismo intérprete 3.15 con PySide6 6.8 (sin el estado «cerrándose») y con 6.12.1. Distingue si el desencadenante es la versión de Qt/PySide | No falla con 6.8; falla con 6.12.1 |
| V4 | PySide6 6.12.1 con Python 3.13 | Falla igual (la versión de Python no importa) |
| V5 | Identificar el ciclo que retiene a las ventanas y medir el efecto de destruirlas en el cierre de cada test | Desaparece la segunda vía |
| V6 | Explicar el volcado del hilo principal (1 de 9) | — |

Después: medir la suite completa antes y después del prototipo (10 corridas de
cada) y redactar el informe definitivo con el plan por fases.

---

## 6. Límites de estas evidencias

- Todo se ha medido en macOS x86_64 con la plataforma `offscreen`. En Linux no
  se ha medido; el reparto de tiempos entre hilos puede ser distinto.
- El fallo depende del tiempo: observar lo altera. Las cifras de cada técnica
  no son comparables entre sí.
- No se ha obtenido la cronología nativa completa de un fallo: la corrida
  preparada para ello terminó en el interbloqueo de E12.
- Dos resultados propios fueron erróneos y se descartaron: un primer plugin
  retenía los worker (por eso «no se liberaba ninguno») y el segundo no
  conservaba los objetos `weakref` (por eso su aviso nunca se disparaba). No
  deben reutilizarse sus registros.
- Bajo instrumentación aparecieron 2 fallos de aserción
  (`transition_count`, en `test_pinned_and_indicator_during_and_after_the_query`
  y `test_filter_failure_reports_and_releases_the_indicator`) que no se han
  observado sin instrumentar. No se han atribuido; pueden ser fragilidad de
  los tests ante los tiempos **[hipótesis]**.

---

## 7. Orientación provisional para otros trabajos

Válida solo hasta que exista el aviso formal y el arreglo:

1. **Reconocer el problema.** Código de salida 139 y
   `Fatal Python error: Segmentation fault`. Con `PYTHONFAULTHANDLER=1`, la
   pila contiene `sendPostedEvents`, `QObjectWrapper::~QObjectWrapper` y
   `Shiboken::Object::destroy` en un hilo llamado `QThread`.
2. **Si coincide**, no lo atribuyas al cambio que estás probando: vuelve a
   ejecutar la suite. Si la pila es distinta, trátalo como un fallo nuevo.
3. **Para aislar tus propios cambios**, ejecuta los módulos de tests por
   separado. Los volcados registrados señalan sobre todo a
   `tests/test_ui_tags.py` y, en el intento anterior, a `tests/test_ui_map.py`.
4. **No apliques mitigaciones** en la aplicación ni en los tests, ni cambies
   dependencias, sin autorización expresa. Es el criterio que ya fijó el
   prompt anterior.
5. **Con la cuarentena vigente** (commit `74e221a`): el gate es
   `-m "not ui"` (861 tests) y la UI habitual
   `-m "ui and not quarantine"` (458); los 43 tests aislados se ejecutan con
   `-m quarantine` en un job separado con reintento, documentado en `AGENT.md`
   § Tests. `uv run pytest` sin filtros no es el gate (§ 9).

---

## 8. Artefactos

Los registros y scripts de esta investigación están fuera del repositorio, en
un directorio temporal que el sistema puede borrar:

```
/private/var/folders/qs/gg68y96s39vfxkj7bhy6bdt80000gn/T/opencode/foto-segv-investigacion/
```

- `repro/comprobacion_qt.py`: comprobaciones aisladas de E3 y E8.
- `repro/repro_worker.py`: reproducer mínimo, aún sin ejecutar.
- `repro/segv_lldb.py`, `lldb_crash.cmds`: guiones para `lldb`.
- `plugin/`: plugins de pytest externos (`segv_trace.py` y `segv_weak.py` son
  los dos descartados).
- `sample_hang.txt`: muestra de pilas del interbloqueo.
- `src/`: fuentes de Qt, PySide6 y Shiboken consultados.

Las partes relevantes están reproducidas en este informe.

---

## 9. Situación provisional (2026-12-10)

El fallo **sigue sin arreglarse**: no se han ejecutado V1–V6, no se ha tocado
`src/foto/ui/app.py` y la causa de § 3 continúa siendo **[hipótesis]**. Lo que ha
cambiado es el procedimiento de la suite, no el diagnóstico: los 43 tests de
`tests/test_ui_tags.py` están aislados temporalmente con el marker `quarantine`
(commit `74e221a`, prompt `ejecutar-auditoria-tests-fase-a-2.md`). No son
`skip`/`xfail`: siguen recolectados y ejecutables, y la Fase D los reincorpora.

| Selección (offscreen) | Tests | Resultado del 9-dic |
| --- | ---: | --- |
| `-m "not ui"` (gate rápido) | 861 | exit 0, 19 s |
| `-m "ui and not quarantine"` (UI habitual) | 458 | exit 0, 24 s |
| `-m quarantine` (job separado) | 43 | **FALLA**: 139 en 5 de 5 intentos |
| `-m "not quarantine"` | 1319 | — |
| sin filtros (solo diagnóstico, no gate) | 1362 | exit 0, 45 s en esa corrida |

El job separado usa `PYTHONFAULTHANDLER=1` y hasta 5 intentos; su comando está
en `AGENT.md` § Tests. Cada corrida del job terminó en 139 y la pila coincide
con E1: `sendPostedEvents` → `QObjectWrapper::~QObjectWrapper` →
`Shiboken::Object::destroy` en un hilo `QThread`. Es el mismo fallo
preexistente, no una regresión de la cuarentena; un reintento verde, si
apareciera, no borraría los volcados. Que la suite sin filtros terminara en
verde una vez no contradice E1: el fallo es intermitente y depende del reparto
de tiempos entre hilos (§ 6).

**Consecuencias para esta investigación:** la cuarentena hace medible el gate
rápido, pero no estabiliza el módulo aislado, así que el reproducer y el
prototipo del arreglo siguen siendo necesarios. El incumplimiento del umbral de
duración del gate (19,27 s / 19,79 s frente a 15 s / 18 s) queda como tarea
abierta en el prompt anterior y no se renegocia aquí. Anotación registrada sin
commits ni pushes adicionales.
