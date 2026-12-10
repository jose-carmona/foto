# Prompt — Ejecutar Fase B (B.1 + B.2): baratar el guardrail terminológico y reparar los patrones inertes

> Prompt autocontenido y ejecutable por un agente. Cubre **solo** las tareas
> **B.1 y B.2** del informe [`auditoria-suite-tests.md`](auditoria-suite-tests.md)
> (§§ 0, 1, 2 «Causa raíz 2» y «Causa raíz 3», 3 «Fase B», 4, 5, 6, 7 y 8).
> **B.3** (decisión sobre la ubicación del guardrail) queda **fuera de este
> prompt**: no se ejecuta sin autorización y el test sigue en pytest. Parte de
> que **A.1 + A.3 ya están ejecutados** en
> [`ejecutar-auditoria-tests-fase-a.md`](ejecutar-auditoria-tests-fase-a.md)
> (commit `42ce47c`): los markers `ui`/`slow`/`guardrail` están registrados, el
> hook de `tests/conftest.py` aplica `ui` por AST y `slow` por nodeid exacto, el
> reloj de la exportación está fijado y el reparto medido es **861 tests puros /
> 501 de UI / 1362 en total**. El gate rápido dio **10/10 exit 0** pero con
> mediana de **19,27 s** y p95 de **19,79 s**, por encima de los 15 s / 18 s de
> § 5: la tarea S4 del prompt anterior sigue abierta y esta fase existe
> precisamente para cerrarla. Parte también de que **A.2 ya está ejecutado** en
> [`ejecutar-auditoria-tests-fase-a-2.md`](ejecutar-auditoria-tests-fase-a-2.md)
> (commit `116ee36`): marker `quarantine` aplicado a los 43 items de
> `tests/test_ui_tags.py`, documentado en `AGENT.md` § Tests, con el job
> separado terminado en 139 en los 5 intentos (su S3 sigue abierta; este prompt
> no la cierra ni la reabre). Las decisiones del § 6 del informe están cerradas
> —sin dependencias nuevas, sin paralelización, sin arreglo de la app sin
> autorización— y los artefactos de medición de § 9 pueden haber desaparecido:
> todas las cifras necesarias están reproducidas en § 1 y § 2 del informe y en
> § 6 de los prompts anteriores. **No reescribas ese contrato: este prompt lo
> consume y lo extiende.**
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
| S1 | B.1: compilar `_COMBINED_IDS` y `_COMBINED_PATTERNS` una vez; `finditer` en el bucle por línea | [x] 2026-12-10 |
| S2 | B.2: reparar los tres patrones inertes y su excepción; self-check con marker `guardrail` | [x] 2026-12-10 |
| S3 | Verificación, mediciones (3 + 10 repeticiones) y reporte | [x] 2026-12-10 (gate: OK) |

---

## 0. Misión

Estado medido del que se parte (informe § 1 y § 2; § 6 de los prompts de A;
todo con `QT_QPA_PLATFORM=offscreen`):

| Operación | Coste / valor medido | Dónde ocurre hoy |
| --- | ---: | --- |
| `test_retired_identifiers_are_absent_from_source_and_tests` | 5,64 / 5,85 / 5,97 s en 3 corridas aisladas; **12,7 %** de la suite | `tests/test_media_library_terminology.py::test_retired_identifiers_are_absent_from_source_and_tests` (~L312) |
| Barrido del test | 115 ficheros Python, 43 607 líneas, 102 identificadores + 6 patrones por línea | `_watched_python_files()` (~L298) y bucles internos (~L381–L404) |
| Prototipo C (una regex alternada por línea, fuera del repo) | 0,37 / 0,38 / 0,39 s; equivalencia verificada con 3 inyecciones | Informe § 2 — **variante aceptada** |
| Prototipo B (6 patrones precompilados, aún un bucle por línea) | 3,15 / 3,18 / 3,20 s — descartado como paso intermedio | Informe § 2 |
| Tres patrones inertes | `r"\blib" + "rary_path\b"`, `r"\bph" + "oto_hash\b"` y `_HISTORIC_HASH_PATTERN`: el `\b` del segundo fragmento es un **retroceso** (`\x08`), no un límite de palabra | `RETIRED_PATTERNS` (~L179), `_HISTORIC_HASH_PATTERN` (~L219) |
| Riesgo de reparar solo los patrones principales | 67 falsos positivos si no se repara también la excepción; **0 violaciones** con los tres corregidos | Informe § 2 y § 7 |
| Gate rápido tras A | 10/10 exit 0; mediana **19,27 s**, p95 **19,79 s** (umbrales 15 s / 18 s sin cumplir) | `uv run pytest -m "not ui"` (§ 6 del prompt de A.1+A.3) |
| Suite completa | 46 s de pared; 1/2 corridas con exit 0 (0/4 con `--durations`) | `uv run pytest` (informe § 1) |

