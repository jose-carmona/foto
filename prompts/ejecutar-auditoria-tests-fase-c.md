# Prompt — Ejecutar Fase C (C.1 + C.2 + C.3): podar duplicación de atajos, unificar duplicados y sustituir la espera fija por un handshake

> Prompt autocontenido y ejecutable por un agente. Cubre **solo** las tareas
> **C.1, C.2 y C.3** del informe [`auditoria-suite-tests.md`](auditoria-suite-tests.md)
> (§§ 0, 1 «Desglose», 2, 3 «Fase C», 4 —especialmente H2—, 5, 6, 7 y 8).
> Parte de que **A.1 + A.3** están ejecutados en
> [`ejecutar-auditoria-tests-fase-a.md`](ejecutar-auditoria-tests-fase-a.md)
> (commit `42ce47c`), **A.2** en
> [`ejecutar-auditoria-tests-fase-a-2.md`](ejecutar-auditoria-tests-fase-a-2.md)
> (commit `116ee36`), **B.1 + B.2** en
> [`ejecutar-auditoria-tests-fase-b.md`](ejecutar-auditoria-tests-fase-b.md)
> (commit `b086d75`) y la **Fase D** en
> [`ejecutar-segv-arreglo-wait.md`](ejecutar-segv-arreglo-wait.md) (commits
> `1a643f7` y `64e0892`): el `SIGSEGV` está resuelto con `wait()` en
> `MainWindow._wait_loader` y `_shutdown_background_work`, la cuarentena de
> `tests/test_ui_tags.py` está levantada, ya no hay marker `quarantine` ni job
> separado, y `AGENT.md` § Tests describe la suite completa como gate (6/6 en
> la verificación de la Fase D). El reparto medido es **862 tests puros / 505
> de UI / 1367 en total**, el gate rápido dio **10/10 exit 0** con mediana
> **13,82 s** y p95 **14,35 s** (§ 6 del prompt de la Fase D), y el guardrail
> terminológico cuesta **0,38 s** (§ 6 del prompt de B). Las decisiones del § 6
> del informe están cerradas —sin dependencias nuevas, sin paralelización— y
> los artefactos de medición de § 9 pueden haber desaparecido: todas las cifras
> necesarias están reproducidas en § 0 de este prompt y en §§ 1, 2 y 6 del
> informe y de los prompts anteriores. **No reescribas ese contrato: este
> prompt lo consume y lo extiende.**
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
| S1 | C.1: tabla de atajos intacta + un humo por contexto en `test_ui_documented_features.py` | [x] 2026-12-12 |
| S2 | C.2: revisión caso por caso de los cuatro pares de duplicados; conservar los tres `test_full_chain_from_v6` | [x] 2026-12-12 |
| S3 | C.3: handshake con `Event` en `test_activity_stops_on_cancel_and_shutdown` | [x] 2026-12-12 |
| S4 | Verificación, mediciones (3 + 10 + 10 repeticiones) y reporte | [x] 2026-12-12 |

---

## 0. Misión

Estado medido del que se parte (informe § 1 y §§ 6 de los prompts anteriores;
recontado en este árbol con `QT_QPA_PLATFORM=offscreen`, commit `64e0892`,
árbol limpio):

| Operación | Coste / valor medido | Dónde ocurre hoy |
| --- | ---: | --- |
| `test_documented_shortcuts_have_real_behavior` | **66** casos parametrizados dentro de 77 tests del módulo | `tests/test_ui_documented_features.py` (~L1012–L1031) |
| Contextos de esos casos | grid 27 / viewer 23 / window 9 / prompt 6 / panel 1 | `SHORTCUTS` (~L1009), grupos en ~L741–L1007 |
| Tabla pura de atajos | **242** tests / 0,33 s — no se toca | `tests/test_keybindings.py` |
| Inventario de despacho en widget/ventana | **63** tests — no se toca | `tests/test_ui_key_inventory.py` |
| Cuatro pares candidatos a duplicado | 8 funciones en 7 ficheros; revisar caso por caso (§ 3, S2) | `test_ui_documented_features.py`, `test_ui_interaction.py`, `test_cli.py`, `test_apple_library.py`, `test_media_library_resolution.py`, `test_metadata_resolution.py`, `test_config_resolution.py` |
| Espera fija del worker simulado | **2,05 s** (`compuerta.wait(2.0)`) | `tests/test_ui_progressive.py::test_activity_stops_on_cancel_and_shutdown` (~L1443) |
| Suite completa | 1367 tests (862 puros / 505 UI); 6/6 exit 0 en la Fase D | `AGENT.md` § Tests (L329–L335) |
| Gate rápido | 10/10 exit 0; mediana 13,82 s, p95 14,35 s | § 6 del prompt de la Fase D |
| Guardrail terminológico | 0,38 s; `guardrail` selecciona 1 item | § 6 del prompt de B |

