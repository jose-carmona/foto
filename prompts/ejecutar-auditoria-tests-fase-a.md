# Prompt — Ejecutar Fase A (A.1 + A.3): tiers de la suite y reloj fijo de la exportación

> Prompt autocontenido y ejecutable por un agente. Cubre **solo** las tareas
> **A.1 y A.3** del informe [`auditoria-suite-tests.md`](auditoria-suite-tests.md)
> (§§ 0, 1, 2 «Causa raíz 4», 3 «Fase A», 4, 5, 6, 7 y 8). **A.2** (cuarentena
> documentada de `test_ui_tags.py`) queda **fuera de este prompt**: exige
> autorización explícita (§ 3 y § 8 del informe). Tampoco se ejecutan la Fase B
> (baratar el guardrail terminológico), la Fase C ni la Fase D (arreglo del
> `SIGSEGV` en `src/foto/ui/app.py`). Parte de que el informe no ha modificado
> código (§ 9), de que las decisiones de su § 6 están cerradas —sin dependencias
> nuevas, sin paralelización, sin arreglo de la app sin autorización— y de que
> los artefactos de medición de § 9 pueden haber desaparecido: todas las cifras
> necesarias están reproducidas en § 1 y § 2 del informe. **No reescribas ese
> contrato: este prompt lo consume y lo extiende.**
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
| S1 | A.1: registrar `ui`/`slow`/`guardrail` y marcar items en `tests/conftest.py` + `pyproject.toml` | [x] 2026-12-09 |
| S2 | A.3: `now` opcional en `Catalog.open_in_memory` y reloj fijo en el test de exportación | [x] 2026-12-09 |
| S3 | Verificación, medición del gate rápido y reporte | [x] 2026-12-09 (gate: FALLA de umbral) |
| S4 | Pendiente nueva: decidir qué hacer con el gate rápido (19,27 s / 19,79 s > 15 s / 18 s) | Pendiente |

---

## 0. Misión

Estado medido del que se parte (informe § 1 y § 2; todo con
`QT_QPA_PLATFORM=offscreen`):

| Operación | Coste / valor medido | Dónde ocurre hoy |
| --- | ---: | --- |
| Suite completa | 46 s de pared; **1/2** corridas con exit 0 (**0/4** con `--durations`) | `uv run pytest` (§ 1) |
| Tests recolectados | 1360 (39 módulos puros / 23 con Qt) | `pytest --collect-only -q` (§ 1) |
| Tier puro (39 ficheros listados a mano) | 859 tests / 20,68 s; 855 tests / 11,81 s sin el test lento | `$TMP/split_tiers.py` (§ 1) |
| Tier Qt (23 ficheros listados a mano) | 501 tests / 23,23 s (458 medidos + 43 de `test_ui_tags.py`) | `$TMP/split_tiers.py` (§ 1) |
| Markers registrados | 0 | `pyproject.toml` `[tool.pytest.ini_options]` |
| `test_export_is_deterministic_byte_to_byte` | 1 fallo en 1 corrida del tier puro (byte 274: `'7'` contra `'8'`) | `tests/test_transfer_export.py`, § 2 causa raíz 4 |
| Reloj de la etiqueta de sistema `fav` | `datetime.now(UTC).replace(microsecond=0)` | `src/foto/storage/catalog.py:_migrate_to_v4` (~L736) |

**Objetivo de este prompt:** dejar registrados los tiers para que
`pytest -m "not ui"` ejecute los 859 tests puros sin listar ficheros a mano, y
congelar el reloj del test de exportación, **sin cambiar el comportamiento
visible**: mismos 1360 tests, mismo esquema del catálogo, mismo valor por
defecto en producción (hora real), mismas etiquetas, textos, recuentos y teclas.
El `SIGSEGV` **no** se arregla aquí: A.1 no lo oculta, solo hace medible el gate
rápido; la suite completa sigue siendo intermitente hasta la Fase D.

**Cifras de partida para comparar:** la línea base es de § 1 (46 s de suite
completa, 20,68 s de tier puro, 5,64–5,97 s del test terminológico, 1 fallo de
exportación dependiente del segundo). Los umbrales de aceptación están en § 5 y
el protocolo de medición en § 4: 10 repeticiones secuenciales, reportar mediana
y p95, nunca solo el mínimo. **Compara contra las cifras medidas, no contra las
estimaciones de la tabla de § 4.**

---

## 1. Lectura obligatoria antes de tocar código