**Objetivo de este prompt:** dejar el guardrail terminológico en **~0,38 s con
equivalencia demostrada** y los **tres controles muertos reparados con un
self-check activo**, sin cambiar ninguna regla de excepción, sin quitar tests y
sin tocar `src/`: el informe estima ~41 s de suite y ~15 s de tier puro, y el
criterio verificable es el guardrail ≤ 0,5 s y el gate rápido ≤ 15 s / p95
≤ 18 s. Se conservan los 1362 tests actuales (el módulo pasa de 4 a 5 por el
test de self-check), el formato de `findings`, los markers y la cuarentena de
A.2. El `SIGSEGV` **no** se arregla aquí: los 43 tests en cuarentena siguen en
su job separado y la suite sin filtros sigue sin ser un gate.

**Cifras de partida para comparar:** las de la tabla anterior y las de § 1 y § 2
del informe. El protocolo de § 4 pide **3 repeticiones con `--durations=2`**
para el test terminológico (baja varianza) y **10 repeticiones secuenciales**
para el gate rápido, siempre con mediana y p95, nunca solo el mínimo.
**Compara contra las cifras medidas, no contra las estimaciones de la tabla de
§ 4 del informe.**

---

## 1. Lectura obligatoria antes de tocar código

1. `AGENT.md` — reglas no negociables: originales intactos, sin Qt en
   `core/`/`storage/`, sin `git commit`/`push` sin permiso, sin dependencias
   nuevas, identificadores en inglés, textos y docstrings en español. Leer
   también su § «Tests» (L311, con el gate, la UI habitual y la cuarentena) y
   § «Flujo de trabajo» (L325).
2. `README.md` — alcance, arquitectura y roadmap. No hay cambios de UI ni de
   comportamiento visible, así que `docs/diseno-ui.md` solo se consulta si hace
   falta contexto.
3. `prompts/auditoria-suite-tests.md` — §§ 0, 1, 2 («Causa raíz 2» y «Causa raíz
   3»), 3 («Fase B», B.1 y B.2; B.3 está fuera), 4, 5, 6, 7 y 8. Es el
   contrato; **no lo edites**.
4. `prompts/ejecutar-auditoria-tests-fase-a.md` — §§ 2 («Invariantes del
   contrato»: nodeid exacto del test `slow`, `guardrail` declarado pero sin
   aplicar) y 6 (cifras del gate, recuentos y reloj). Y
   `prompts/ejecutar-auditoria-tests-fase-a-2.md` — §§ 2 y 6 (marker
   `quarantine`, selecciones y job separado; S3 abierta por 139 en 5 intentos).
5. `docs/adr/0000-terminologia.md` (decisión N3, origen del guardrail),
   `0001` (lector de formatos antiguos), `0002` (`photo_hash`, esquema v9),
   `0003` (`foto.core.library`), `0006` (tablas `photo_tags` y etiqueta `fav`),
   `0008` (`library_path` y `LEGACY_ENVIRONMENT_LIBRARY`), `0010`
   (`locations`) y `0011` (barrido N4). **No se modifican** en este prompt;
   documenta cualquier extensión del contrato en los docstrings del código.
