# Prompt — Ejecutar A.2: cuarentena documentada de `test_ui_tags.py`

> Prompt autocontenido y ejecutable por un agente. Cubre **solo** la tarea
> **A.2** del informe [`auditoria-suite-tests.md`](auditoria-suite-tests.md)
> (§§ 0, 1, 2 «Causa raíz 1», 3 «Fase A» y A.2, 4, 5, 6, 7 y 8). Parte de que
> **A.1 + A.3 ya están ejecutados** en
> [`ejecutar-auditoria-tests-fase-a.md`](ejecutar-auditoria-tests-fase-a.md):
> los tiers `ui`/`slow`/`guardrail` están registrados en `pyproject.toml` y
> aplicados por el hook de `tests/conftest.py` (commit `42ce47c`), el reloj de la
> exportación está fijado, y el reparto medido es **861 tests puros / 501 de UI /
> 1362 en total**. El gate rápido dio **10/10 exit 0** pero con mediana de
> **19,27 s** y p95 de **19,79 s**, por encima de los 15 s / 18 s de § 5: la
> tarea S4 del prompt anterior sigue abierta y **A.2 no la cierra**. Las decisiones
> del § 6 del informe están cerradas —sin dependencias nuevas, sin
> paralelización, sin arreglo de la app sin autorización— y los artefactos de
> medición de § 9 pueden haber desaparecido: todas las cifras necesarias están
> reproducidas en § 1 y § 2 del informe y en § 6 del prompt anterior. **No
> reescribas ese contrato: este prompt lo consume y lo extiende.**
>
> **Autorización.** El informe condiciona A.2 a autorización explícita (§ 3, § 6
> y § 8) porque cambia qué se considera «suite completa». Este prompt se entrega
> bajo esa autorización: al ejecutarlo se da por concedida **únicamente** la
> cuarentena documentada de `test_ui_tags.py`. No autoriza la Fase D ni tocar
> `src/foto/ui/app.py`. Si la autorización no se ha concedido, detén la ejecución
> antes de modificar nada.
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
| S1 | A.2: declarar `quarantine` en `pyproject.toml` y marcar los 43 items de `test_ui_tags.py` en `tests/conftest.py` | [x] 2026-12-09 |
| S2 | A.2: documentar en `AGENT.md` § Tests el gate rápido, la UI normal y el job separado con reintento | [x] 2026-12-09 |
| S3 | Verificación de recuentos, ejecución del job separado y reporte | Pendiente |

---

## 0. Misión

Estado medido del que se parte (informe § 1 y § 2; § 6 del prompt de A.1+A.3;
todo con `QT_QPA_PLATFORM=offscreen`):

| Operación | Coste / valor medido | Dónde ocurre hoy |
| --- | ---: | --- |
| Suite completa sin filtros | 46 s de pared; **1/2** corridas con exit 0 (**0/4** con `--durations`) | `uv run pytest` (§ 1) |
| `tests/test_ui_tags.py` aislado | 43 tests; **3/3** corridas en 139 en la auditoría (**3/5** en el informe preliminar) | `uv run pytest -q tests/test_ui_tags.py` (§ 1, § 2) |
| Volcado | `sendPostedEvents` → `QObjectWrapper::~QObjectWrapper` → `Shiboken::Object::destroy` en un hilo `QThread` | Informe preliminar § 2, E1–E10 |
| Gate rápido tras A.1+A.3 | 10/10 exit 0; mediana **19,27 s**, p95 **19,79 s** (umbrales 15 s / 18 s sin cumplir) | `uv run pytest -m "not ui"` (§ 6 del prompt anterior) |
| Reparto de tiers | 861 puros / 501 de UI / 1362 total | A.1 (§ 6 del prompt anterior) |
| Markers declarados | `ui`, `slow`, `guardrail` (este último declarado pero sin aplicar) | `pyproject.toml` + `tests/conftest.py` |