1. `AGENT.md` — reglas no negociables: originales intactos, sin Qt en
   `core/`/`storage/`, sin `git commit`/`push` sin permiso, sin dependencias
   nuevas, identificadores en inglés, textos y docstrings en español. Leer
   también su § «Tests» (L311) y § «Flujo de trabajo» (L325).
2. `README.md` — alcance, arquitectura y roadmap. No hay cambios de UI en este
   prompt, así que `docs/diseno-ui.md` solo se consulta si hace falta contexto.
3. `prompts/auditoria-suite-tests.md` — §§ 0, 1, 2 (especialmente «Causa raíz
   4»), 3 («Fase A», A.1 y A.3), 4, 5, 6, 7 y 8. Es el contrato; **no lo edites**.
4. `prompts/segfault-tests-informe-preliminar.md` — causa del `SIGSEGV` y
   comprobaciones V1–V6. **No se modifica** y sus arreglos (Fase D) quedan
   fuera de alcance.
5. `docs/adr/0006-etiquetas.md` — taxonomía plana y etiqueta de sistema `fav`
   (resuelta por `kind='system'`, porque los `AUTOINCREMENT` varían entre
   bibliotecas). `docs/adr/0007-exportar-importar-metadatos.md` — formato
   v2 y determinismo byte a byte. **No se modifican** en este prompt.
6. Código real, localizando por **nombre de función** (las líneas son una foto
   y pueden desplazarse):
   - `tests/conftest.py`: módulo completo; fixtures `autouse` `_reset_logging` y
     `_disable_host_exiftool`, factorías `write_*` y `Fake*`. Hoy **no** hay
     ningún hook de colección.
   - `pyproject.toml`: `[tool.pytest.ini_options]` (L30–32: `testpaths`,
     `addopts = "-q"`).
   - `src/foto/storage/catalog.py`: `Catalog.__init__` (~L525, llama a
     `_configure()` y `_migrate()`), `Catalog.open_in_memory` (~L588),
     `Catalog.open_dry_run` (~L597, llama a `open_in_memory()`),
     `Catalog._migrate` (~L646, rama `if version < 4`), `Catalog._migrate_to_v4`
     (~L725, con `now = datetime.now(UTC)…` en ~L736).
   - `tests/test_transfer_export.py`: constante `NOW` (~L21), `_seeded_catalog`
     (~L94, llama a `Catalog.open_in_memory()`), `test_tags_file_header_and_counts`
     (~L123) y `test_export_is_deterministic_byte_to_byte` (~L147, crea dos
     catálogos y compara JSON byte a byte).
   - `tests/test_media_library_terminology.py`:
     `test_retired_identifiers_are_absent_from_source_and_tests` (~L312) — el
     nodeid exacto que debe marcarse como `slow`.
   - `tests/test_catalog.py`: patrón de tests puros del catálogo (sin Qt).
7. Tests de referencia: `tests/test_transfer_export.py`, `tests/test_catalog.py`
   y `tests/conftest.py`. Factorías comunes: `Catalog.open_in_memory` y la
   constante `NOW` del módulo de transferencia.

Antes de modificar nada, comprueba el estado del repositorio y ejecuta la
verificación disponible:

```sh
git status --short
QT_QPA_PLATFORM=offscreen uv run pytest -m "not ui" -q
uv run ruff check .
```

Registra el total real de tests y el resultado de `ruff`; no asumas que sigue
siendo 1360 ni que la suite completa termina con exit 0. La detección de tiers
de A.1 reproduce la del script **externo** `$TMP/split_tiers.py` (§ 1):
`ast.parse` de cada fichero y `ast.ImportFrom` con `node.module.startswith("PySide6")`.
Ese script puede no existir ya: **no dependas de él ni lo añadas al repositorio**;
reimplementa la detección dentro del hook.

---

## 2. API que debe quedar al terminar

```python
# tests/conftest.py — hook de colección; sin dependencias nuevas
def pytest_collection_modifyitems(config, items: list[pytest.Item]) -> None: ...

# src/foto/storage/catalog.py — reloj inyectable; None conserva el camino actual
class Catalog:
    def __init__(
        self,
        connection: sqlite3.Connection,
        path: Path,
        memory: bool = False,
        read_only: bool = False,
        declared_media_libraries: Sequence[MediaLibrary] = (),
        now: str | None = None,
    ) -> None: ...

    @classmethod
    def open_in_memory(cls, now: str | None = None) -> Catalog: ...

    def _migrate_to_v4(self, now: str | None = None) -> None: ...

# tests/test_transfer_export.py
def _seeded_catalog(now: str = NOW) -> Catalog: ...
```

