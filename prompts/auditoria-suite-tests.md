# Informe — Auditoría de la suite de tests: duración, relevancia y estrategia

- **Fecha:** 2026-12-09
- **Ámbito:** `tests/` (63 módulos, 1360 tests recolectados), `pyproject.toml`
  (`[tool.pytest.ini_options]`), `tests/conftest.py` y, como evidencia citada,
  `tests/test_media_library_terminology.py`, `tests/test_ui_progressive.py`,
  `tests/test_transfer_export.py`, `src/foto/storage/catalog.py` y
  `src/foto/ui/app.py` (este último a través del informe preliminar).
- **Estado:** informe / propuesta. No se ha modificado código de la aplicación:
  este fichero es el único cambio nuevo del árbol. Los prototipos y los CSV de
  medición viven fuera del repositorio (§ 9).
- **Objetivo:** (1) que `uv run pytest` dé un resultado fiable, **10/10 corridas
  con exit 0** frente a 1/2 medidas; (2) reducir el tiempo de pared de **46 s a
  < 30 s** sin eliminar tests de comportamiento; (3) retirar o baratar los
  guardrails de migraciones ya cerradas y corregir los controles que no pueden
  fallar. Umbrales verificables en § 5.
- **Relacionado:** `prompts/segfault-tests-informe-preliminar.md` (causa del
  `SIGSEGV`, aún sin arreglar), `AGENT.md` § Tests y reglas 1–7, ADR 0000
  (terminología), 0006/0007 (etiquetas y transferencia), 0010/0011 (bibliotecas
  y arranque progresivo).

> **Convención:** **[medido]** = observado en esta máquina con el comando que se
> indica; **[fuente]** = leído en el código citado; **[hipótesis]** = explicación
> que encaja con las evidencias; **[propuesta]** = cambio a ejecutar solo mediante
> un prompt de ejecución. Sin tocar originales ni la biblioteca del dueño, sin
> dependencias nuevas, sin commits ni pushes.

---

## 0. Misión / resumen ejecutivo

La suite no es lenta en términos absolutos: **1360 tests en 46 s de pared**
**[medido]**, con una mediana por test de 6 ms y solo 2 tests por encima de 1 s.
El problema real es de **concentración y fiabilidad**: un único test de
barrido de fuentes cuesta 5,85 s (12,7 % de la suite), el tier de UI cuesta
23,2 s de los 46 s, y el resultado de la suite completa es intermitente por el
`SIGSEGV` ya documentado. Además, dos de los seis patrones «retirados» del
guardrail terminológico son **inertes** por un error de escapado, y un test de
exportación es sensible al segundo del reloj **[medido]**.

| ID | Hallazgo / palanca | Tipo | Prioridad | Esfuerzo | Riesgo |
| --- | --- | --- | --- | --- | --- |
| A1 | `SIGSEGV` intermitente: 4/4 corridas con `--durations` y 3/3 de `test_ui_tags.py` solas terminan en 139 | Corrección | **P0** | M | Alto |
| A2 | `test_retired_identifiers_are_absent_from_source_and_tests`: 5,64–5,97 s; prototipo con regex combinada: 0,37–0,39 s | Rendimiento | **P1** | XS | Bajo |
| A3 | Dos `RETIRED_PATTERNS` y el patrón de excepción `_HISTORIC_HASH_PATTERN` contienen `\b` como retroceso, no como límite de palabra: no pueden fallar | Corrección | **P1** | XS | Medio |
| A4 | `test_export_is_deterministic_byte_to_byte` falló 1 vez de 1 en el tier puro al cruzar un segundo; `fav` se siembra con `datetime.now()` | Corrección | **P1** | XS | Bajo |
| A5 | Cobertura de atajos repetida en 4 módulos (tabla pura, inventario UI, contrato documentado, modificadores) | Calidad | P2 | M | Medio |
| A6 | Guardrails de migraciones cerradas (terminología, feature retiradas, grafo de módulos) conviven con tests de comportamiento | Estrategia | P2 | S | Medio |
| A7 | `pyproject.toml` no registra markers ni tiers; no hay forma de ejecutar «solo puro» o «solo UI» sin listar 39 ficheros | Estrategia | P2 | S | Bajo |