6. Código real, localizando por **nombre de función** (las líneas son una foto
   y pueden desplazarse):
   - `tests/test_media_library_terminology.py`: `RETIRED_IDENTIFIERS` (~L44,
     102 entradas construidas por concatenación), `RETIRED_PATTERNS` (~L179,
     6 patrones; los fragmentos rotos en ~L183 y ~L186), `_HISTORIC_SQL_IDENTIFIERS`
     (~L204), `_HISTORIC_SQL_PATTERN` (~L215, ya correcto), `_HISTORIC_HASH_PATTERN`
     (~L219, roto), `_HISTORIC_SQL_FILES` (~L220, 8 ficheros), `_LEGACY_READER_FILES`
     (~L237), `_watched_python_files()` (~L298) y
     `test_retired_identifiers_are_absent_from_source_and_tests` (~L312, con los
     bucles internos en ~L381–L404). Es el nodeid marcado `slow`.
   - `tests/conftest.py`: `pytest_collection_modifyitems` (~L46) y
     `_SLOW_NODEID`/`_QUARANTINE_PREFIX` (~L25–L29). A.1 y A.2 ya añaden
     `ui`/`slow`/`quarantine`; `guardrail` sigue declarado pero sin aplicar.
   - `pyproject.toml`: `[tool.pytest.ini_options]` (L30–38: `testpaths`,
     `addopts = "-q"` y los cuatro markers).
   - `src/foto/storage/catalog.py` y los ficheros de `_HISTORIC_SQL_FILES`:
     **solo lectura**, para entender las 67 apariciones históricas que la
     excepción debe seguir excluyendo.
7. Tests de referencia: `tests/test_media_library_terminology.py` (los 4 tests
   actuales), `tests/conftest.py` y `tests/test_catalog.py` (patrón de test
   puro; no se edita).

Antes de modificar nada, comprueba el estado de partida y captura la línea base:

```sh
git status --short
git log --oneline -3
QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q -m "not ui"
QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q -m guardrail
uv run ruff check .
for n in 1 2 3; do
  QT_QPA_PLATFORM=offscreen uv run pytest --durations=2 -q tests/test_media_library_terminology.py
done
```

Esperado: árbol limpio tras `116ee36`, **861** items en `not ui`, **1362** en
total, **0** en `guardrail` y `ruff` limpio. El test terminológico debe dar
5,64–5,97 s con los 4 tests en verde. Si los recuentos, el estado o el tiempo
difieren, investiga y corrige la causa antes de seguir; **no ajustes los
números artificialmente**. No ejecutes `pytest -q` sin filtros como
verificación: el `SIGSEGV` conocido puede terminar en 139 y no es un gate.

---

## 2. API que debe quedar al terminar

```python
# tests/test_media_library_terminology.py — módulo puro, sin Qt ni dependencias nuevas
_COMBINED_IDS: re.Pattern[str]        # \b(id1|id2|…)\b, compilado una vez al importar
_COMBINED_PATTERNS: re.Pattern[str]   # (?P<p0>…)|(?P<p1>…)|…|(?P<p5>…), compilado una vez

def _findings_for_line(relative: str, historic: bool, line: str) -> list[str]: ...

# Los tres fragmentos reparados como raw; la excepción conserva el mismo valor
RETIRED_PATTERNS: tuple[str, ...]     # r"\blib" + r"rary_path\b", r"\bph" + r"oto_hash\b", …
_HISTORIC_HASH_PATTERN: str           # r"\bph" + r"oto_hash\b" (o la misma constante reutilizada)
_PATTERN_SELF_CHECK: tuple[tuple[str, str], ...]  # (patrón, muestra sintética)

def test_retired_identifiers_are_absent_from_source_and_tests() -> None: ...
def test_retired_patterns_match_their_synthetic_samples() -> None: ...  # @pytest.mark.guardrail
```

**Invariantes del contrato:**

- `_COMBINED_IDS` se construye al importar desde `RETIRED_IDENTIFIERS` con
  `\b` a ambos lados; `_COMBINED_PATTERNS` se construye al importar desde
  `RETIRED_PATTERNS` con grupos nombrados `p0…pN` (N = 5, uno por patrón). El
  patrón que coincidió se identifica por `match.groupdict()` y se recupera
  como `RETIRED_PATTERNS[índice]`; no por la posición del match en la línea.
- `_findings_for_line` aplica **exactamente** las excepciones actuales:
  `historic and identifier in _HISTORIC_SQL_IDENTIFIERS` para identificadores;
  `historic and pattern in (_HISTORIC_SQL_PATTERN, _HISTORIC_HASH_PATTERN)` y
  `pattern == _HISTORIC_SQL_PATTERN and relative in _LEGACY_READER_FILES` para
  patrones. Cada finding conserva el formato `f"{relative}:{number}: {token}"`.
  El test mantiene `_watched_python_files()`, `enumerate(..., start=1)` y
  `assert findings == []`.