**Objetivo de este prompt:** reducir la duplicación entre capas y eliminar la
espera fija de 2 s **sin quitar ninguna tecla, ningún comando, ningún texto ni
ninguna aserción de comportamiento**: la tabla `SHORTCUTS` sigue completa y el
test de cobertura documento↔tabla sigue vigilándola; solo se ejecuta un
representante por contexto en la capa de UI; los duplicados se unifican solo
cuando la lectura del código confirma que no ejercitan contextos distintos; y el
worker simulado pasa a sincronizarse con `Event`. El informe estimaba
1360 → ~1290 tests y −1 a −2 s; con el recuento real de 1367 y 66 casos
parametrizados, lo esperable es **~1300 tests** (5 representantes en lugar de
66: −61, más los duplicados que resulten reales) y **~2 s menos** en la suite.
**No fuerces esos números:** mide y reporta el recuento real. No se toca `src/`
ni la configuración de pytest: la Fase D ya está cerrada y la suite completa
es el gate (§ 5, criterio 2).

**Cifras de partida para comparar:** 2,05 s del test con espera fija, 13,82 s /
14,35 s del gate rápido y 1367 tests. El protocolo de § 4 del informe pide
**3 repeticiones** para el test de la espera (varianza baja), **10 repeticiones
secuenciales** para el gate rápido y **10 para la suite completa** (criterios 1
y 2 de § 5), siempre con mediana y p95 en los gate, nunca solo el mínimo.
**Compara contra las cifras medidas, no contra las estimaciones del informe.**

---

## 1. Lectura obligatoria antes de tocar código

1. `AGENT.md` — reglas no negociables: originales intactos, sin Qt en
   `core/`/`storage/`, sin `git commit`/`push` sin permiso, sin dependencias
   nuevas, identificadores en inglés, textos y docstrings en español. Leer
   también su § «Tests» (L311–L335: gate de 862, UI de 505, suite de 1367 sin
   cuarentena) y § «Flujo de trabajo» (L337).
2. `README.md` — alcance, arquitectura y roadmap. Como C.1 toca atajos
   documentados, consultar también `docs/diseno-ui.md` y
   `src/foto/resources/ayuda.md`: son la fuente del vocabulario que los tests
   de contrato comprueban. **No se editan.**
3. `prompts/auditoria-suite-tests.md` — §§ 0, 1 («Desglose / evidencia
   principal»), 2, 3 («Fase C», C.1–C.3), 4 (H2), 5, 6, 7 y 8. Es el contrato;
   **no lo edites**.
4. Prompts de ejecución anteriores, solo como registro: A.1+A.3 (§ 6: reloj
   fijo y recuentos), A.2 (§ 6: cuarentena, ya levantada por `64e0892`), B
   (§ 6: terminológico a 0,38 s y S4 cerrada) y Fase D (§ 6: `wait()`, series
   de 15 y levante de la cuarentena). Ninguno se reescribe.
5. `docs/adr/0011-arranque-progresivo.md` — arranque progresivo y worker de
   carga (contexto de C.3). `docs/adr/0001-configuracion.md` — resolución de
   configuración, bibliotecas y metadatos (contexto de C.2). No se modifican;
   cualquier extensión del contrato se documenta en docstrings del código.