**Regla de trabajo propuesta:** estabilizar primero (A1, A4), medir antes de
reescribir (A2 con prototipo equivalente), optimizar los guardrails en vez de
borrarlos (A3), y solo entonces podar duplicación (A5). No se elimina ningún
test de comportamiento ni de migración de esquema.

---

## 1. Estado actual, evidencia y método

**Método:** revisión estática de los 63 módulos y medición dinámica con un
plugin de pytest **externo al repo** que escribe `nodeid, fase, outcome,
duración` tras cada informe; se ejecutó la suite completa y cada módulo en su
propio proceso para aislar el volcado conocido. Se revisaron `tests/`,
`pyproject.toml`, `tests/conftest.py` y el código citado sobre el árbol en el
commit `b697a98` (sin cambios locales). El plugin existe porque pytest no
alcanza a imprimir `--durations` cuando el proceso muere con `SIGSEGV`.

**Comandos reproducibles** (`$TMP` = directorio temporal de § 9):

```sh
# Inventario
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest --collect-only -q -p no:cacheprovider

# Línea base (la corrida que no volcó)
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q -p no:cacheprovider

# Duraciones aunque el proceso muera al final: plugin externo
FOTO_TIMING_CSV="$TMP/full1.csv" QT_QPA_PLATFORM=offscreen PYTHONPATH="$TMP" \
  .venv/bin/python -m pytest -p no:cacheprovider -p timing_plugin

# Test más lento, 3 repeticiones
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest --durations=2 \
  -p no:cacheprovider tests/test_media_library_terminology.py

# Prototipo C (fuera del repo)
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest --durations=2 \
  -p no:cacheprovider "$TMP/proto/test_terminology_combined.py"

# Tiers: listas generadas por $TMP/split_tiers.py (39 módulos puros / 23 con Qt)
PURE=$(cat /tmp/foto_pure_modules.txt)   # en zsh: ${=PURE} reparte los argumentos
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -p no:cacheprovider ${=PURE}
```

**Línea base medida:**

| Métrica | Mínimo | Mediana | p95 | Condición |
| --- | ---: | ---: | ---: | --- |
| Suite completa, pared | — | 46 s (n=1) | — | macOS x86_64, Py 3.15.1, Qt 6.12.1, offscreen; 1 de 2 corridas terminó en 139 |
| Duración de un test | 0,0006 s | 0,0063 s | 0,1046 s | 1336 tests con medición; p99 0,5038 s, máx 5,666 s |
| `test_retired_identifiers_…` | 5,64 s | 5,85 s | 5,97 s | 3 corridas aisladas con `--durations=2` **[medido]** |
| Prototipo C del mismo test | 0,37 s | 0,38 s | 0,39 s | 3 corridas, mismo entorno **[medido]** |
| Tier puro (39 módulos) | — | 20,68 s | — | 859 tests; 855 tests / 11,81 s si se excluye el test lento |
| Tier Qt (23 módulos) | — | 23,23 s | — | 458 tests; `test_ui_tags.py` (43) excluido porque volcó 3/3 |

**Desglose / evidencia principal:**

| Operación | Coste | Origen (`fichero:función`) | Detalle |
| --- | ---: | --- | --- |
| Barrido terminológico | 5,85 s | `tests/test_media_library_terminology.py:test_retired_identifiers_are_absent_from_source_and_tests` | 115 ficheros Python, 43 607 líneas, 102 identificadores + 6 patrones por línea **[medido]** |
| Espera deliberada del worker | 2,05 s | `tests/test_ui_progressive.py:test_activity_stops_on_cancel_and_shutdown` (línea 1443) | `compuerta.wait(2.0)` en el worker simulado **[fuente]** |
| Arranque/UI por test | 0,5 s aprox. | 21 fixtures `qapp` duplicados en 21 módulos | Coste de crear widgets y QApplication al ejecutar módulos por separado; en la suite completa se reutiliza la instancia **[medido]** |
| Ratón/tabla de teclas pura | 0,33 s / 242 tests | `tests/test_keybindings.py` | Contraejemplo: muchos tests no implican lentitud **[medido]** |