**Objetivo de este prompt:** dejar una cuarentena **temporal y visible** de los
43 tests de `tests/test_ui_tags.py`: se mantienen en el repositorio, se marcan
con un marker `quarantine`, se excluyen de la selección habitual mediante
`-m "not quarantine"` y se ejecutan en un **job separado con reintento**
documentado en `AGENT.md` § Tests. Sin eliminar ningún test, sin `skip`/`xfail`,
sin tocar los 62 módulos `test_*.py`, sin cambiar `addopts`, sin tocar
`src/foto/ui/app.py` y sin presentar el gate rápido como «suite completa». La
Fase D levanta la cuarentena.

**Cifras de partida para comparar:** las recogidas arriba y en § 1 del informe.
A.2 **no cambia duraciones**: el gate rápido sigue en ~19,27 s y el guardrail
terminológico en ~5,85 s (la mejora de ~5,5 s es la Fase B, fuera de alcance).
El protocolo de medición de § 4 pide 10 repeticiones secuenciales, mediana y
p95, nunca solo el mínimo. **Compara contra las cifras medidas, no contra las
estimaciones de la tabla de § 4.**

---

## 1. Lectura obligatoria antes de tocar código

1. `AGENT.md` — reglas no negociables: originales intactos, sin Qt en
   `core/`/`storage/`, sin `git commit`/`push` sin permiso, sin dependencias
   nuevas, identificadores en inglés, textos y docstrings en español. Leer
   también su § «Tests» (L311, donde se documentará la cuarentena) y § «Flujo de
   trabajo» (L325).
2. `README.md` — alcance, arquitectura y roadmap. No hay cambios de UI ni de
   comportamiento visible, así que `docs/diseno-ui.md` solo se consulta si hace
   falta contexto.
3. `prompts/auditoria-suite-tests.md` — §§ 0, 1, 2 (especialmente «Causa raíz
   1»), 3 («Fase A», A.2), 4, 5, 6 («Cuarentena de `test_ui_tags.py`»), 7 y 8.
   Es el contrato; **no lo edites**.
4. `prompts/ejecutar-auditoria-tests-fase-a.md` — §§ 0, 2 («Invariantes del
   contrato») y 6. Define los markers y los recuentos de los que parte este
   prompt; S4 (umbral de duración incumplido) queda abierta.
5. `prompts/segfault-tests-informe-preliminar.md` — § 0, § 1 y § 2 (E1–E10),
   § 5 (comprobaciones V1–V6) y § 7. Explica el `SIGSEGV` que justifica la
   cuarentena. **No se modifica** y sus arreglos (Fase D) quedan fuera de
   alcance.
6. Código real, localizando por **nombre de función** (las líneas son una foto
   y pueden desplazarse):
   - `tests/conftest.py`: `_SLOW_NODEID`, `_imports_pyside6` y
     `pytest_collection_modifyitems` (L25–60). El hook ya añade `ui` por AST y
     `slow` por nodeid exacto; aquí solo se extiende con el marker nuevo.
   - `pyproject.toml`: `[tool.pytest.ini_options]` (`testpaths`, `addopts = "-q"`
     y la lista `markers` de A.1).
   - `AGENT.md`: § «Tests» (L311–324) y § «Flujo de trabajo» (L325).
   - `tests/test_ui_tags.py`: 43 funciones `test_*` (~L220–L1001). **No se
     edita**: el marker se aplica desde el hook, como en A.1.
   - `src/foto/ui/app.py`: `MainWindow._wait_loader`,
     `_shutdown_background_work`, `_reload_filter` y `_cancel_filter` —
     **solo lectura**, para entender la carrera; no se modifica.
7. Tests de referencia: `tests/test_ui_tags.py`, `tests/conftest.py` y
   `tests/test_media_library_terminology.py` (nodeid marcado `slow`).

Antes de modificar nada, comprueba el estado del repositorio y la línea de
partida:

```sh
git status --short
git log --oneline -3
QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q -m "not ui"
QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q -m ui
uv run ruff check .
```