6. Código real, localizando por **nombre de función** (las líneas son una foto
   y pueden desplazarse):
   - `tests/test_ui_documented_features.py`: `test_documented_commands_exist_in_command_table`
     (~L262), `test_command_table_matches_the_documented_vocabulary` (~L272),
     `test_every_command_appears_in_the_integrated_help` (~L282),
     `test_unknown_command_shows_an_error_without_raising` (~L345), las cuatro
     tuplas `GLOBAL_SHORTCUTS`/`GRID_SHORTCUTS`/`VIEWER_SHORTCUTS`/`PROMPT_SHORTCUTS`
     (~L741, ~L791, ~L860, ~L959), `SHORTCUTS` (~L1009), el parametrize y
     `test_documented_shortcuts_have_real_behavior` (~L1012–L1031) y
     `test_documented_keys_are_covered_by_the_behavior_table` (~L1041).
   - `tests/test_keybindings.py` y `tests/test_ui_key_inventory.py`: **solo
     lectura**; son las otras dos capas que ya cubren la misma mecánica.
   - Duplicados de C.2: `tests/test_ui_interaction.py::test_unknown_command_shows_an_error_without_raising`
     (~L331), `tests/test_cli.py::test_cli_rejects_the_retired_library_flag`
     (~L34), `tests/test_apple_library.py::test_cli_rejects_the_retired_library_flag`
     (~L218), `tests/test_media_library_resolution.py::test_invalid_config_propagates_config_error`
     (~L280), `tests/test_metadata_resolution.py::test_invalid_config_propagates_config_error`
     (~L140) y `test_option_supports_home_expansion` (~L129),
     `tests/test_config_resolution.py::test_option_supports_home_expansion`
     (~L53). Los tres `test_full_chain_from_v6` de
     `tests/test_catalog_v8.py` (~L330), `test_catalog_v9.py` (~L370) y
     `test_catalog_v10.py` (~L334): **solo lectura, se conservan**.
   - `tests/test_ui_progressive.py`: `test_activity_stops_on_cancel_and_shutdown`
     (~L1433), el worker `bloqueada` (~L1442–L1444), `compuerta.wait(2.0)`
     (~L1443), el bloque `finally` (~L1468–L1471) y, como referencia de
     sincronización, `_bombear` y `test_quit_mid_load_cancels_the_worker_about_to_quit`.
   - `src/foto/ui/app.py`: `MainWindow._shutdown_background_work` (~L842) y
     `MainWindow._wait_loader` (~L1001): **solo lectura**; la Fase D los dejó
     cerrados con `wait()`. No se tocan.
   - `tests/conftest.py` y `pyproject.toml`: **solo lectura**; los markers son
     `ui`/`slow`/`guardrail`, sin `quarantine`.
7. Tests de referencia: los siete ficheros de C.2, `tests/test_ui_progressive.py`,
   `tests/test_ui_loader_wait.py` (tests de `wait()` de la Fase D) y los dos
   tests de contrato de `tests/test_ui_documented_features.py` (~L262 y ~L272).

Antes de modificar nada, comprueba el estado y captura la línea base:

```sh
git status --short
git log --oneline -3
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -o addopts= --collect-only -q | tail -1
QT_QPA_PLATFORM=offscreen uv run pytest --durations=2 -q \
  tests/test_ui_progressive.py::test_activity_stops_on_cancel_and_shutdown
uv run ruff check .
```

Esperado: árbol limpio en `64e0892`, **1367** tests recolectados, `ruff`
limpio y el test de la espera en **~2 s**. Si los recuentos o el tiempo
difieren, investiga y corrige la causa antes de seguir; **no ajustes los
números artificialmente**. El `SIGSEGV` ya está arreglado, así que la suite
completa sí puede usarse como verificación; aun así, no la paralelices: el
reparto de tiempos entre hilos es parte de lo que se mide.

---

## 2. API que debe quedar al terminar

```python
# tests/test_ui_documented_features.py — módulo de UI, marker `ui` por AST
SHORTCUTS: tuple[Shortcut, ...]       # intacto: las 66 entradas siguen ahí
SHORTCUT_SMOKE: tuple[Shortcut, ...]  # 5 entradas, una por contexto observado

@pytest.mark.parametrize(("spec",), [(spec,) for spec in SHORTCUT_SMOKE], ids=...)
def test_documented_shortcuts_have_real_behavior(qapp, spec) -> None: ...

# tests/test_ui_progressive.py — solo el cuerpo del test cambia
def test_activity_stops_on_cancel_and_shutdown(qapp, tmp_path, monkeypatch) -> None: ...
# worker simulado: entrado.set() → liberar.wait(timeout) → MediaLibraryLoadCancelled
```

**Invariantes del contrato:**

- **No hay API nueva en la aplicación.** `src/foto/` no se edita. C.1 y C.3 son
  cambios de tests; C.2 puede mover o parametrizar tests, nunca código de
  producción.
- `SHORTCUTS` y las cuatro tuplas que lo componen quedan **byte a byte
  iguales**: ninguna tecla, contexto, `setup`, `verify` ni `repeticiones` se
  elimina. `test_documented_keys_are_covered_by_the_behavior_table` sigue
  comprobando la tabla completa y `test_documented_commands_exist_in_command_table`
  y `test_command_table_matches_the_documented_vocabulary` siguen intactos: son
  el contrato documento↔código. La poda es solo del número de casos
  **ejecutados** en la capa de UI.