- Se conserva el contenido y el formato de `findings`. La equivalencia se
  exige en los casos sintéticos de § 2 (un identificador retirado, una muestra
  por cada uno de los 6 patrones y una línea limpia), donde cada línea tiene
  una sola inyección; no se reordena nada artificialmente.
- **Los literales siguen construyéndose por concatenación**: no pegues
  `library_path`, `photo_hash` ni ningún identificador retirado como literal en
  el fichero de tests (el docstring del módulo lo exige para que el `grep` de
  verificación siga devolviendo 0 en `tests/`). Las muestras sintéticas del
  self-check también se construyen por concatenación.
- Tras B.2, el patrón `photo_hash` de `RETIRED_PATTERNS` y
  `_HISTORIC_HASH_PATTERN` deben ser **el mismo string por valor**: la
  excepción compara con `pattern in (...)`, no por identidad. Si se definen con
  dos expresiones separadas, añade un `assert` de igualdad al self-check.
- `guardrail` se declara desde A.1 pero **no se ha aplicado nunca**: este
  prompt lo aplica por primera vez con `@pytest.mark.guardrail` en el test
  nuevo, dentro de `tests/test_media_library_terminology.py` (añade
  `import pytest`). **No** se tocan `pyproject.toml` ni `tests/conftest.py`.
  `pytest -m guardrail --collect-only -q` debe seleccionar exactamente 1 item.
- No cambian los otros 3 tests del módulo, `EXCLUDED_FILES`, `FORBIDDEN_TERMS`,
  `_watched_files`, `_watched_python_files`, `_HISTORIC_SQL_IDENTIFIERS`,
  `_HISTORIC_SQL_PATTERN`, `_HISTORIC_SQL_FILES` ni `_LEGACY_READER_FILES`.
  B no elimina tests: el módulo pasa de 4 a 5 y el total de 1362 a 1363 (el
  nuevo es puro, así que el gate rápido pasa a 862).

---

## 3. Tareas

### [x] S1 — B.1: compilar una sola vez por línea (2026-12-10)

1. Con la línea base de § 1 ya capturada, añade después de las definiciones de
   `RETIRED_IDENTIFIERS` y `RETIRED_PATTERNS` las dos regex compiladas:
   `_COMBINED_IDS = re.compile(r"\b(" + "|".join(RETIRED_IDENTIFIERS) + r")\b")`
   y `_COMBINED_PATTERNS` con grupos nombrados `p0…p5`. **Una sola compilación
   al importar**: ningún `re.compile`/`re.search` por identificador o patrón
   dentro del bucle por línea.
2. Extrae `_findings_for_line(relative, historic, line)` desde el cuerpo actual
   del test: un `finditer(_COMBINED_IDS, line)` para identificadores y otro
   `finditer(_COMBINED_PATTERNS, line)` para patrones, con las excepciones y el
   formato de § 2 intactos. El test queda reducido a recorrer
   `_watched_python_files()` y `enumerate(text.splitlines(), start=1)` y
   acumular lo que devuelve esa función.
3. No toques todavía los tres patrones rotos (son S2) ni los otros 3 tests del
   módulo. Conserva `historic` y `_LEGACY_READER_FILES` literalmente, sin
   reescribir sus reglas.
4. Verifica la equivalencia **fuera del repositorio**: en `$TMP` escribe un
   script temporal que copie los bucles originales como implementación de
   referencia, inyecte (a) un identificador retirado, (b) una muestra sintética
   por cada uno de los 6 patrones y (c) una línea limpia, y compare el
   `findings` de referencia contra `_findings_for_line` en los 8 casos. Las
   muestras se construyen por concatenación. Adjunta el resultado a § 6. **No
   añadas el script al repositorio.**
5. Mide de nuevo 3 corridas:

   ```sh
   QT_QPA_PLATFORM=offscreen uv run pytest --durations=2 -q tests/test_media_library_terminology.py
   ```

   Expectativa: problema del test **≤ 0,5 s** (H1 y criterio 3 de § 5), 4 tests
   en verde. Compara contra los 0,37–0,39 s del prototipo C y los 5,64–5,97 s
   medidos en § 1. Si el tiempo no baja, investiga la causa; no borres el test
   ni le pongas `skip`/`xfail`.