**Invariantes del contrato:**

- El hook **no toca ninguno de los 62 ficheros `test_*.py`**: solo añade markers
  a los items ya recolectados. Lee cada fichero una vez (caché por ruta) y
  aplica `pytest.mark.ui` a los items cuyo módulo importa `PySide6` mediante
  `ast.ImportFrom` con `node.module` que empiece por `PySide6` (misma detección
  que produjo 39 módulos puros / 23 con Qt).
- `pytest.mark.slow` se aplica **solo** al item cuyo `item.nodeid` es exactamente
  `tests/test_media_library_terminology.py::test_retired_identifiers_are_absent_from_source_and_tests`.
  Nunca por subcadena ni por nombre de fichero parcial.
- En `pyproject.toml` se declaran los tres markers (`ui`, `slow`, `guardrail`)
  con descripción en español. **`guardrail` se declara pero no se aplica en
  A.1**: está previsto para la comprobación interna de patrones de B.2. Se
  conservan `testpaths` y `addopts = "-q"`; no se añaden `filterwarnings`,
  plugins ni dependencias.
- `now` es `str | None`. Con `None` se mantiene **exactamente**
  `datetime.now(UTC).replace(microsecond=0).isoformat()` (ISO sin microsegundos,
  hora real de producción). Con valor, se usa tal cual, sin reformatearlo: el
  llamador es responsable del formato. No hay `freezegun` ni parche global de
  `datetime`.
- El valor se guarda en un campo privado del catálogo (sugerencia:
  `self._tag_clock`) **antes** de `_configure()`/`_migrate()`, porque
  `_migrate()` corre dentro de `__init__` y es quien llama a `_migrate_to_v4`.
  `_migrate_to_v4(now)` usa el valor inyectado si no es `None` y la hora real en
  caso contrario; mantiene `INSERT OR IGNORE`, `name='fav'`,
  `name_normalized='fav'`, `kind='system'` y ambos timestamps iguales.
- `SCHEMA_VERSION`, el SQL de `SCHEMA_V4_TAGS` y las migraciones v5–v10 no
  cambian. `open`, `open_read_only` y `open_dry_run` conservan su firma;
  `open_dry_run` sigue llamando a `open_in_memory()` sin argumentos.
- `_seeded_catalog(now: str = NOW)` pasa `now` a `open_in_memory`; por defecto
  todos los tests del módulo siguen sembrados con la constante `NOW`. Solo
  `test_export_is_deterministic_byte_to_byte` pasa `NOW` explícitamente a los
  dos catálogos para fijar la intención y anclar la regresión.

---

## 3. Tareas

### [x] S1 — A.1: registrar tiers sin tocar 23 ficheros (2026-12-09)

1. En `pyproject.toml`, bajo `[tool.pytest.ini_options]`, añade:

   ```toml
   markers = [
     "ui: tests que importan PySide6; se excluyen del gate rápido con -m 'not ui'",
     "slow: guardrail terminológico de barrido de fuentes (> 5 s)",
     "guardrail: comprobaciones de reglas no negociables (se aplica en B.2)",
   ]
   ```

   Conserva `testpaths = ["tests"]` y `addopts = "-q"` sin una sola coma de
   diferencia. Sin dependencias nuevas.

2. En `tests/conftest.py`, añade `import ast` y el hook
   `pytest_collection_modifyitems(config, items)` con la detección de § 2:
   cachea el resultado por fichero, aplica `item.add_marker(pytest.mark.ui)` a
   los items con `PySide6` y `pytest.mark.slow` al nodeid exacto del test
   terminológico. Maneja con `getattr(item, "path", None)` la compatibilidad de
   pytest si hiciera falta; no leas el código con `grep` ni con expresiones
   regulares sobre el texto.

3. Verifica el registro de markers y los recuentos **sin ejecutar la UI**:

   ```sh
   QT_QPA_PLATFORM=offscreen uv run pytest --markers
   QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q -m "not ui"
   QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q -m ui
   ```

   Esperado: los tres markers aparecen (sin `PytestUnknownMarkWarning`),
   **859** tests en `not ui`, **501** en `ui`, **1360** en total. Si los
   recuentos difieren, revisa la detección AST (¿algún módulo usa
   `import PySide6` en lugar de `from PySide6 …`?) y corrígela antes de seguir;
   no ajustes los números artificialmente.