- `SHORTCUT_SMOKE` contiene exactamente un representante por contexto presente
  en la tabla (`grid`, `viewer`, `window`, `prompt`, `panel`). Cada
  representante debe tener `setup` y `verify` no triviales y ejercitar el
  despacho real de tecla en su contexto; no elegir el caso más barato solo por
  ser rápido. Los `ids` del parametrize siguen siendo estables y legibles.
- En C.2, la regla es **conservar cobertura, no borrar functions por nombre**.
  Antes de unificar, escribe en el reporte (§ 6) un mapa por par con: función
  llamada, entrada, aserción y veredicto (`duplicado` / `contexto distinto`).
  Si las dos funciones ejercitan resolvers o vías de entrada distintos, no
  elimines nada: **o bien** déjalas con una nota que explique por qué no son
  duplicados, **o bien** unifícalas en un único test parametrizado que mantenga
  **ambas** llamadas y **ambas** aserciones. Los tres `test_full_chain_from_v6`
  se conservan: comprueban versiones destino distintas (v8, v9, v10).
- En C.3 no hay `sleep` ni espera fija: el worker señala `entrado` en cuanto
  entra y espera en `liberar` con un timeout finito; el test espera `entrado`
  con timeout, comprueba que la actividad está activa, libera al worker y
  entonces llama a `_shutdown_background_work`. La aserción de idempotencia
  (segundo apagado sin nuevas transiciones) y el `finally` que libera y cierra
  la ventana se conservan. Si el worker nunca entra, el test falla con mensaje
  claro y no cuelga.
- No se añaden `skip`/`xfail`, `--ignore`, `filterwarnings`, markers nuevos ni
  dependencias. `pyproject.toml` y `tests/conftest.py` no se editan.

---

## 3. Tareas

### [x] S1 — C.1: un contrato puro + un humo por contexto (2026-12-12)

1. Con la línea base ya capturada, define `SHORTCUT_SMOKE` junto a
   `SHORTCUTS` (~L1009): un representante por contexto (`grid`, `viewer`,
   `window`, `prompt`, `panel`). Selección sugerida: casos con `setup` propio
   (p. ej. un `grid` con `setup=_setup_grid_last`, un `viewer` con
   `_setup_viewer_on_second`, un `window` con `_setup_zoomed_viewer` o el de
   búsqueda, un `prompt` con `_setup_prompt_history`/texto y el único
   `panel`). **No toques las tuplas de origen.**
2. Cambia el `@pytest.mark.parametrize` de
   `test_documented_shortcuts_have_real_behavior` (~L1012) para iterar sobre
   `SHORTCUT_SMOKE` en lugar de `SHORTCUTS`. El cuerpo del test (composición de
   tecla, `setup`, `repeticiones`, `verify` y el `pytest.fail` con contexto)
   queda idéntico.
3. Comprueba, **antes de dar por buena la poda**, que el conjunto de teclas de
   `SHORTCUTS` no ha cambiado: con un script temporal fuera del repositorio,
   compara las teclas y contextos recogidos del fichero actual contra los del
   `git show HEAD:tests/test_ui_documented_features.py` (o contra la lista
   impresa en § 0: grid 27 / viewer 23 / window 9 / prompt 6 / panel 1).
   Adjunta el resultado a § 6. **No añadas el script al repo.**
4. Verifica:

   ```sh
   QT_QPA_PLATFORM=offscreen uv run pytest -q tests/test_ui_documented_features.py \
     tests/test_keybindings.py tests/test_ui_key_inventory.py
   QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -o addopts= --collect-only -q \
     tests/test_ui_documented_features.py | tail -1
   uv run ruff check .
   ```

   Expectativa: los tests de contrato y de cobertura siguen en verde, los 242
   casos de `test_keybindings.py` y los 63 de `test_ui_key_inventory.py`
   siguen ahí, y el módulo documentado pasa de 77 a **16** tests (11 no
   parametrizados + 5 humos). El total de la suite baja en 61.

> Nota: no elimines entradas de `SHORTCUTS` para «que cuadren» los recuentos;
> el objetivo es dejar de repetir la misma tecla en tres capas, no perder la
> tabla. No modifiques `docs/diseno-ui.md` ni `src/foto/resources/ayuda.md`.

### [x] S2 — C.2: consolidar duplicados, caso por caso (2026-12-12)