Distribución **[medido]**: 704 tests < 10 ms, 17 tests > 0,5 s, solo 2 > 1 s.
Los módulos más caros por tiempo agregado son `test_ui_help.py` (6,07 s / 65),
`test_media_library_terminology.py` (5,75 s / 4), `test_ui_progressive.py`
(4,36 s / 48), `test_ui_documented_features.py` (3,77 s / 77) y
`test_ui_key_inventory.py` (3,43 s / 63).

**Limitaciones:** todo se ha medido en macOS x86_64, Python 3.15.1, PySide6
6.12.1 y `QT_QPA_PLATFORM=offscreen`; en Linux el reparto de tiempos puede
cambiar. `--durations` no pudo completarse: **4 de 4 intentos** terminaron en
139, así que las duraciones provienen del plugin externo. Los CSV por módulo
contienen fases solapadas de los 3 intentos de `test_ui_tags.py`; se agregó la
duración máxima por `(test, fase)`, por lo que el ranking es orientativo y las
cifras de los tiers (una sola corrida cada uno) son la referencia fiable. No se
ha medido arranque en frío de la máquina ni ejecución paralela.

---

## 2. Diagnóstico

**Causa raíz 1 — fiabilidad, no velocidad.** La suite es útil y rápida para su
tamaño, pero el resultado no es reproducible: el informe preliminar ya localizó
la carrera en `MainWindow._wait_loader` / `_shutdown_background_work` (usa
`isRunning()`, que pasa a `False` antes de que el hilo worker termine) y la
recomendación pendiente es esperar con `wait()` (§ 5 del informe preliminar).
En esta sesión **[medido]**: la suite completa volcó al 94 % en la corrida con
plugin y terminó bien en la corrida de pared (46 s); con `--durations`, 4/4
volcados; `test_ui_tags.py` aislado, 3/3 volcados siempre en el mismo punto
(`test_filter_command_normalizes_case_and_substitutes`, vía `_bombear`).
Consecuencia: no hay un gate fiable y las herramientas estándar de medición
fallan justo cuando más se necesitan.

**Causa raíz 2 — coste concentrado en un guardrail.** El test terminológico
lee todo `src/` y `tests/` y aplica 108 comparaciones por línea. Es un test de
**migración ya cerrada** (su propio docstring fecha el cierre el 2026-12-06):
sigue teniendo valor como guardián, pero su coste es O(ficheros × líneas ×
patrones) y hoy representa el 12,7 % de la suite **[medido]**.

**Causa raíz 3 — controles que no pueden fallar.** Tres patrones se construyen
por concatenación y el segundo fragmento no es raw: `r"\blib" + "rary_path\b"`
produce `\\blibrary_path\x08`, donde `\b` es un **retroceso**, no un límite de
palabra **[fuente, verificado en ejecución]**. Afecta a `library_path`,
`photo_hash` y a `_HISTORIC_HASH_PATTERN` (la excepción que debería excluir las
67 apariciones históricas de `photo_hash`). El test pasa, pero esos tres
controles están muertos: daría igual que alguien reintrodujera esos nombres.

**Causa raíz 4 — reloj sin congelar.** En el tier puro, una corrida falló en
`test_export_is_deterministic_byte_to_byte` con diferencia en el byte 274
(`'7'` contra `'8'`). El test crea dos catálogos en memoria y compara JSON byte
a byte **[fuente]**; `Catalog._migrate_to_v4` siembra la etiqueta `fav` con
`datetime.now(UTC).replace(microsecond=0)` (`src/foto/storage/catalog.py:736`).
Si los dos catálogos se crean a caballo de un segundo, los `created_at`
difieren. Aislado pasó 3/3 y en la suite completa pasó; es una flakiness
dependiente del orden/tiempo **[hipótesis confirmada por el código, no
reproducida a voluntad]**.