4. Ejecuta el gate rápido una vez:
   `QT_QPA_PLATFORM=offscreen uv run pytest -m "not ui"` → exit 0. No ejecutes
   todavía la suite completa ni `-m ui`: el `SIGSEGV` conocido (§ 2 del informe)
   no se arregla en este prompt.

> Nota: declarar `guardrail` no implica aplicarlo en A.1. No listes los 39/23
> ficheros a mano en ningún comando, no cambies `addopts`, no añadas
> `pytest-xdist` y no paralelices nada.

### [x] S2 — A.3: congelar el reloj del test de exportación (2026-12-09)

1. En `src/foto/storage/catalog.py`, `Catalog.__init__`: añade el parámetro
   opcional `now: str | None = None` y guarda el valor en el campo privado
   elegido **antes** del bloque `try` que llama a `_configure()` y `_migrate()`.
   En `Catalog._migrate`, cambia la rama `if version < 4:` para pasar ese valor:
   `self._migrate_to_v4(self._tag_clock)` (o el nombre del campo que hayas
   elegido).

2. En `Catalog._migrate_to_v4(self, now: str | None = None)`, sustituye la
   asignación del reloj por
   `now = now or datetime.now(UTC).replace(microsecond=0).isoformat()`.
   Mantén el `executescript(SCHEMA_V4_TAGS)` y el `INSERT OR IGNORE` tal cual,
   incluidos `kind='system'` y `created_at == updated_at == now`.

3. En `Catalog.open_in_memory(cls, now: str | None = None)`, pasa `now` al
   constructor. No toques `open`, `open_read_only` ni `open_dry_run` (esta
   última sigue invocando `open_in_memory()` sin argumentos, con lo que mantiene
   la hora real).

4. En `tests/test_transfer_export.py`, cambia `_seeded_catalog` a
   `_seeded_catalog(now: str = NOW)` y llama a `Catalog.open_in_memory(now=now)`.
   En `test_export_is_deterministic_byte_to_byte`, usa
   `first = _seeded_catalog(NOW)` y `second = _seeded_catalog(NOW)`. Los demás
   llamadores siguen sin argumentos; no modifiques `_seed_photos`, `_seed_tags`,
   `_seed_assignments` ni `_seed_places`.

5. Añade tests en `tests/test_catalog.py` que fijen el contrato:
   - `test_open_in_memory_uses_fixed_clock_for_system_tag`: con
     `now="2026-11-10T09:00:00+00:00"`, la fila `fav` (`kind='system'`) tiene
     `created_at` y `updated_at` exactamente iguales a ese valor.
   - `test_open_in_memory_default_clock_is_real_time`: sin `now`, `fav.created_at`
     se parsea como ISO y cae dentro de una ventana amplia alrededor de la hora
     real (p. ej. ±2 min), para demostrar que el valor por defecto de producción
     no se ha cambiado. Ningún test crea `QApplication`.

6. Verifica el módulo suelto antes de seguir:

   ```sh
   QT_QPA_PLATFORM=offscreen uv run pytest -q tests/test_catalog.py tests/test_transfer_export.py
   ```

> Nota: no uses `freezegun`, no parchees `datetime` en global, no cambies
> `SCHEMA_VERSION` ni la semilla de ninguna otra migración, y no renombres la
> etiqueta `fav` (ADR 0006).

### [x] S3 — Verificación, medición del gate rápido y reporte (2026-12-09)

1. Ejecuta desde la raíz del repo:

   ```sh
   git status --short
   git diff --stat
   QT_QPA_PLATFORM=offscreen uv run pytest -m "not ui" -q
   QT_QPA_PLATFORM=offscreen uv run pytest -q
   uv run ruff check .
   ```

2. Mide el gate rápido **10 repeticiones secuenciales** (nunca en paralelo,
   mismo entorno y `offscreen`) y reporta mediana y p95 con este mismo comando:

   ```sh
   QT_QPA_PLATFORM=offscreen uv run pytest -m "not ui" -q
   ```

   Veredicto según § 5: **10/10 exit 0**, mediana ≤ 15 s y p95 ≤ 18 s (H4 de § 4).
   Compara además con los 20,68 s medidos del tier puro en § 1. Si no se alcanza
   el umbral, reporta `FALLA` con las cifras reales; no borres el test lento ni
   lo marques `skip`/`xfail` para maquillar la mediana.