1. Para cada uno de los cuatro pares, lee **los dos cuerpos** y rellena en § 6
   el mapa de decisión (función llamada, entrada, aserción, veredicto). El
   enunciado del informe los llama «duplicados exactos», pero el código real
   puede contener contextos distintos; la mitigación de § 7 del informe exige
   verificarlo uno por uno.
   - `test_unknown_command_shows_an_error_without_raising`:
     `test_ui_documented_features.py` (~L345) llama a `_run_command("inventado")`
     directamente; `test_ui_interaction.py` (~L331) envía `:` + texto + Enter
     mediante eventos de teclado. **No son la misma vía**: si unificas,
     parametriza sobre las dos entradas conservando las cuatro aserciones
     (`error_text` y el mensaje con el comando) y hazlo en el módulo que aporte
     el contexto más específico (`test_ui_interaction.py`). Si decides
     conservar ambos, documenta por qué.
   - `test_cli_rejects_the_retired_library_flag`: `test_cli.py` (~L34) y
     `test_apple_library.py` (~L218) comprueban lo mismo
     (`SystemExit` con código 2 y `"unrecognized arguments"`) con distinto
     valor de ruta, irrelevante para el rechazo. Conserva **uno** en
     `test_cli.py` (contrato genérico de CLI) y retira el de
     `test_apple_library.py`, verificando con `ruff` que no queden imports
     huérfanos.
   - `test_invalid_config_propagates_config_error`:
     `test_media_library_resolution.py` (~L280) llama a
     `resolve_media_libraries`; `test_metadata_resolution.py` (~L140) llama a
     `resolve_metadata_dir`. **Resolvers distintos**: no los borres sin más;
     unifícalos en un test parametrizado que mantenga las dos llamadas y el
     `ConfigError` con `"más nueva"`, o déjalos y justifica la decisión.
   - `test_option_supports_home_expansion`: `test_config_resolution.py`
     (~L53, `resolve_config_path`) y `test_metadata_resolution.py` (~L129,
     `resolve_metadata_dir`). Igual cautela: conserva las dos expansiones o
     parametrízalas juntas.
2. Tras decidir, ejecuta los siete módulos implicados y `ruff`:

   ```sh
   QT_QPA_PLATFORM=offscreen uv run pytest -q \
     tests/test_ui_documented_features.py tests/test_ui_interaction.py \
     tests/test_cli.py tests/test_apple_library.py \
     tests/test_media_library_resolution.py tests/test_metadata_resolution.py \
     tests/test_config_resolution.py
   QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -o addopts= --collect-only -q \
     tests/test_catalog_v8.py tests/test_catalog_v9.py tests/test_catalog_v10.py \
     -k test_full_chain_from_v6
   uv run ruff check .
   ```

   Expectativa: todo en verde, **3** casos de `test_full_chain_from_v6`
   todavía recolectados, cero imports sin usar y ninguna aserción perdida. El
   recuento total baja solo por los duplicados confirmados como tales.

> Nota: no toques los tests de migración v6–v10, no uses `skip`/`xfail` y no
> renombres tests para que «parezcan» únicos. Si un par resulta no ser
> duplicado, déjalo y escribe el motivo: eso también cumple la tarea.

### [x] S3 — C.3: sustituir la espera de 2 s por un handshake (2026-12-12)

> Nota (2026-12-12): se añade un tercer `Event` (`terminado`) para esperar la
> salida del worker sin `sleep` antes del apagado; los dos previstos (`entrado`
> y `liberar`) siguen siendo la sincronización. La diana `< 0,3 s` no se alcanza
> en la corrida aislada (0,52/0,52/0,53 s): instrumentando la ruta, 0,49 s son
> la inicialización única de fuentes de Qt al construir el primer widget
> (`qt.qpa.fonts: Populating font family aliases took 183 ms`); el handshake
> completo tarda ~2 ms y dentro del módulo el test ni entra en el top 5
> (< 0,10 s). No se toca la fixture ni la configuración para «maquillar» la
> cifra; la espera fija de 2 s sí ha desaparecido.

1. En `tests/test_ui_progressive.py`,
   `test_activity_stops_on_cancel_and_shutdown` (~L1433): sustituye
   `compuerta = threading.Event()` por dos eventos, `entrado` y `liberar`.
   El worker simulado `bloqueada` (~L1442) hace
   `entrado.set()` y después `liberar.wait(timeout)` antes de lanzar
   `MediaLibraryLoadCancelled`. Usa un timeout finito (p. ej. 5 s) también en
   la espera del test, para que un worker que no arranca falle con mensaje
   claro en lugar de colgar.