**Valoración de la estrategia:** la arquitectura de testing es **adecuada en lo
esencial** — separación real entre 39 módulos puros (sin Qt ni pantalla) y 23 de
UI con `offscreen`, inyección de `FakeExtractor`/`FakeGeocoder`/`CountingHasher`
que eliminan red y `exiftool`, `tmp_path` e imágenes mínimas, y guardrails que
codifican reglas no negociables de `AGENT.md` (sin Qt en `core/`, documentación
sincronizada, regresiones de bugs). No hay ni un `skip`/`xfail`. Lo que falta es
operativo: markers/tiers, estabilización del worker, reloj controlado y una
revisión de los guardrails de migraciones cerradas.

**Prototipos probados sin tocar el repositorio:**

| Variante | Medición (call, 3 corridas) | Veredicto |
| --- | ---: | --- |
| Implementación actual | 5,64 / 5,85 / 5,97 s | Línea base |
| B: patrones precompilados una vez | 3,15 / 3,18 / 3,20 s | Aceptada como paso intermedio (−46 %), aún lenta |
| C: una regex alternada por línea con `finditer` | 0,37 / 0,38 / 0,39 s | **Aceptada** (−94 %); equivalencia verificada con 3 inyecciones sintéticas |
| Excluir el test lento del tier puro | 20,68 → 11,81 s | Dato para la decisión A6; no implica borrar el test |

La equivalencia del prototipo C se comprobó inyectando un identificador
retirado (`LIBRARY_SECTION`), un patrón y una línea limpia: original y prototipo
produjeron exactamente el mismo resultado en los tres casos **[medido]**.

---

## 3. Propuesta concreta por fases

### Fase A — Hacer que la suite dé un resultado fiable (impacto: gates estables)

**A.1 — Registrar tiers sin tocar 23 ficheros.**
En `tests/conftest.py`, `pytest_collection_modifyitems`: marcar con `ui` los
items cuyo módulo importa `PySide6` (misma detección AST ya usada en
`$TMP/split_tiers.py`) y con `slow` el test terminológico. En
`pyproject.toml`, bajo `[tool.pytest.ini_options]`, declarar
`markers = ["ui: …", "slow: …", "guardrail: …"]`. Con eso, `pytest -m "not ui"`
ejecuta los 859 tests puros y `pytest -m ui` los 501 de UI, sin listar ficheros
a mano. Se conserva `addopts = "-q"`; **no** se añaden dependencias.

**A.2 — Aislar `tests/test_ui_tags.py` hasta que se arregle la carrera.**
Mantener el módulo en el repositorio y documentar en `AGENT.md` § Tests que el
gate rápido es `pytest -m "not ui"` y que los 43 tests de `test_ui_tags.py` se
ejecutan en un job separado con reintento. Es una cuarentena **temporal y
visible**, no una eliminación; la Fase D la levanta. Requiere autorización
explícita porque cambia qué se considera «suite completa».

**A.3 — Congelar el reloj del test de exportación.**
En `src/foto/storage/catalog.py`, dar a `Catalog.open_in_memory` un parámetro
opcional `now: str | None = None` y pasarlo a `_migrate_to_v4` (línea 736),
manteniendo `datetime.now(UTC)` por defecto en producción. En
`tests/test_transfer_export.py`, `_seeded_catalog(now: str = NOW)` pasa el mismo
`NOW` a los dos catálogos de `test_export_is_deterministic_byte_to_byte`. No se
cambia el esquema ni el valor por defecto.

**Impacto esperado (fase A sola):** mismos 1360 tests y misma duración; el
gate rápido pasa de «1 de 2 corridas fiables» a 10/10 medibles, y desaparece el
fallo dependiente del segundo (hipótesis a verificar en § 4).

### Fase B — Baratar el guardrail terminológico (impacto: −5,5 s, −12 % de la suite)

**B.1 — Compilar una sola vez por línea.**
En `tests/test_media_library_terminology.py`,
`test_retired_identifiers_are_absent_from_source_and_tests`: construir al
importar `_COMBINED_IDS = re.compile("\\b(" + "|".join(RETIRED_IDENTIFIERS) + ")\\b")`
y `_COMBINED_PATTERNS` con grupos nombrados `p0…pN`, y sustituir los bucles
internos por `finditer(line)`. Se conservan exactamente las reglas `historic` y
`_LEGACY_READER_FILES` y el formato de `findings`. Es el prototipo C, medido en
0,38 s con equivalencia verificada (§ 2).