3. Verifica la estabilización del reloj: 20 corridas de
   `QT_QPA_PLATFORM=offscreen uv run pytest -q tests/test_transfer_export.py::test_export_is_deterministic_byte_to_byte`
   → **20/20** en verde (criterio 4 de § 5), sin tocar el reloj del sistema.
   Adjunta el número de exit 0 y cualquier desviación.

4. Ejecuta la suite completa una sola vez y **registra el resultado con
   honestidad**: si termina en 139 por el `SIGSEGV` conocido, anótalo como
   fallo preexistente pendiente de la Fase D; no lo presentes como gate verde ni
   añadas `skip`/`xfail` ni un job de reintento (eso es A.2 y requiere
   autorización). `uv run ruff check .` debe quedar limpio (*All checks passed!*).

5. Rellena § 6 con tests nuevos, total real de la suite, recuentos de markers,
   cifras antes/después, resultado de la suite completa y desviaciones. Los
   únicos ficheros modificados han de ser `tests/conftest.py`, `pyproject.toml`,
   `src/foto/storage/catalog.py`, `tests/test_transfer_export.py`,
   `tests/test_catalog.py` y este prompt como registro de tareas. **No hagas
   commit ni push.**

> Nota: si una verificación falla, marca la tarea como no cerrada y corrígela
> antes de continuar; no reordenes ni borres tareas del resumen.

> Nota (2026-12-09): el gate rápido dio 10/10 exit 0, pero la mediana (19,27 s)
> y el p95 (19,79 s) superan los umbrales de 15 s y 18 s de § 5. Se reporta
> `FALLA` en § 6 y se abre S4; no se añadió `skip`/`xfail` ni se borró el test
> `slow`, y la tarea queda cerrada en lo que es su ejecución y medición. La
> primera tanda de cronometraje usó `EPOCHREALTIME` (ausente en este `zsh`) y
> se repitió íntegramente con marcas de tiempo de Python.

### [ ] S4 — Decidir el gate rápido tras la FALLA del umbral (pendiente)

1. Con 19,27 s de mediana y 19,79 s de p95 (10/10 exit 0), decidir entre
   ejecutar la Fase B —baratar el guardrail terminológico, ~5,5 s menos, fuera
   del alcance de este prompt— o renegociar los umbrales de § 5. Requiere
   autorización; aquí solo se deja registrado.

---

## 4. Fuera del alcance de este prompt

- **A.2**: cuarentena documentada de `test_ui_tags.py` en `AGENT.md` y job
   separado con reintento. Requiere autorización explícita (§ 3 y § 8); el
   módulo se ejecuta todavía dentro de `-m ui`.
- **Fase B** (B.1–B.3): optimizar el barrido terminológico (0,38 s), reparar los
   tres patrones inertes y decidir su ubicación. El test `slow` sigue costando
   ~5,85 s y los patrones siguen como están.
- **Fase C** (C.1–C.3) y **Fase D** (arreglo del `SIGSEGV`, comprobaciones V1–V6
   en `src/foto/ui/app.py`). No se toca `app.py`.
- Ninguno de los 62 ficheros `test_*.py` se edita salvo los dos permitidos en
   S2 (`test_transfer_export.py`, `test_catalog.py`); `tests/conftest.py` se
   modifica solo con el hook de A.1. No se elimina ningún test
   de comportamiento ni de migración v6–v10; no se añade `skip`/`xfail`.
- Cambios de esquema, migraciones v5–v10, ADRs, `README.md`, `AGENT.md`,
  `docs/diseno-ui.md`, ayuda integrada, tablas de comandos, teclas, textos
  visibles ni apariencia.
- `freezegun`, `pytest-xdist`, paralelización, `filterwarnings` nuevos, plugins,
  cualquier dependencia nueva, commits, pushes, cambios de configuración de git
  o escritura en los originales de la biblioteca del dueño.

---

## 5. Definición de done

- [x] `pyproject.toml` declara `ui`, `slow` y `guardrail`; `testpaths` y
       `addopts = "-q"` intactos; `guardrail` no aplicado todavía.
- [x] `tests/conftest.py` marca `ui` por AST y `slow` por nodeid exacto, sin
       tocar los módulos de tests; recuentos verificados: 859 / 501 / 1360 al
       cerrar S1 (861 / 501 / 1362 tras los 2 tests nuevos de S2).
- [x] Gate rápido medido 10 veces: 10/10 exit 0, mediana 19,27 s y p95 19,79 s
       reportados y comparados contra el umbral de § 5 y los 20,68 s de § 1.
       > Nota (2026-12-09): comparación desfavorable — mediana > 15 s y p95 > 18 s;
       > veredicto `FALLA` en § 6 y S4 abierta.