2. Tras construir la ventana, espera `entrado`, comprueba que está señalado y
   llama a `qapp.processEvents()`; solo entonces `assert window.activity.active
   == frozenset({"catalog"})` y guarda `inicial = window.activity.transition_count`.
   Libera al worker (`liberar.set()`), deja que el hilo termine y entonces
   ejecuta el apagado. **Orden importante:** `_shutdown_background_work`
   (Fase D) llama a `wait(10_000)`, así que liberar antes evita bloquear 10 s.
3. Conserva sin cambios las dos llamadas a `_shutdown_background_work`, las
   aserciones de actividad vacía y `transition_count == inicial + 1` (la
   segunda es la idempotencia) y el bloque `finally` —ahora con
   `liberar.set()`— que cierra la ventana y bombea eventos. No emitas
   `aboutToQuit`: el comentario de ~L1451 explica por qué, sigue vigente.
4. Verifica con `--durations=2` y comprueba que no hay espera fija:
   ```sh
   QT_QPA_PLATFORM=offscreen uv run pytest --durations=2 -q \
     tests/test_ui_progressive.py::test_activity_stops_on_cancel_and_shutdown
   QT_QPA_PLATFORM=offscreen uv run pytest -q tests/test_ui_progressive.py
   uv run ruff check .
   ```
   Expectativa (H2 y criterio de § 3 «Fase C»): el test baja de **2,05 s a
   < 0,3 s** y el módulo completo sigue en verde, incluidos los tests de
   arranque que usan `_bombear`. Si el tiempo no baja, busca otra espera fija
   en la ruta; **no pongas `skip`/`xfail` ni reduzcas aserciones**.

> Nota: no muevas el handshake a `src/`, no añadas `time.sleep` y no sustituyas
> `wait()` de la Fase D por una señal: el arreglo del `SIGSEGV` no se renegocia.
> El `timeout` del `Event` es un seguro de fallo del test, no la sincronización.

### [x] S4 — Verificación, bench `not ui` / suite completa y reporte (2026-12-12)

1. Ejecuta desde la raíz, sin paralelizar:

   ```sh
   git status --short
   git diff --stat
   QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -o addopts= --collect-only -q | tail -1
   QT_QPA_PLATFORM=offscreen uv run pytest --durations=2 -q \
     tests/test_ui_progressive.py::test_activity_stops_on_cancel_and_shutdown
   uv run ruff check .
   ```

   Esperado: recuento ~1300 (el real, documentado), `ruff` limpio (*All checks
   passed!*). Los ficheros modificados han de ser solo los de C.1, C.2 y C.3,
   más este prompt.
2. Mide el test del handshake **3 repeticiones** con `--durations=2` (§ 4 del
   informe: baja varianza) y reporta problema y veredicto frente a 2,05 s
   (diana < 0,3 s).
3. Mide el gate rápido **10 repeticiones secuenciales** y la suite completa
   **10 repeticiones secuenciales**, con marcas de tiempo de Python (no
   `EPOCHREALTIME`, que falta en este `zsh`), reportando mediana y p95:

   ```sh
   for i in $(seq 1 10); do
     QT_QPA_PLATFORM=offscreen uv run pytest -m "not ui" -q
     echo "gate $i: exit=$?"
   done
   for i in $(seq 1 10); do
     QT_QPA_PLATFORM=offscreen uv run pytest -q
     echo "suite $i: exit=$?"
   done
   ```

   Criterios de § 5: gate **10/10 exit 0**, mediana ≤ 15 s y p95 ≤ 18 s;
   suite completa **10/10 exit 0** (ahora que la Fase D está autorizada y
   ejecutada; referencia previa 6/6 en `AGENT.md`). Compara contra 13,82 s /
   14,35 s del gate y 1367 tests de partida. **No renegocies § 5 ni reintroduzcas
   la cuarentena**: un 139 sería una regresión de la Fase D, repórtala con la
   pila y marca la tarea como no cerrada.
4. No repetir lo ya cerrado: 20/20 del test de exportación determinista (A.3),
   equivalencia del prototipo C y self-check de patrones (B), series de 15 de
   cuarentena (Fase D). No ejecutar `--durations` sobre la suite completa.
5. Rellena § 6 con: mapa de decisiones de C.2, tabla de teclas antes/después,
   cifras del handshake, gate y suite, recuentos y desviaciones. **No hagas
   commit ni push.**