Esperado: árbol limpio tras `42ce47c`, **861** items en `not ui`, **501** en
`ui`, **1362** en total y `ruff` limpio. Si los recuentos o el estado difieren,
investiga y corrige la causa antes de seguir; **no ajustes los números
artificialmente**. No ejecutes `pytest -q` sin filtros como verificación: el
`SIGSEGV` conocido puede terminar en 139 y no es un gate.

---

## 2. API que debe quedar al terminar

```python
# tests/conftest.py — hook de A.1, extendido; sin dependencias nuevas
_QUARANTINE_PREFIX = "tests/test_ui_tags.py::"

def pytest_collection_modifyitems(config, items: list[pytest.Item]) -> None: ...
# Añade pytest.mark.quarantine a los items con ese prefijo de nodeid,
# además de los markers ui/slow que ya añadía A.1.

# pyproject.toml — bajo [tool.pytest.ini_options], conservando los existentes
markers = [
  "ui: …",          # sin cambiar
  "slow: …",        # sin cambiar
  "guardrail: …",   # sin cambiar; sigue sin aplicar
  "quarantine: tests aislados temporalmente por el SIGSEGV conocido; job separado con reintento",
]
```

**Invariantes del contrato:**

- El hook **no toca ninguno de los 62 ficheros `test_*.py`**: solo añade markers
  a los items ya recolectados. La detección AST de `ui` y el nodeid exacto de
  `slow` siguen **idénticos** a A.1 (`_imports_pyside6`, `_SLOW_NODEID`).
- `quarantine` se aplica **solo** a los items cuyo `item.nodeid` empieza
  exactamente por `tests/test_ui_tags.py::` (43 items). Nunca por subcadena,
  nombre parcial ni directorio. Los items llevan a la vez `ui` y `quarantine`:
  los markers se acumulan, no se sustituyen.
- En `pyproject.toml` se declaran los cuatro markers con descripción en
  español. `testpaths = ["tests"]` y `addopts = "-q"` permanecen **sin una sola
  coma de diferencia**; por tanto `uv run pytest` sin `-m` sigue recolectando
  los 1362 tests y **no** es el gate (puede volcar; está documentado en
  `AGENT.md`). No se añaden `filterwarnings`, plugins ni dependencias.
- No se usa `pytest.mark.skip`, `pytest.mark.xfail`, `--ignore` en `addopts` ni
  `-m` en `addopts`: la cuarentena es de procedimiento y selección explícita,
  no una ocultación. Los 43 tests siguen recolectados y ejecutables.
- La selección habitual pasa a ser
  `-m "not ui"` (gate rápido, 861) y `-m "ui and not quarantine"` (UI normal,
  458); el job separado usa `-m quarantine` (43). La unión de las tres es
  `861 + 458 + 43 = 1362`. `-m "not quarantine"` da 1319.

---

## 3. Tareas

### [x] S1 — A.2: declarar `quarantine` y marcar los 43 items (2026-12-09)

1. En `pyproject.toml`, bajo `[tool.pytest.ini_options]`, añade un cuarto
   elemento a la lista `markers` existente:

   ```toml
   "quarantine: tests aislados temporalmente por el SIGSEGV conocido; se ejecutan en un job separado con reintento",
   ```

   No cambies las descripciones de `ui`, `slow` ni `guardrail`, ni `testpaths`,
   ni `addopts = "-q"`. Sin dependencias nuevas.

2. En `tests/conftest.py`, define `_QUARANTINE_PREFIX =
   "tests/test_ui_tags.py::"` junto a `_SLOW_NODEID` y extiende
   `pytest_collection_modifyitems`: además de los markers actuales, aplica
   `item.add_marker(pytest.mark.quarantine)` cuando
   `item.nodeid.startswith(_QUARANTINE_PREFIX)`. Usa el prefijo literal del
   nodeid; no leas el código con `grep` ni añadas un segundo pase AST.