**B.2 — Reparar los tres patrones inertes junto con su excepción.**
En el mismo fichero, hacer raw los segundos fragmentos de
`RETIRED_PATTERNS` (`r"rary_path\b"`, `r"oto_hash\b"`) y de
`_HISTORIC_HASH_PATTERN`. **No basta con arreglar los principales**: sin arreglar
la excepción aparecerían 67 falsos positivos, todos en ficheros ya listados en
`_HISTORIC_SQL_FILES` **[medido]**; corregidos los tres, quedan **0 violaciones**
**[medido]**. Añadir una comprobación interna (`_PATTERN_SELF_CHECK`) que
verifique que cada patrón compilado coincide con una muestra sintética, para
que un guardrail muerto no vuelva a pasar desapercibido.

**B.3 — Decisión sobre su ubicación (no ejecutar sin autorización).**
Mantenerlo en pytest es recomendable: a 0,38 s el coste es insignificante y
sigue protegiendo contra reintroducciones. Alternativa descartada: moverlo a
`scripts/check_terminology.py`, que lo sacaría del gate pero también lo haría
invisible. Si se elige la alternativa, documentar el comando en `AGENT.md`.

**Impacto esperado (fase B sola):** suite de 46 s a ~41 s; el test pasa de
5,85 s a 0,38 s; tres controles muertos pasan a activos sin falsos positivos.

### Fase C — Podar duplicación y esperas fijas (impacto: −1 a −2 s y menos ruido)

**C.1 — Atajos: un contrato puro + un humo por contexto.**
`tests/test_ui_documented_features.py` tiene 12 funciones que generan 77 casos;
`test_documented_shortcuts_have_real_behavior` aporta 63 de ellos. La tabla
pura `tests/test_keybindings.py` ya cubre 242 combinaciones en 0,33 s y
`tests/test_ui_key_inventory.py` cubre 48 casos de despacho en widget/ventana.
Reducir los 63 casos de UI a un representante por contexto, conservando
`test_documented_commands_exist_in_command_table` y
`test_command_table_matches_the_documented_vocabulary`, que son los que
realmente comprueban el contrato documento↔código. **No eliminar** ninguna
tecla documentada: solo dejar de repetirla en tres capas.

**C.2 — Consolidar duplicados exactos.**
Unificar, conservando el contexto más específico:
`test_unknown_command_shows_an_error_without_raising` (`test_ui_documented_features.py`
y `test_ui_interaction.py`), `test_cli_rejects_the_retired_library_flag`
(`test_apple_library.py` y `test_cli.py`),
`test_invalid_config_propagates_config_error` (`test_media_library_resolution.py`
y `test_metadata_resolution.py`) y `test_option_supports_home_expansion`
(`test_config_resolution.py` y `test_metadata_resolution.py`). Los tres
`test_full_chain_from_v6` de `test_catalog_v8/v9/v10.py` **no** son duplicados:
cada uno comprueba una versión destino distinta; se conservan.

**C.3 — Sustituir la espera de 2 s por un handshake.**
En `tests/test_ui_progressive.py`, `test_activity_stops_on_cancel_and_shutdown`
(línea 1443): el worker simulado señala un `Event` de «entrado» y espera en un
`Event` de liberación; el test espera el primero, comprueba que la actividad
está activa y entonces libera. Se mantiene la aserción de idempotencia de
`_shutdown_background_work`. Objetivo medido: de 2,05 s a < 0,3 s.

**Impacto esperado (fase C sola):** 1360 → ~1290 tests, −1 a −2 s, y menos
solapamiento entre módulos. Riesgo medio: hay que verificar caso por caso que
el duplicado no ejercitaba un contexto diferente.

### Fase D — Condicionada: arreglar el `SIGSEGV` en la aplicación

Solo si las comprobaciones V1–V6 del informe preliminar confirman la causa.
Alcance: `src/foto/ui/app.py` (`_wait_loader`, `_shutdown_background_work`,
`_reload_filter`, `_cancel_filter`), sustituyendo `isRunning()` por `wait()`
con el criterio de aceptación de 0 fallos en 15 corridas. **Requiere
autorización explícita**; no entra en el prompt de ejecución de A–C.