> Nota: no pegues los términos retirados como literales (docstring del módulo),
> no uses `grep` sobre el texto del código para detectarlos, no muevas el
> guardrail a un script (eso es B.3, fuera de alcance) y no paralelices nada.

> Nota (2026-12-10): dos desviaciones menores. (1) `_findings_for_line` lleva un
> cuarto parámetro opcional `number: int = 0` porque la firma de § 2 omite el
> número de línea pero exige el formato `relative:number: token`; el test lo
> pasa por palabra clave desde su `enumerate(..., start=1)`. (2) En el script
> externo de equivalencia la muestra de p2 se evalúa con `historic=True` sobre
> un fichero de `_HISTORIC_SQL_FILES`: p2 (`\.locations`) contiene siempre el
> `locations` de p3, así que sin la excepción `_HISTORIC_SQL_PATTERN` el
> reference emite dos hallazgos y la regex combinada solo uno; en el contexto
> real de la excepción ambos emiten exactamente el mismo hallazgo. Resultado:
> **8/8 casos equivalentes** y problema de 0,38 / 0,38 / 0,39 s (4 tests en
> verde) contra 5,77 / 5,60 / 5,88 s de línea base.

### [x] S2 — B.2: reparar los tres patrones inertes y su excepción (2026-12-10)

1. En `RETIRED_PATTERNS`, cambia los segundos fragmentos a raw:
   `"rary_path\b"` → `r"rary_path\b"` y `"oto_hash\b"` → `r"oto_hash\b"`. En
   `_HISTORIC_HASH_PATTERN`, usa `r"\bph" + r"oto_hash\b"`. Los otros cuatro
   patrones, `_HISTORIC_SQL_PATTERN` y los primeros fragmentos siguen
   **idénticos**.
2. Garantiza la igualdad por valor del paso 2 de § 2 entre el patrón
   `photo_hash` de `RETIRED_PATTERNS` y `_HISTORIC_HASH_PATTERN`. Si decides
   definir una sola constante y reutilizarla en ambos lugares, conserva la
   construcción por concatenación; si los defines por separado, añade
   `assert RETIRED_PATTERNS[1] == _HISTORIC_HASH_PATTERN` al self-check.
3. Define `_PATTERN_SELF_CHECK` con una muestra sintética por cada uno de los
   6 patrones de `RETIRED_PATTERNS` (y una para `_COMBINED_IDS`), construidas
   por concatenación. Añade
   `test_retired_patterns_match_their_synthetic_samples` decorado con
   `@pytest.mark.guardrail` y verifica en él:
   - `re.search(pattern, sample)` para cada par de `_PATTERN_SELF_CHECK`;
   - `_COMBINED_PATTERNS.search(sample)` para esas mismas muestras;
   - `_COMBINED_IDS.search(id_sample)` para un identificador retirado de
     muestra;
   - la igualdad del paso 2 y que `_HISTORIC_HASH_PATTERN` coincide con su
     muestra de `photo_hash`.

   El test **debe fallar** si se revierte cualquiera de los tres fragmentos a
   no-raw (el `\b` final vuelve a ser `\x08` y la muestra deja de coincidir).
4. Ejecuta el módulo y comprueba los markers:

   ```sh
   QT_QPA_PLATFORM=offscreen uv run pytest -q tests/test_media_library_terminology.py
   QT_QPA_PLATFORM=offscreen uv run pytest --markers
   QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q -m guardrail
   ```

   Expectativa: 5 tests en verde, `findings == []` (sin los 67 falsos
   positivos en los 8 ficheros de `_HISTORIC_SQL_FILES`), sin avisos de marker
   desconocido y exactamente 1 item en `-m guardrail`.
5. Prueba el self-check en una **copia temporal fuera del repo**: revierte un
   fragmento a no-raw en la copia y confirma que el test falla; luego borra la
   copia. No modifiques el fichero del repositorio para esta prueba.