3. Verifica los markers y los recuentos **sin ejecutar la UI**:

   ```sh
   QT_QPA_PLATFORM=offscreen uv run pytest --markers
   QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q -m "not ui"
   QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q -m "ui and not quarantine"
   QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q -m quarantine
   QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q -m "not quarantine"
   ```

   Esperado: los cuatro markers aparecen sin `PytestUnknownMarkWarning`;
   **861**, **458**, **43**, **1319** y **1362** items respectivamente. Confirma
   además que los 43 nodeids de `-m quarantine` empiezan por
   `tests/test_ui_tags.py::` y que `-m slow` sigue seleccionando exactamente 1
   item. Si algo difiere, corrige el prefijo o la detección antes de seguir.

4. Ejecuta `uv run ruff check .` y deja `tests/conftest.py` y
   `pyproject.toml` limpios.

> Nota: no edites `tests/test_ui_tags.py`, no borres ni skipes ningún test, no
> cambies `addopts` para que `-m "not quarantine"` sea implícito y no
> parallices nada. `guardrail` sigue declarado pero sin aplicar (lo aplicará
> B.2).

### [x] S2 — A.2: documentar el gate y el job separado en `AGENT.md` (2026-12-09)

1. En `AGENT.md` § «Tests» (L311), añade viñetas que dejen explícito, sin
   modificar las existentes:

   - **Gate rápido:** `QT_QPA_PLATFORM=offscreen uv run pytest -m "not ui"` →
     861 tests puros. Es el comando que se ejecuta en cada cambio; **no** se
     presenta como «suite completa».
   - **UI habitual:**
     `QT_QPA_PLATFORM=offscreen uv run pytest -m "ui and not quarantine"` →
     458 tests. Los 1362 tests son la unión del gate rápido, esta selección y el
     job separado.
   - **Cuarentena temporal:** los 43 tests de `tests/test_ui_tags.py` están
     marcados `quarantine` a causa del `SIGSEGV` pendiente descrito en
     `prompts/segfault-tests-informe-preliminar.md`; se mantienen en el
     repositorio, no son `skip`/`xfail` y se elevan al cerrar la Fase D.
   - **Job separado con reintento:** hasta 5 intentos, registrando el código de
     salida de cada uno; un reintento verde no borra los volcados previos, y un
     código 139 es el fallo preexistente, no una regresión de A.2.

2. Documenta el job separado con este comando literal (autocontenido, sin
   scripts ni configuración de CI nuevos):

   ```sh
   ok=0
   for intento in 1 2 3 4 5; do
     QT_QPA_PLATFORM=offscreen PYTHONFAULTHANDLER=1 uv run pytest -q -m quarantine
     status=$?
     echo "intento $intento: exit=$status"
     if [ "$status" -eq 0 ]; then ok=1; break; fi
   done
   test "$ok" -eq 1
   ```

   Aclara que `test "$ok" -eq 1` es el resultado del job: si los 5 intentos
   fallan, el job falla y se reporta `FALLA`, sin maquillarlo. No crees
   `.github/workflows/`, `Makefile` ni scripts de reintento: el «job separado»
   es este par de comandos documentados, ejecutable por CI o a mano.

3. Añade una línea recordando que `uv run pytest` sin filtros recoge los 1362
   tests y puede terminar en 139 mientras la Fase D no se arregle; por eso no es
   el gate. No toques otros apartados de `AGENT.md` ni `README.md`.

> Nota: la cuarentena debe ser **visible**: no la llames «tests eliminados» ni
> «tests omitidos». Di siempre que están aislados temporalmente y que la Fase D
> los reincorpora.

### [ ] S3 — Verificación, job separado y reporte (pendiente)

1. Ejecuta desde la raíz del repo:

   ```sh
   git status --short
   git diff --stat
   QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q -m quarantine
   QT_QPA_PLATFORM=offscreen uv run pytest -m "not ui" -q
   QT_QPA_PLATFORM=offscreen uv run pytest -m "ui and not quarantine" -q
   uv run ruff check .
   ```

   El gate rápido ya se midió 10 veces en A.3 (10/10 exit 0, 19,27 s / 19,79 s):
   aquí basta una corrida para comprobar que no hay regresión; **no** vuelvas a
   negociar el umbral de § 5 (S4 sigue abierta). La UI habitual debe terminar en
   verde; si aparece un 139, regístralo como fallo preexistente de la Fase D,
   no lo atribuyas a A.2 y no lo ocultes.