> Nota: si una verificación falla, marca la tarea como no cerrada y corrígela
> antes de continuar; no reordenes ni borres tareas del resumen. No añadas
> `pytest-xdist`, no paralelices y no cambies `addopts`.

---

## 4. Fuera del alcance de este prompt

- **Fases A, B y D**: no reedites `pyproject.toml`, `tests/conftest.py`,
  `src/foto/storage/catalog.py`, `tests/test_transfer_export.py`,
  `tests/test_media_library_terminology.py`, `src/foto/ui/app.py` ni
  `tests/test_ui_loader_wait.py`. El marker `guardrail`, el reloj inyectable,
  la optimización terminológica y los `wait()` de la Fase D se consumen, no se
  reescriben.
- **Cuarentena**: no reintroduzcas el marker `quarantine`, el job separado ni
  los reintentos; `AGENT.md` § Tests ya los da por cerrados.
- No se elimina ninguna tecla documentada, ningún comando `:`, ningún test de
  comportamiento ni ningún test de migración v6–v10; no se añaden
  `skip`/`xfail`, `--ignore` ni `filterwarnings`.
- Cambios de ADRs, `README.md`, `AGENT.md`, `docs/diseno-ui.md`, ayuda
  integrada, textos visibles ni apariencia.
- Dependencias nuevas, `pytest-xdist`, paralelización, commits, pushes,
  cambios de configuración de git o escritura en los originales de la
  biblioteca del dueño.

---

## 5. Definición de done

- [ ] `SHORTCUTS` intacto (66 entradas; grid 27 / viewer 23 / window 9 /
      prompt 6 / panel 1) y `SHORTCUT_SMOKE` con un representante por contexto;
      los tests de contrato y de cobertura siguen en verde; verificación
      externa de que no se perdió ninguna tecla.
- [ ] Los cuatro pares de C.2 revisados caso por caso con su veredicto en § 6;
      cobertura conservada; los tres `test_full_chain_from_v6` siguen
      recolectados; sin imports huérfanos.
- [ ] `test_activity_stops_on_cancel_and_shutdown` sin espera fija, con
      handshake por `Event`, idempotencia intacta y problema < 0,3 s en 3
      corridas contra 2,05 s de partida.
- [ ] Gate rápido medido 10 veces: 10/10 exit 0, mediana ≤ 15 s y p95 ≤ 18 s.
- [ ] Suite completa medida 10 veces: 10/10 exit 0, sin 139; recuento real
      documentado (esperable ~1300).
- [ ] `uv run pytest` + `uv run ruff check .` completos y limpios; sin commits
      ni pushes y sin ficheros nuevos en el repo aparte de este prompt.

---

## 6. Reporte de ejecución (rellenar al terminar)

**Tests nuevos:** 0 en el sentido estricto; se reestructuran casos ya
existentes. C.1: `SHORTCUT_SMOKE` (5 entradas, una por contexto) sustituye los
66 casos parametrizados de `test_documented_shortcuts_have_real_behavior` en
`tests/test_ui_documented_features.py`. C.2: el test de comando desconocido se
unifica en `tests/test_ui_interaction.py` como 2 casos parametrizados (llamada
directa y prompt con eventos de teclado), conservando las cuatro aserciones;
se retira el duplicado de `test_cli_rejects_the_retired_library_flag` de
`tests/test_apple_library.py` y se conserva el de `tests/test_cli.py`; los dos
pares de resolvers se conservan con justificación. C.3: sin tests nuevos, solo
el cuerpo del test existente.
**Recolección total:** 1305 tests (861 puros / 444 de UI).
**`uv run ruff check .`:** limpio (*All checks passed!*), sin imports huérfanos.

**Mapa de decisiones de C.2** (una fila por par):