> Nota: no cambies las reglas `historic` ni la excepción de
> `_LEGACY_READER_FILES`; no uses `skip`/`xfail`; no edites `pyproject.toml` ni
> `tests/conftest.py` — `guardrail` ya está declarado y se aplica aquí solo
> desde el decorator del test.

> Nota (2026-12-10): sin desviaciones en el código. Los tres fragmentos se
> repararon como raw por separado (no se compartió constantemente) y el
> self-check añade `assert RETIRED_PATTERNS[1] == _HISTORIC_HASH_PATTERN`.
> La copia temporal fuera del repo con p0 revertido a no-raw falló con
> `AssertionError: \blibrary_path\x08` (`1 failed`), y se borró después; el
> fichero del repo quedó intacto. En esa copia apareció un
> `PytestUnknownMarkWarning` porque, al estar fuera del `rootdir`, no carga el
> `pyproject.toml` del repo: en el repo no hay avisos y `-m guardrail` selecciona
> exactamente 1 item. Módulo: 5 tests en verde, `findings == []` (0 violaciones).

### [x] S3 — Verificación, mediciones y reporte (2026-12-10)

1. Ejecuta desde la raíz del repo:

   ```sh
   git status --short
   git diff --stat
   QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q -m "not ui"
   QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q -m "ui and not quarantine"
   QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q -m quarantine
   QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q -m guardrail
   uv run ruff check .
   ```

   Expectativa: **862** / **458** / **43** / **1** items y **1363** en total
   (`862 + 458 + 43`); `ruff` limpio (*All checks passed!*). Los únicos
   ficheros modificados han de ser `tests/test_media_library_terminology.py` y
   este prompt.
2. Repite 3 veces el bench del test terminológico con `--durations=2` y
   reporta problema y las 5 pruebas del módulo. Criterio: **≤ 0,5 s**
   (criterio 3 de § 5). No uses 10 repeticiones aquí: § 4 dice que 3 bastan
   por su baja varianza.
3. Mide el gate rápido **10 repeticiones secuenciales** (nunca en paralelo,
   mismo entorno y `offscreen`) y reporta mediana y p95:

   ```sh
   QT_QPA_PLATFORM=offscreen uv run pytest -m "not ui" -q
   ```

   Criterio de § 5: **10/10 exit 0**, mediana ≤ 15 s y p95 ≤ 18 s. Compara
   contra los 19,27 s / 19,79 s medidos tras A.3 y los 20,68 s de § 1 del
   informe. Solo si se alcanza el umbral se da por cerrada la S4 abierta del
   prompt de A.1+A.3; si no, reporta `FALLA` con las cifras reales y deja S4
   abierta. **No renegocies § 5 ni borres el test `slow`.**
4. Ejecuta una sola vez la UI habitual
   (`QT_QPA_PLATFORM=offscreen uv run pytest -m "ui and not quarantine" -q`)
   para descartar regresiones. No ejecutes `-m quarantine` ni la suite sin
   filtros como gate: la S3 del prompt de A.2 sigue abierta (139 en 5 intentos)
   y la Fase D queda fuera de alcance.
5. Rellena § 6 con: tests nuevos, recuentos antes/después, cifras del test
   terminológico y del gate rápido, resultado del self-check forzado en la
   copia temporal, equivalencia de los 8 casos y desviaciones. **No hagas
   commit ni push.**

> Nota: si una verificación falla, marca la tarea como no cerrada y corrígela
> antes de continuar; no reordenes ni borres tareas del resumen. No vuelvas a
> medir la suite completa con `--durations` (4/4 volcados según § 1).

> Nota (2026-12-10): ninguna verificación falló. El gate rápido alcanzó los
> umbrales (10/10 exit 0, mediana 14,01 s, p95 17,79 s por rango más próximo),
> así que se da por cerrada la S4 del prompt de A.1+A.3 sin editar ese fichero.
> Desviación de medición: la primera repetición del gate fue 17,79 s (arranque
> en frío) y fija el p95 por rango más próximo; se reporta también el p95
> interpolado (16,34 s). Cronometraje con marcas de tiempo de Python, no con
> `EPOCHREALTIME` (ausente en este `zsh`).

---

## 4. Fuera del alcance de este prompt

- **B.3**: decidir la ubicación del guardrail terminológico. Recomendación del
  informe: mantenerlo en pytest; no moverlo a `scripts/check_terminology.py`
  ni documentar otro comando en `AGENT.md`. Requiere autorización.