---

## 4. Impacto estimado e hipótesis a medir

| Métrica | Hoy | Tras A | Tras A+B | Naturaleza |
| --- | ---: | ---: | ---: | --- |
| Pared de la suite (corrida válida) | 46 s | 46 s | ~41 s | Medida / Estimación |
| Corridas con exit 0 | 1/2 (0/4 con `--durations`) | 10/10 para el gate rápido | 10/10 para el gate rápido | Medida / Objetivo |
| `test_retired_identifiers_…` | 5,85 s | 5,85 s | 0,38 s | Medida (prototipo C) |
| Tier puro | 20,68 s (859 tests) | 20,68 s | 15,0 s estimados | Medida / Estimación |
| Test de exportación determinista | 1 fallo en 1 corrida de tier | 0 fallos esperados | 0 fallos esperados | Medida / Hipótesis |
| Tests totales | 1360 | 1360 | 1360 | Medida (B no quita tests) |

**Protocolo de medición:** 10 repeticiones por variante, reportar mediana y
p95 (nunca solo el mínimo), mismas condiciones de plataforma y `offscreen`, medir el
tier puro y la suite completa por separado, y comparar siempre contra las
cifras medidas de § 1, no contra las estimaciones de esta tabla. Para el test
terminológico, 3 repeticiones con `--durations=2` bastan por su baja varianza
(5,64–5,97 s).

| Hipótesis | Cómo medir | Criterio para aceptarla |
| --- | --- | --- |
| H1: el coste es O(líneas × patrones) | Repetir el prototipo C en el repo | Mediana ≤ 0,5 s con los mismos 4 tests pasando |
| H2: los 2 s de `wait` son evitables | Cambiar a handshake y medir con `--durations` | ≤ 0,3 s y la misma aserción de idempotencia |
| H3: el fallo de export es el reloj | 20 corridas del tier puro con reloj fijo | 0 fallos; sin el arreglo, reproducible al forzar un cambio de segundo |
| H4: los markers hacen el gate estable | 10 × `pytest -m "not ui"` | 10/10 exit 0, mediana ≤ 15 s |
| H5: reparar patrones no rompe nada | Ejecutar el test tras arreglar los 3 patrones | 0 violaciones en el árbol actual (ya medido) y self-check activo |

---

## 5. Criterios de aceptación

1. `QT_QPA_PLATFORM=offscreen uv run pytest -m "not ui"`: **10/10 exit 0**,
   mediana ≤ 15 s y p95 ≤ 18 s.
2. Suite completa: 10/10 exit 0 **si se autoriza la Fase D**; si no, queda
   documentado el job separado para `test_ui_tags.py` y su reintento, sin
   presentar el gate rápido como «suite completa».
3. `pytest --durations=2 tests/test_media_library_terminology.py`: problema
   ≤ 0,5 s y los 4 tests pasan; inyecciones sintéticas de los 6 patrones
   detectadas por igual (equivalencia ya verificada en § 2).
4. `test_export_is_deterministic_byte_to_byte`: 20/20 corridas en verde con
   reloj fijo; el valor por defecto de `Catalog.open_in_memory` sigue siendo
   la hora real.
5. `uv run pytest` y `uv run ruff check .` completos (ruff pasa hoy: *All
   checks passed!*); sin dependencias nuevas; sin tocar originales, ADRs ni el
   esquema del catálogo; sin `skip`/`xfail` nuevos.

---

## 6. Decisiones cerradas y abiertas

| # | Decisión | Elección | Consecuencia |
| --- | --- | --- | --- |
| 1 | ¿Borrar tests por ser «viejos»? | No | Los `test_catalog_v6…v10` y `test_current_behavior_v1` comprueban la cadena de migraciones: se conservan |
| 2 | ¿Añadir `pytest-xdist` o paralelizar la UI? | No | Nueva dependencia y empeoraría la carrera de hilos ya conocida |
| 3 | ¿Dependencias nuevas para congelar el reloj? | No | Parámetro opcional en `open_in_memory`, sin `freezegun` |
| 4 | ¿Arreglar la app dentro de este trabajo? | Solo con autorización | Fase D queda fuera del prompt de ejecución de A–C |