2. Ejecuta el job separado de S2.2 una sola vez y anota **los 5 códigos de
   salida** (o los que lleguen antes del exit 0). Si termina en verde, registra
   en cuántos intentos; si ningún intento llega a exit 0, reporta `FALLA`, deja
   S3 sin cerrar y no cambies el comando ni añadas `skip`/`xfail` para forzar el
   verde. El `SIGSEGV` no se arregla aquí.

3. Opcionalmente, ejecuta `QT_QPA_PLATFORM=offscreen uv run pytest -q` una vez
   **solo como diagnóstico** para documentar el estado del sin filtros; nunca
   como gate ni como prueba de que A.2 funciona.

4. Rellena § 6 con: recuentos antes/después de cada selección, resultado del
   gate rápido y de la UI habitual, intentos y códigos del job separado,
   resultado del comando sin filtros si se ejecutó, y desviaciones. Los únicos
   ficheros modificados han de ser `pyproject.toml`, `tests/conftest.py`,
   `AGENT.md` y este prompt como registro de tareas. **No hagas commit ni
   push.**

> Nota: si una verificación falla, marca la tarea como no cerrada y corrígela
> antes de continuar; no reordenes ni borres tareas del resumen.

> Nota (2026-12-09): S3 queda **sin cerrar**. El gate rápido (861, exit 0, 19 s)
> y la UI habitual (458, exit 0, 24 s) pasan, y `ruff` está limpio, pero el job
> separado terminó en 139 en los 5 intentos (`FALLA`). No se cambia el comando,
> no se añaden `skip`/`xfail` y no se arregla el `SIGSEGV` (Fase D, fuera de
> alcance). Desviación de ejecución: en zsh `status` es variable de solo lectura,
> así que el bucle local usó `code` en lugar de `status`; el comando documentado
> en `AGENT.md` se conserva literal, como pide el enunciado.

---

## 4. Fuera del alcance de este prompt

- **Fase D** (arreglo del `SIGSEGV`): no se toca `src/foto/ui/app.py`
  (`_wait_loader`, `_shutdown_background_work`, `_reload_filter`,
  `_cancel_filter`); no se ejecutan las comprobaciones V1–V6 del informe
  preliminar ni se sustituye `isRunning()` por `wait()`.
- **Fase B** (B.1–B.3): el guardrail terminológico sigue costando ~5,85 s y los
  tres patrones inertes siguen sin reparar; `guardrail` se declara pero no se
  aplica. **Fase C** (C.1–C.3) tampoco se ejecuta.
- **S4 del prompt anterior**: el incumplimiento del umbral de duración
  (19,27 s / 19,79 s frente a 15 s / 18 s) queda abierto; A.2 no cambia tiempos
  y no renegotia § 5 del informe.
- Ninguno de los 62 ficheros `test_*.py` se edita: `test_ui_tags.py` se marca
  desde el hook, sin `skip`/`xfail`, sin borrar tests y sin `--ignore` global.
- Cambios de `addopts`, `testpaths`, `filterwarnings`, plugins, `pytest-xdist`,
  paralelización o cualquier dependencia nueva; creación de `.github/workflows`,
  `Makefile` o scripts de reintento.
- Cambios de esquema, migraciones v5–v10, ADRs, `README.md`, `AGENT.md` fuera
  de § Tests, `docs/diseno-ui.md`, ayuda integrada, tablas de comandos, teclas,
  textos visibles ni apariencia.
- Commits, pushes, cambios de configuración de git o escritura en los originales
  de la biblioteca del dueño.

---

## 5. Definición de done