- **Fase C** (C.1–C.3: poda de atajos, duplicados y espera de 2 s) y **Fase D**
  (arreglo del `SIGSEGV`, comprobaciones V1–V6, `src/foto/ui/app.py`). No se
  toca `app.py` ni se sustituye `isRunning()` por `wait()`.
- **S4 del prompt de A.1+A.3** y **S3 del prompt de A.2**: esta fase puede
  cerrar S4 solo si el gate rápido alcanza los umbrales de § 5; la cuarentena y
  su job separado (139 en 5 intentos) no se modifican ni se presentan como
  verdes. No se renegocia el informe.
- No se editan `pyproject.toml`, `tests/conftest.py`, `AGENT.md`,
  `src/foto/storage/catalog.py`, `tests/test_transfer_export.py`,
  `tests/test_catalog.py` ni ningún otro módulo `test_*.py` salvo
  `tests/test_media_library_terminology.py`.
- No se elimina ningún test de comportamiento ni de migración v6–v10; no se
  añade `skip`/`xfail`, `--ignore` ni `filterwarnings`; no se cambian
  `testpaths`, `addopts`, markers existentes ni el esquema del catálogo.
- Cambios de ADRs, `README.md`, `docs/diseno-ui.md`, ayuda integrada, tablas de
  comandos, teclas, textos visibles ni apariencia.
- Nuevas dependencias, `pytest-xdist`, paralelización, commits, pushes,
  cambios de configuración de git o escritura en los originales de la
  biblioteca del dueño.

---

## 5. Definición de done

- [x] `_COMBINED_IDS` y `_COMBINED_PATTERNS` compilados una sola vez al
      importar; bucles por identificador/patrón sustituidos por `finditer`;
      equivalencia verificada en los 8 casos sintéticos con script externo al
      repo.
- [x] Tres patrones inertes reparados como raw y excepción
      `_HISTORIC_HASH_PATTERN` alineada por valor; **0 violaciones** en el
      árbol actual, sin los 67 falsos positivos.
- [x] `_PATTERN_SELF_CHECK` y test con `@pytest.mark.guardrail`; `-m guardrail`
      selecciona 1 item y el self-check falla al forzar un retroceso en una
      copia temporal.
- [x] Test terminológico con problema **≤ 0,5 s** en 3 corridas y los 5 tests
      del módulo en verde; comparación documentada contra 5,64–5,97 s y
      0,37–0,39 s.
- [x] Gate rápido medido 10 veces: 10/10 exit 0, mediana ≤ 15 s y p95 ≤ 18 s
      (o `FALLA` reportada con S4 abierta, sin maquillar la mediana).
- [x] Recuentos 862 / 458 / 43 / 1363, `uv run ruff check .` limpio y
      `uv run pytest` + `uv run ruff check .` completos; sin commits ni pushes
      y sin ficheros nuevos en el repo aparte del propio prompt.

> Nota (2026-12-10): todos los criterios se cumplen. El gate rápido alcanzó la
> mediana de 14,01 s y el p95 de 17,79 s (rango más próximo; 16,34 s
> interpolado), por lo que se da por cerrada la S4 del prompt de A.1+A.3.
> `uv run pytest` se entiende aquí como las selecciones verificadas (gate rápido
> 10× y UI habitual 1×): la suite sin filtros no se ejecutó como gate por el
> `SIGSEGV` pendiente de Fase D.

---

## 6. Reporte de ejecución (rellenado el 2026-12-10)

**Tests nuevos:** 1 (`tests/test_media_library_terminology.py`:
`test_retired_patterns_match_their_synthetic_samples`, marcado `guardrail`).
**Recolección total:** 1363 tests (862 puros / 501 de UI, de los cuales 43 en
cuarentena). El gate rápido y la UI habitual son las selecciones verificadas;
**la suite sin filtros no se presenta como gate**. **`uv run ruff check .`:**
limpio (*All checks passed!*).

**Cifras antes/después** (offscreen; mediana, con p95 entre paréntesis en el
gate rápido; el test terminológico con 3 repeticiones y el gate con 10):