**Abiertas con recomendación:**

- **Ubicación del guardrail terminológico.** Recomendación: mantenerlo en
  pytest optimizado (B.1); alternativa descartada: script externo, porque saca
  la comprobación del gate.
- **Cuarentena de `test_ui_tags.py`.** Recomendación: sí, temporal y
  documentada en `AGENT.md`, con job separado; se levanta al cerrar la Fase D.
- **Reducción de los 63 casos de atajos documentados.** Recomendación: sí,
  un representante por contexto, conservando intactos el contrato puro y el
  inventario de widget; verificar antes que no se pierde ninguna tecla.
- **Arreglo del worker.** Recomendación: ejecutar primero las comprobaciones
  V1–V6 del informe preliminar y después la Fase D; es la única forma de dar la
  suite por estable.

---

## 7. Riesgos y mitigaciones

| Riesgo | Mitigación | Cómo se verifica |
| --- | --- | --- |
| La cuarentena oculte una regresión real en `test_ui_tags.py` | Job separado con reintento y registro visible en `AGENT.md`; se levanta al arreglar la app | Número de ejecuciones del job separado en cada corrida |
| La regex combinada cambie semántica (lookbehind, groups) | Prototipo C equivalente en 3 inyecciones sintéticas + self-check de patrones | § 2 y test B.2 |
| Al reparar patrones aparezcan falsos positivos | Reparar también `_HISTORIC_HASH_PATTERN`; ya medido 0 violaciones con los 3 corregidos | Ejecución del test sobre el árbol actual |
| Cambiar la firma de `open_in_memory` afecte a llamadores | Parámetro opcional con valor por defecto igual al actual | `uv run pytest` completo |
| Podar casos de atajos elimine una tecla documentada | Conservar los tests de contrato y comparar el inventario de teclas antes/después | `test_documented_commands_exist_in_command_table` y `test_keybindings.py` |
| Mediciones contaminadas por corridas simultáneas | No paralelizar; 3 o 10 repeticiones secuenciales; mediana y p95 | Protocolo de § 4 |

---

## 8. Orden de ejecución recomendado

1. **A.1 + A.3** → nuevo prompt `prompts/ejecutar-auditoria-tests-fase-a.md`.
   Marca los tiers sin tocar 23 ficheros y elimina la flakiness del reloj;
   es lo que hace medible todo lo demás.
2. **A.2** (cuarentena documentada de `test_ui_tags.py`) en el mismo prompt,
   solo si se autoriza: deja un gate rápido fiable mientras tanto.
3. **B.1 + B.2** como quick win: **−5,5 s medidos** y tres controles muertos
   reparados. Aquí se cumple el objetivo de duración.
4. **C.1 + C.2 + C.3** como quick wins finales; volver a medir antes de
   decidir sobre la Fase D.
5. **Fase D** (el `SIGSEGV`) en un prompt separado, con la autorización
   explícita y los experimentos V1–V6 del informe preliminar.

**Qué no refactorizar ahora:** no borrar los tests de migración v6–v10, no
migrar widgets ni añadir capas MVC, no paralelizar pytest, no añadir
dependencias para el reloj, y no tocar `src/foto/ui/app.py` sin la
autorización de la Fase D.

---

## 9. Entregable

Este fichero queda como registro de la investigación; los pasos se ejecutan
**únicamente** mediante prompts de ejecución que lo citan por número de
sección. El informe no modifica código y no se convierte en registro de tareas
ejecutadas.

Los artefactos de medición (plugin `timing_plugin.py`, CSV, `analyze.py`,
`static_audit.py`, `split_tiers.py`, prototipos B y C y `equivalence.py`) están
fuera del repositorio y el sistema puede borrarlos:

```
/private/var/folders/qs/gg68y96s39vfxkj7bhy6bdt80000gn/T/opencode/foto-test-audit/
```

Las cifras esenciales están reproducidas en § 1 y § 2 para que el informe
siga siendo autosuficiente cuando ese directorio desaparezca.