| Test | Módulos | Función/vía ejercitada | Veredicto | Acción |
| --- | --- | --- | --- | --- |
| `test_unknown_command_shows_an_error_without_raising` | `test_ui_documented_features.py`, `test_ui_interaction.py` | `_run_command("inventado")` directo / `:` + `cataclismo` + Enter por eventos | contextos distintos (dos vías de entrada) | Unificado en `test_ui_interaction.py` con parametrize sobre las dos vías; se conservan el nombre de cada comando y sus dos aserciones (`error_text` y mensaje). El módulo documentado pierde 1 caso y el de interacción gana 1: recuento neto 0, cobertura íntegra. |
| `test_cli_rejects_the_retired_library_flag` | `test_cli.py`, `test_apple_library.py` | `main(["--library", …])` con distinta ruta, irrelevante para el rechazo | duplicado exacto | Conservado en `test_cli.py` (contrato genérico de CLI); retirado de `test_apple_library.py`. `ruff` confirma que `main`, `pytest`, `capsys`, `tmp_path` y `FIXTURE_PACKAGE` siguen usados. −1 test. |
| `test_invalid_config_propagates_config_error` | `test_media_library_resolution.py`, `test_metadata_resolution.py` | `resolve_media_libraries` (bibliotecas declaradas) / `resolve_metadata_dir` (metainformación) | contextos distintos | Conservados ambos con docstring que nombra el resolver. Son dos cadenas de resolución distintas (ADR 0008): unificarlas perdería la vía de bibliotecas o la de metadatos. |
| `test_option_supports_home_expansion` | `test_config_resolution.py`, `test_metadata_resolution.py` | `resolve_config_path(Path("~/…"))` / `resolve_metadata_dir(_single(…), Path("~/…"))` | contextos distintos | Conservados ambos con docstring que nombra el resolver: expansionan `~` en dos opciones (`--config` y `--metadata`) con resolutores y precedencias distintas. |

Los tres `test_full_chain_from_v6` de `test_catalog_v8/v9/v10.py` siguen
recolectados (3/12 con `-k`, 9 deseleados): comprueban v8, v9 y v10.
No se han añadido `skip`/`xfail`, `--ignore`, `filterwarnings` ni markers.

**Teclas:** 66 entradas antes y después; conteo por contexto grid 27 / viewer
23 / window 9 / prompt 6 / panel 1. Comparación con `git show HEAD:…` mediante
script externo (fuera del repo, borrado después): tabla byte a byte igual,
línea `SHORTCUTS` igual, 66 entradas con las mismas teclas y contextos en
ambas versiones. Los 242 casos de `test_keybindings.py` y los 63 de
`test_ui_key_inventory.py` no se tocan (321 tests en verde con los 16 del
módulo documentado).

**Cifras antes/después** (offscreen; mediana con p95 entre paréntesis en los
gate; 3 repeticiones en el handshake, 10 en gate y suite):

| Métrica | Antes | Después | Veredicto |
| --- | ---: | ---: | --- |
| Problema de `test_activity_stops_on_cancel_and_shutdown` | 2,60 s (medido en este árbol; 2,05 s en el informe) | 0,53 s (0,53 / 0,53 / 0,54; mediana 0,53) | Espera fija eliminada (−2,07 s); diana `< 0,3 s` no alcanzada en la corrida aislada por inicialización única de fuentes Qt, no por otra espera (nota de S3). Dentro del módulo < 0,10 s. |
| Módulo `test_ui_documented_features.py` | 77 tests | 15 tests (10 + 5 humos; 16 tras S1, antes de retirar el duplicado de comando) | OK: contrato y cobertura en verde |
| Gate rápido `-m "not ui"` (exit 0 / 10) | 10/10 | 10/10 | OK: sin fallos, mediana 13,78 s |
| Pared del gate rápido | 13,82 s (14,35 s) | 13,78 s (14,60 s) | OK: mediana ≤ 15 s y p95 ≤ 18 s |
| Suite completa (exit 0 / 10) | 6/6 (Fase D) | 10/10 (mediana 34,20 s, p95 50,85 s) | OK: sin 139; dos corridas lentas (51,86 s y 49,61 s) terminaron en 0 |
| Tests recolectados | 1367 | 1305 | −62: −61 de la poda de atajos y −1 del duplicado real de CLI |

**Desviaciones:** las registradas en las notas `[x]` de S1–S4. La principal es
la diana `< 0,3 s` del handshake en corrida aislada: se mide 0,53 s de mediana
frente a 2,60 s de partida; la instrumentación atribuye ~0,49 s a la primera
construcción de widget de Qt (`Populating font family aliases took 183 ms`) y
el handshake en sí a ~2 ms. Se prefiere reportar la cifra real antes que
modificar la fixture, la configuración de Qt o `src/`. Segunda desviación: se
añade `terminado` como tercer `Event` para esperar la salida del worker sin
`sleep`. El par de comando desconocido se unifica conservando dos casos, así
que no reduce el recuento; los dos pares de resolvers se conservan por ejercitar
rutas distintas. Gate y suite se midieron de forma secuencial con reloj
`time.monotonic()` de Python: gate 10/10 exit 0 (13,16–14,66 s), suite 10/10
exit 0 (33,56–51,86 s), sin `SIGSEGV` (139). **Sin commits ni pushes.**