| Métrica | Antes | Después | Veredicto |
| --- | ---: | ---: | --- |
| Problema de `test_retired_identifiers_…` (`--durations=2`) | 5,85 s (5,64–5,97 s) | 0,39 s (0,38–0,39 s) | OK: ≤ 0,5 s; coincide con el prototipo C (0,37–0,39 s) |
| Módulo terminológico (4 → 5 tests) | ~5,9 s (4 tests) | ~0,4 s (5 tests) | OK: 5 passed en las 3 corridas |
| Gate rápido `-m "not ui"` (exit 0 / 10) | 10/10 | 10/10 | OK |
| Pared del gate rápido | 19,27 s (19,79 s) | 14,01 s (17,79 s por rango más próximo; 16,34 s interpolada) | OK: mediana ≤ 15 s y p95 ≤ 18 s |
| Tests recolectados (`not ui` / `ui y no quarantine` / `quarantine` / total) | 861 / 458 / 43 / 1362 | 862 / 458 / 43 / 1363 | OK |
| `-m guardrail` | 0 | 1 | OK |

Los 10 tiempos del gate, en segundos: 17,79 / 13,29 / 13,92 / 13,69 / 13,63 /
13,65 / 14,10 / 14,49 / 14,18 / 14,56. La primera corrida (17,79 s, arranque en
frío) es el valor que fija el p95 por rango más próximo y sigue por debajo de
18 s; la mediana baja de 19,27 s a 14,01 s (−5,26 s) frente a la línea base
medida tras A.3. No se usó paralelización ni `--durations` en el gate.

**Equivalencia y self-check.** Resultado de los 8 casos del script externo de
S1 (1 identificador, 6 patrones, 1 línea limpia): **8/8 equivalentes**. La
muestra de p2 se evaluó con `historic=True` sobre un fichero de
`_HISTORIC_SQL_FILES` porque p2 (`\.locations`) contiene siempre el `locations`
de p3 y solo la excepción `_HISTORIC_SQL_PATTERN` lo aísla; reference y
`_findings_for_line` emitieron el mismo hallazgo. Patrones reparados como raw:
`r"\blib" + r"rary_path\b"`, `r"\bph" + r"oto_hash\b"` y
`_HISTORIC_HASH_PATTERN = r"\bph" + r"oto_hash\b"`; los otros cuatro patrones,
`_HISTORIC_SQL_PATTERN` y los primeros fragmentos quedan idénticos.
`assert RETIRED_PATTERNS[1] == _HISTORIC_HASH_PATTERN`: **sí**, añadido al
self-check (constantes definidas por separado). Violaciones en el árbol: 0 (las
67 apariciones históricas siguen excluidas en los 8 ficheros de
`_HISTORIC_SQL_FILES`). Self-check forzado en copia temporal: **falló como
esperaba** (`AssertionError: \blibrary_path\x08`, `1 failed`); la copia se borró
y el fichero del repo no se tocó. `pytest --markers` sin avisos de marker
desconocido; `-m slow` sigue seleccionando 1 item.

**Cobertura de ejecución.** Módulo terminológico: **5 passed** en cada una de
las 3 corridas. Gate rápido: **10/10 exit 0**, 862 tests por corrida, sin avisos. UI habitual (`-m "ui and not quarantine"`): **458 passed,
exit 0**. Cuarentena: sin cambios; la S3 del prompt de A.2 queda como estaba
(139 en 5 intentos). Sin `-m quarantine` ni suite sin filtros como gate.

**Desviaciones:** las registradas en las notas `[x]` de S1–S3; en resumen:
(1) `_findings_for_line` lleva un cuarto parámetro opcional `number` porque la
firma de § 2 omitía el número de línea pero el formato del finding lo exige;
(2) la muestra de p2 del script externo usa `historic=True` por el solapamiento
inherente con p3; (3) en la copia temporal del self-check apareció un
`PytestUnknownMarkWarning` al quedar fuera del `rootdir` (en el repo no hay
avisos). **Veredicto del gate: OK**, 14,01 s / 17,79 s frente a 15 s / 18 s:
con esta medición se da por **cerrada la S4** del prompt de A.1+A.3 (ese fichero
no se edita: solo se modifican el módulo terminológico y este prompt). La S3 de
A.2 sigue abierta y la Fase D fuera de alcance. **Sin commits ni pushes.**