- [x] `Catalog.open_in_memory(now=...)` con `None` = hora real; `fav.created_at`
       fijado en los tests; 20/20 exportaciones deterministas byte a byte.
- [x] Suite completa ejecutada y su resultado registrado sin maquillarlo (exit 0
       en la corrida de S3.4, `SIGSEGV` preexistente pendiente de Fase D);
       `uv run ruff check .` limpio.
- [x] § 6 rellenado; sin commits ni pushes y sin ficheros nuevos en el repo
       aparte del propio prompt como registro de tareas.

---

## 6. Reporte de ejecución (rellenado el 2026-12-09)

**Tests nuevos:** 2 (`tests/test_catalog.py`: reloj fijo en la etiqueta `fav`
y reloj real por defecto; `tests/test_transfer_export.py`: determinismo byte a
byte con `NOW` explícito en los dos catálogos). **Suite completa:** 1362 tests,
1362 passed, exit 0 en la corrida única de S3.4 (el `SIGSEGV` preexistente de
la Fase D no se manifestó en esa corrida; una sola corrida no acredita
fiabilidad). **`uv run ruff check .`:** limpio (*All checks passed!*).

**Cifras antes/después** (tier puro, 10 repeticiones secuenciales, offscreen;
mediana con p95 entre paréntesis, p95 por rango más próximo):

| Métrica | Antes | Después | Veredicto |
| --- | ---: | ---: | --- |
| `-m "not ui"` (exit 0 / 10) | 1/2 | 10/10 | OK |
| Pared del gate rápido | 20,68 s (medido en § 1 con lista de 39 ficheros) | 19,27 s (19,79 s) | **FALLA**: mediana > 15 s y p95 > 18 s (H4); mejora de ~1,4 s frente a 20,68 s |
| `test_export_is_deterministic_byte_to_byte` | 1 fallo en 1 corrida de tier | 20/20 | OK |
| Tests recolectados (`not ui` / `ui` / total) | 859 / 501 / 1360 | 861 / 501 / 1362 | OK: los 2 tests nuevos son puros; el reparto de tiers no cambia |

**Markers y recuentos.** `pytest --markers` lista `ui`, `slow` y `guardrail`
con sus descripciones en español, sin `PytestUnknownMarkWarning`.
`--collect-only` da 859 / 501 / 1360 al cerrar S1 y 861 / 501 / 1362 al cerrar
S3 (los dos tests nuevos del tier puro); `-m slow` selecciona exactamente 1
item, el nodeid literal de `test_retired_identifiers_are_absent_from_source_and_tests`.
La detección AST del hook reproduce los 39 módulos puros y 23 con Qt del script
externo; `guardrail` queda declarado pero sin aplicar, y `testpaths` y
`addopts = "-q"` siguen intactos.

**Reloj.** Con `now="2026-11-10T09:00:00+00:00"`, la única fila `kind='system'`
tiene `created_at` e `updated_at` exactamente iguales a ese valor. Sin `now`,
`fav.created_at` se parsea como ISO y cae en ±2 min de la hora real.
`open_dry_run` sigue llamando a `open_in_memory()` sin argumentos, `fav` sigue
resolviéndose por `kind='system'` y el esquema no cambia. Sin `freezegun`, sin
parche global de `datetime` y sin `QApplication` en los tests nuevos.

**Suite completa.** Una sola corrida terminó con exit 0 (1362 passed). Se
registra como dato observado, no como gate verde: el `SIGSEGV` del análisis
preliminar sigue sin arreglar (Fase D) y no se han añadido `skip`, `xfail`,
reintentos ni cuarentenas.

**Desviaciones:** (1) la primera tanda de 10 repeticiones se cronometró con
`EPOCHREALTIME`, que este `zsh` no expone, y `awk` imprimió la coma decimal del
locale: las 10 corridas dieron exit 0 pero sin tiempos válidos, así que se
repitieron las 10 con marcas de tiempo de Python; el código no se tocó. (2) El
gate rápido no alcanza el umbral de § 5: 19,27 s / 19,79 s frente a 15 s / 18 s;
se documenta como `FALLA` y se abre S4, sin maquillar la mediana. (3) Las
mediciones incluyen la sobrecarga del propio `uv run`, pues se usó el comando
literal del protocolo. **Sin commits ni pushes.**