- [x] `pyproject.toml` declara `ui`, `slow`, `guardrail` y `quarantine`;
        `testpaths` y `addopts = "-q"` intactos; `guardrail` sigue sin aplicar.
- [x] `tests/conftest.py` marca `quarantine` por prefijo de nodeid exacto sin
        tocar los módulos de tests; recuentos verificados: 861 / 458 / 43 /
        1319 / 1362, con los 43 nodeids de `test_ui_tags.py` y 1 solo `slow`.
- [x] `AGENT.md` § Tests documenta el gate rápido, la UI habitual, la
        cuarentena temporal y visible, el job separado con reintento y que
        `uv run pytest` sin filtros no es el gate.
- [x] Job separado ejecutado con todos los intentos y códigos registrados;
        resultado honesto (`FALLA`: 139 en 5 de 5), sin `skip`/`xfail`.
- [x] Gate rápido y UI habitual ejecutados sin regresión; `uv run ruff check .`
        limpio.
- [x] § 6 rellenado; sin commits ni pushes y sin ficheros nuevos en el repo
        aparte del propio prompt como registro de tareas.

> Nota (2026-12-09): los criterios de § 5 se cumplen tal como están redactados
> (el job se ejecutó y se reportó honestamente como `FALLA`), pero la tarea S3
> permanece **sin cerrar** porque ningún intento del job terminó en verde.

---

## 6. Reporte de ejecución (rellenar al terminar)

**Tests nuevos:** 0 (no se añaden tests: la cuarentena se verifica por
recuento de marcadores y por la ejecución del job separado). **Gate rápido:**
861 tests, exit 0, 19 s de pared (una corrida; sin regresión frente a la
mediana de 19,27 s de A.3). **UI habitual:** 458 tests, exit 0, 24 s de pared.
**Job separado:** FALLA (139 en los 5 de 5 intentos). **`uv run ruff check .`:**
limpio.

**Recuentos** (`--collect-only -q`, offscreen):

| Selección | Antes | Después | Veredicto |
| --- | ---: | ---: | --- |
| `-m "not ui"` | 861 | 861 | OK |
| `-m "ui and not quarantine"` | 501 | 458 | OK (43 items pasan a `quarantine`) |
| `-m quarantine` | 0 | 43 | OK; los 43 nodeids empiezan por `tests/test_ui_tags.py::` |
| `-m "not quarantine"` | 1362 | 1319 | OK |
| sin filtros | 1362 | 1362 | OK en recolección; no es el gate |

Los cuatro markers aparecen en `pytest --markers` sin avisos de marker
desconocido; `-m slow` sigue seleccionando 1 solo item. `861 + 458 + 43 = 1362`.

**Job separado** (`-m quarantine`, hasta 5 intentos, `PYTHONFAULTHANDLER=1`):
intento 1 → 139; intento 2 → 139; intento 3 → 139; intento 4 → 139;
intento 5 → 139. Resultado: `FALLA` (`test "$ok" -eq 1` devolvió 1). Las 5
corridas terminaron en 139 y la pila coincide con el informe preliminar:
`sendPostedEvents` → `QObjectWrapper::~QObjectWrapper` → destrucción de
Shiboken en un hilo `QThread`. Un reintento verde no anula los volcados
registrados; aquí no hubo ninguno verde.

**Desviaciones:** la registrada en la nota de S3 (en zsh `status` es de solo
lectura; el bucle local usó `code`, mientras `AGENT.md` conserva el comando
literal del enunciado). A.2 no cambia duraciones: la S4 del prompt anterior
sigue abierta (19,27 s / 19,79 s frente a 15 s / 18 s) y no se renegocia el
umbral de § 5. El comando sin filtros se ejecutó **solo como diagnóstico**:
1362 tests, exit 0, 45 s de pared en esta corrida (1 de 2 históricamente
terminaba en 139); no es el gate ni prueba del funcionamiento de A.2. Fase D
sigue fuera de alcance: no se tocó `src/foto/ui/app.py`. **Sin commits ni
pushes.**
