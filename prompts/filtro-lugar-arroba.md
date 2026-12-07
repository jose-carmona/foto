# Informe — Prefijo de lugar en `:filter`: de `%` a `@`

> **Plantilla de investigación y planificación.** Este documento **no ejecuta
> código**: produce evidencia, decisiones y un plan concreto que un prompt de
> ejecución (`_plantilla-ejecucion.md`) convertirá en tareas. Leer `AGENT.md` y
> `README.md` antes de empezar.

- **Fecha:** 2026-12-07
- **Cierre de decisiones:** 2026-12-07 (§ 6). D1 cerrada: sustitución limpia, sin
  alias. D2–D5 confirmadas tal como se recomendaban.
- **Ámbito:** `src/foto/core/filter_query.py`, `src/foto/storage/filter_sql.py`,
  `src/foto/storage/tags.py`, `src/foto/ui/{commands,window,help}.py`,
  `src/foto/resources/ayuda.md`, `docs/diseno-ui.md`, `README.md`,
  `scripts/bench_arranque.py`, `tests/{test_filter_query,test_filter_query_sql,
  test_catalog_system_tag_filter,test_ui_documented_features,test_ui_help}.py`
  y los prompts históricos que documentan el lenguaje (estado `556a1e4e`,
  2026-12-07).
- **Estado:** informe / propuesta con **decisiones cerradas** (§ 6). No se ha
  modificado código de la aplicación. No se han tocado originales, catálogos,
  ADRs ni esquema.
- **Objetivo:** sustituir el prefijo `%` por `@` como marcador de **lugar** en el
  argumento de `:filter`, conservando exactamente la semántica actual: mismo AST
  (`LocationTerm`), mismas columnas `place_*`, mismo plegado de acentos, mismos
  offsets de error y sin red. Umbral verificable: `parse_filter("@madrid")` debe
  devolver `LocationTerm("madrid")` y compilar al **mismo** fragmento SQL y lista
  de parámetros que hoy produce `parse_filter("%madrid")`; 0 regresiones en la
  suite; 0 dependencias nuevas; 0 ocurrencias de `%lugar` / `%madrid` en fuentes
  vivas (código, ayuda, guía de UI y README). D1 cerrada: `%madrid` deja de ser
  válido y debe dar `FilterSyntaxError` con offset `0`.
- **Relacionado:** ADR 0006 y su enmienda del 2026-11-29 (filtro SQL), ADR 0005
  (geocodificación y columnas `place_*`), `prompts/filtro-lenguaje-consultas.md`
  (diseño del lenguaje), `prompts/ejecutar-filter-gramatica.md`,
  `prompts/ejecutar-filter-sql.md` y `prompts/ejecutar-filter-ui.md` (prompts de
  ejecución ya cerrados), `_plantilla-investigacion-planificacion.md` y
  `_plantilla-ejecucion.md`.

> **Reglas de este tipo de prompt:** distinguir siempre lo **medido** de la
> **hipótesis** y de la **propuesta**; toda cifra lleva un comando reproducible
> y las decisiones pendientes llevan recomendación. Sin tocar originales ni la
> biblioteca del dueño, sin dependencias nuevas, sin commits ni pushes.

---

## 0. Misión / resumen ejecutivo

Hoy `%` tiene **dos sentidos distintos** en el mismo repositorio. Como prefijo
de usuario es el marcador de lugar del lenguaje de `:filter`: el tokenizador lo
reconoce en `core/filter_query.py:_tokenize` (`elif char in "#%":`) y lo convierte
en `LocationTerm`. Como detalle interno es el comodín de `LIKE` en
`storage/filter_sql.py:_like_term` (`"%…%"`, con escape de `\`, `%` y `_`), además
de los formatos `%s` / `%(levelname)s` de logging. El primer sentido es el que se
quiere cambiar; los otros dos **no** deben tocarse.

El cambio es por tanto quirúrgico: un único punto de decisión sintáctica en el
parser, cuatro textos visibles y los literales de los tests. El compilador SQL es
agnóstico al carácter porque consume el AST (`LocationTerm`), no la cadena
original: si el AST es idéntico, la SQL y los parámetros son idénticos y no hay
nada que medir de rendimiento. `@` no está usado hoy como token ni como tecla en
la UI, por lo que no hay colisión conocida.

| ID | Hallazgo / palanca | Tipo | Prioridad | Esfuerzo | Riesgo |
| --- | --- | --- | --- | ---: | --- |
| A1 | El prefijo de lugar se decide en **un solo sitio**: `core/filter_query.py:_tokenize`, `elif char in "#%":` (l. 110) y `term = TagTerm(name) if char == "#" else LocationTerm(name)` (l. 134) | Feature | P0 | XS | Bajo |
| A2 | `%` vuelve a aparecer como comodín `LIKE` en `storage/filter_sql.py:_like_term` (l. 89–96) y en logging: un reemplazo global rompería el escape D7 y los mensajes | Riesgo de alcance | P0 | S | Alto |
| A3 | El compilador ya es prefijo-agnóstico: `filter_sql.py:_compile_node`, rama `LocationTerm` (l. 125–128), usa `_LOCATION_COLUMNS` sin mirar la cadena original | Feature | P0 | XS | Bajo |
| A4 | Textos vivos con `%lugar`: `LocationTerm` (docstring l. 26), `ayuda.md` (l. 88, 94), `docs/diseno-ui.md` (l. 345), `README.md` (l. 113) | Documentación | P0 | XS | Medio |
| A5 | Literales de test y benchmark: `test_filter_query.py` (l. 45, 54, 63), `test_filter_query_sql.py` (l. 40–43, 100), `test_catalog_system_tag_filter.py` (l. 333), `scripts/bench_arranque.py` (l. 543) | Corrección de tests | P0 | S | Medio |
| A6 | El contrato docs ↔ `COMMANDS` se comprueba en `test_ui_documented_features.py:test_documented_commands_exist_in_command_table` y `test_command_table_matches_the_documented_vocabulary`; la descripción de `filter` no nombra el prefijo, pero los ejemplos de ayuda sí | Contrato | P1 | S | Medio |
| A7 | `@` no colisiona hoy con comandos, atajos ni documentación (búsquedas en `src/foto/ui/` y `docs/diseno-ui.md`: solo decoradores Python) | Verificación | P1 | XS | Bajo |
| A8 | El filtro es solo de sesión: `parse_filter("off")` devuelve `None` y nada se persiste en catálogo ni config; no hay datos que migrar | Decisión | P1 | XS | Bajo |

**Regla de trabajo:** D1 ya está cerrada (§ 6): sustitución limpia, sin alias →
cambiar el tokenizador → actualizar textos vivos y literales de test en el mismo
prompt de ejecución → verificar con pytest y `rg`; no reescribir el compilador
SQL, no tocar los prompts históricos y no intentar un `sed` global de `%` a `@`.
Los IDs son etiquetas; la prioridad real es la columna `Prioridad`.

---

## 1. Estado actual, evidencia y método

**Método:** revisión estática del árbol en `556a1e4e` (2026-12-07), ejecución de
la gramática pura en un intérprete sin modificar ficheros, `pytest
--collect-only` y ejecución de un subconjunto de 5 ficheros de test. **No se ha
perfilado** una biblioteca real ni se ha corrido el benchmark: el cambio es
sintáctico y no hay hipótesis de rendimiento que medir.

**Comandos reproducibles:**

```sh
cd /Users/jose/wrk/foto
git status --short
git log -1 --format='%H %ad %s' --date=short
rg -n '%lugar|%madrid|%malaga|char in "#%"' \
  src tests docs README.md scripts prompts
rg -n '@' src/foto/ui docs/diseno-ui.md
QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q 2>&1 \
  | awk '/^tests\/.*: [0-9]+$/ {s+=$NF} END {print "tests colectados:", s}'
QT_QPA_PLATFORM=offscreen uv run pytest -q \
  tests/test_filter_query.py tests/test_filter_query_sql.py \
  tests/test_catalog_system_tag_filter.py \
  tests/test_ui_documented_features.py tests/test_ui_help.py
PYTHONPATH=src .venv/bin/python -c "
from foto.core.filter_query import parse_filter, FilterSyntaxError
for t in ['%madrid', '@madrid', '#madrid']:
    try: print(t, '->', parse_filter(t))
    except FilterSyntaxError as e: print(t, '->', str(e), '| offset', e.offset)
"
```

**Línea base medida:**

| Métrica | Valor | Condición |
| --- | ---: | --- |
| Árbol de trabajo | limpio | `git status --short` vacío |
| Commit revisado | `556a1e4e` | 2026-12-07 |
| Tests colectados | 1358 | `pytest --collect-only -q`, `556a1e4e` |
| Subconjunto relevante | 176 en verde | 5 ficheros, `QT_QPA_PLATFORM=offscreen` |
| `parse_filter("%madrid")` | `LocationTerm(name='madrid')` | intérprete, sin catálogo |
| `parse_filter("@madrid")` | `FilterSyntaxError: término vacío en la posición 0`, offset `0` | ídem: hoy `@` no es prefijo |
| Puntos de decisión del prefijo en el parser | 1 | `filter_query.py:_tokenize`, l. 110 y 134 |
| Textos vivos con `%lugar` / `%madrid` | 4 | docstring + ayuda (×2) + guía + README (el docstring y 3 documentos) |
| Usos de `@` como token de UI | 0 | `@` solo en decoradores Python |

**Desglose / evidencia principal:**

| Operación | Origen (`fichero.py:function`) | Detalle |
| --- | --- | --- |
| Reconocer el prefijo | `src/foto/core/filter_query.py:_tokenize` (l. 110) | `elif char in "#%":`; cualquier otro carácter cae en `raise FilterSyntaxError("término vacío…")` (l. 137) |
| Elegir el tipo de término | `src/foto/core/filter_query.py:_tokenize` (l. 134) | `TagTerm(name) if char == "#" else LocationTerm(name)` |
| Normalizar el nombre | `src/foto/storage/tags.py:normalize_filter_term` (l. 130–137) | NFC + `casefold` + colapso de espacios y plegado de acentos; independiente del prefijo |
| Compilar a SQL | `src/foto/storage/filter_sql.py:_compile_node` (l. 125–128) | `OR` de `_like` sobre `_LOCATION_COLUMNS` (l. 32–39); nunca ve el carácter original |
| Comodín *interno* | `src/foto/storage/filter_sql.py:_like_term` (l. 89–96) | `%` + `term` + `%` con escape de `\`, `%`, `_`; **no** es el prefijo de lugar |
| Ayuda integrada | `src/foto/ui/help.py:_help_markdown` (l. 75–83) | lee `resources/ayuda.md`; el texto del lenguaje está en l. 88–96 |
| Despacho del comando | `src/foto/ui/window.py:PhotoWindow._handle_filter_command` (l. 2128–2151) | recibe la cadena y delega en `parse_filter`; no conoce el prefijo |
| Vocabulario de comandos | `src/foto/ui/commands.py:COMMANDS` (l. 24–25) | `"filtrar medios (:filter <expresión>)"`: no incluye `%`, no requiere cambio |
| Contrato de documentación | `tests/test_ui_documented_features.py` (l. 262–285) | exige que todo comando documentado esté en `COMMANDS` y viceversa |
| Literales de test | `tests/test_filter_query.py` (l. 45, 54, 63), `tests/test_filter_query_sql.py` (l. 40–43, 100), `tests/test_catalog_system_tag_filter.py` (l. 333) | solo los que usan `%` como **prefijo**; los `%` de D7 son comodín y se conservan |
| Benchmark | `scripts/bench_arranque.py` (l. 543) | `parse_filter("%malaga")`; actualizar a `@malaga` para seguir midiendo lo mismo |

**Limitaciones:** no se ha ejecutado `scripts/bench_arranque.py` con una
biblioteca real; no se han medido latencias (el cambio no afecta a la SQL); no se
han probado rutas con `@` en el sistema de ficheros ni se ha verificado el
comportamiento del render de ayuda con el nuevo glifo más allá de ser ASCII. Los
prompts históricos se citan como contexto, no como fuente de verdad.

---

## 2. Diagnóstico

La cadena causal es corta. `%` se usa con dos significados en el mismo
repositorio; por eso una sustitución textual global sería incorrecta y peligrosa.
El significado que se quiere cambiar vive en un solo `elif` del tokenizador: todo
lo demás (AST, compilación SQL, ejecución en la UI) consume `LocationTerm` y es
indiferente al carácter. Como consecuencia, el riesgo no está en la semántica del
filtro sino en el **alcance**: tocar `filter_sql.py:_like_term`, los tests D7 o
los formatos de logging cambiaría comodines y mensajes sin ningún beneficio.

Síntomas esperados si se hiciera el cambio solo en el parser: los tests con
`%madrid` fallarían con `FilterSyntaxError`, y la ayuda, la guía y el README
seguirían enseñando una sintaxis que la aplicación ya no acepta. Los prompts de
ejecución cerrados quedarían con `%lugar` en su texto, pero son registros
históricos: no se reescriben (ver D4).

**Prototipos probados sin tocar el repositorio:**

| Variante | Medición | Veredicto |
| --- | --- | --- |
| `parse_filter("%madrid")` | `LocationTerm(name='madrid')` | línea base, ejecutada |
| `parse_filter("@madrid")` hoy | `FilterSyntaxError: término vacío en la posición 0`, offset `0` | ejecutada; confirma que `@` está libre |
| `parse_filter("@")` hoy | mismo error, offset `0` | ejecutada; el mensaje de error no necesita cambiar |
| Añadir `@` al conjunto del tokenizador | — | **hipótesis** no ejecutada: debe dar el mismo AST que `%madrid`; se valida en los criterios de aceptación |

---

## 3. Propuesta concreta por fases

> Cada punto indica **fichero, función y cambio exacto**. Las fases condicionadas
> se marcan como tal y exigen autorización explícita.

### Fase A — Gramática y tests (impacto esperado: la nueva sintaxis funciona)

**A.1 — Prefijo en el tokenizador.**
En `src/foto/core/filter_query.py`, `_tokenize` (l. 110): sustituir `elif char in "#%":`
por `elif char in "#@":`. La rama de selección de tipo (l. 134,
`TagTerm(name) if char == "#" else LocationTerm(name)`) **se conserva tal cual**:
`#` sigue siendo etiqueta y `@` pasa a ser lugar. La rama `else` (l. 137) sigue
gobernando los caracteres no reconocidos, con el mismo mensaje y offset. D1
cerrada el 2026-12-07: no se conserva `%` como alias, por lo que `%madrid` cae en
esa rama `else` con `FilterSyntaxError` en offset `0`.

**A.2 — Docstring del tipo.**
En `src/foto/core/filter_query.py`, `LocationTerm` (l. 26): `Lugar %lugar` →
`Lugar @lugar`. Es el único texto visible del propio módulo que nombra el prefijo.

**A.3 — Tests puros de la gramática.**
En `tests/test_filter_query.py`: l. 45, 54 y 63 pasan a `@madrid`, `@Málaga` y
`@"nueva york"`. Añadir un test de no regresión: `parse_filter("@madrid") ==
LocationTerm("madrid")` y `parse_filter("%madrid")` levanta `FilterSyntaxError`
con offset `0` (D1: retirada total, sin alias). Comprobar también que
`parse_filter("@")` mantiene `offset == 0`.

**A.4 — Tests de compilación y de catálogo.**
En `tests/test_filter_query_sql.py`: actualizar solo los literales con prefijo
de lugar (l. 40 docstring, l. 41–43 llamadas, l. 100) y congelar el fragmento
resultante para compararlo contra el baseline de `%madrid`. **No tocar** los
`%` de los l. 58, 63–84 ni los de `test_compile_never_interpolates_user_text`:
son comodines `LIKE` de D7. En `tests/test_catalog_system_tag_filter.py` (l. 333),
`parse_filter("%malaga")` → `parse_filter("@malaga")`.

**A.5 — Benchmark.**
En `scripts/bench_arranque.py` (l. 543), `parse_filter("%malaga")` →
`parse_filter("@malaga")`; el resto del banco y la foto con acento en
`place_city` (l. 535–537) se conservan.

**Impacto esperado (fase A sola):** `parse_filter("@madrid")` produce el mismo
AST que el baseline; la SQL de `compile_filter` es byte a byte la misma; la
latencia no cambia porque no cambia la consulta.

### Fase B — Textos visibles y contrato de documentación

**B.1 — Ayuda integrada.**
En `src/foto/resources/ayuda.md` (l. 88 y 94): `%lugar` → `@lugar` y
`:filter #playa %madrid` → `:filter #playa @madrid`. Es la fuente única que lee
`ui/help.py:_help_markdown`; no hay que tocar el render.

**B.2 — Guía de interfaz.**
En `docs/diseno-ui.md`, § «Lenguaje de consulta» (l. 345): `%lugar` → `@lugar`.
El texto de la tabla de comandos (l. 334) no nombra el prefijo y se conserva.

**B.3 — README.**
En `README.md` (l. 113): `%<lugar>` → `@<lugar>`.

**B.4 — Verificación del contrato, sin cambio de código.**
`tests/test_ui_documented_features.py` comprueba que `COMMANDS` y la
documentación siguen coincidiendo; `ui/commands.py` no necesita cambio porque su
descripción no incluye el prefijo. No añadir el carácter a la tabla de comandos:
`_command_names` separa celdas con `,` y `/` (ver `docs/diseno-ui.md`, l. 340–341).

**Impacto esperado (fase B sola):** 0 ocurrencias de `%lugar` / `%madrid` en
fuentes vivas; la ayuda enseña la sintaxis que el parser acepta.

### Fase C — No autorizada: alias temporal de `%`

D1 se cerró el 2026-12-07 en favor de la sustitución limpia: esta fase **no se
ejecuta** y no se incluye en el prompt de ejecución de A y B. Su alcance
hipotético (mantener `%` como prefijo aceptado con aviso en la barra de estado o
documentarlo como obsoleto) queda registrado solo como alternativa descartada.
Coste que se evita: dos sintaxis vivas, más tests y más texto de ayuda. Reabrirla
exigiría una decisión nueva en § 6, no una interpretación de este informe.

---

## 4. Impacto estimado e hipótesis a medir

| Métrica | Hoy | Tras A | Tras A+B | Naturaleza |
| --- | ---: | ---: | ---: | --- |
| AST de `@madrid` | error, offset `0` | `LocationTerm("madrid")` | igual | Medido (hoy) / Estimación (tras A) |
| SQL compilada para el lugar | baseline con `%` | idéntica | idéntica | Estimación (se verifica comparando fragmentos) |
| Tests del subconjunto | 176 en verde | 176 en verde | 176 en verde | Medido (hoy) / Estimación |
| Tests totales colectados | 1358 | 1358 | 1358 | Medido (hoy) / Estimación |
| `%lugar` / `%madrid` en fuentes vivas | 4 textos + literales de test | solo tests/bench pendientes | 0 | Medido (hoy) / Estimación |
| Latencia de `:filter @madrid` | no medida | sin cambio esperado | sin cambio esperado | Hipótesis, no medir sin catálogo real |

**Protocolo de medición:** no hace falta benchmark para decidir: el criterio es
la igualdad del AST y del fragmento SQL. Si se decide medir, `uv run pytest` y
`scripts/bench_arranque.py` con el mismo número de repeticiones y catálogo
sintético, reportando mediana y p95 y comparando siempre contra cifras medidas,
nunca contra las estimaciones de este informe.

| Hipótesis | Cómo medir | Criterio para aceptarla |
| --- | --- | --- |
| `@` no colisiona con atajos ni comandos | `rg -n '@' src/foto/ui docs/diseno-ui.md` y suite de UI en verde | 0 usos de `@` como tecla o comando; sin fallos |
| El cambio no altera la SQL ni el escape D7 | comparar `compile_filter(parse_filter("@madrid"))` con el fragmento baseline y correr `test_filter_query_sql.py` | fragmento y parámetros idénticos; tests D7 en verde |
| Los registros históricos quedan intactos | `git diff --name-only` tras la ejecución | ningún `prompts/*.md` previo ni `docs/adr/*.md` en la lista |

---

## 5. Criterios de aceptación

1. `parse_filter("@madrid") == LocationTerm("madrid")` y
   `compile_filter(parse_filter("@madrid"))` devuelve exactamente el mismo
   `(fragmento, parámetros)` que el baseline medido con `%madrid`.
2. `parse_filter("%madrid")` levanta `FilterSyntaxError` con mensaje «término
   vacío en la posición 0» y `offset == 0` (D1: retirada total, sin alias).
3. El carácter `%` sigue siendo el comodín de `LIKE` y se escapa en
   `_like_term`: `tests/test_filter_query_sql.py` en verde, incluidos
   `test_compile_text_escapes_like_wildcards` y
   `test_compile_never_interpolates_user_text`.
4. 0 ocurrencias de `%lugar` / `%madrid` en `src/`, `docs/diseno-ui.md`,
   `README.md`, `tests/` y `scripts/`; los prompts históricos y los ADRs no
   aparecen en `git diff --name-only` (D4).
5. `uv run pytest` y `uv run ruff check .` completos; sin dependencias nuevas;
   sin tocar originales, ADRs ni esquema del catálogo.

---

## 6. Decisiones cerradas (2026-12-07)

No queda ninguna decisión abierta en este informe. D1 se cerró a favor de la
sustitución limpia y D2–D5 se confirman tal como se recomendaban. La Fase C
(alias temporal de `%`) queda **no autorizada**: no forma parte del prompt de
ejecución y solo podría reabrirse con una decisión nueva.

| # | Decisión | Cierre (2026-12-07) | Alternativa descartada / consecuencia |
| --- | --- | --- | --- |
| D1 | ¿Se conserva `%` como prefijo admitido en `:filter`? | **Retirada total, sin alias.** `@` sustituye a `%` en un solo corte; `%madrid` da `FilterSyntaxError` con offset `0` | Descartado: alias permanente (doble sintaxis y más documentación) y alias temporal con aviso (Fase C, coste de dos sintaxis vivas). Consecuencia: el historial de la línea de comandos de la sesión con `%madrid` deja de funcionar; es solo de sesión y no se persiste (A8) |
| D2 | `%` en `filter_sql.py:_like_term` y en logging | **No tocar** | Cambiarlo rompería el escape D7 y los mensajes; evita el riesgo A2 |
| D3 | `LocationTerm`, `_LOCATION_COLUMNS`, plegado de acentos y «sin red» | **No tocar** | La semántica del filtro por lugar no cambia; ADR 0005 queda intacto |
| D4 | Prompts de ejecución cerrados y ADRs con `%lugar` en el texto | **No reescribirlos** | Son registro histórico; el cambio se documenta en este informe y en el nuevo prompt de ejecución |
| D5 | Vehículo de ejecución | **Nuevo `prompts/ejecutar-filter-lugar-arroba.md`**, que cita § 3 y § 5 de este informe | No se reabren `ejecutar-filter-gramatica.md` ni `ejecutar-filter-sql.md` |

**Nota de cierre (2026-12-07):** D1 fija el `elif` de A.1 y los criterios 1–2 de
aceptación; D2 y D3 fijan el alcance (A y B, sin tocar SQL); D4 y D5 fijan qué
se documenta y cómo se ejecuta. Las cifras de § 4 siguen siendo estimaciones a
verificar con los comandos de § 1, no resultados de este informe.

---

## 7. Riesgos y mitigaciones

| Riesgo | Mitigación | Cómo se verifica |
| --- | --- | --- |
| Reemplazo global `%` → `@` corrompe el comodín `LIKE` y los formatos de logging (A2) | Alcance explícito por fichero y línea; prohibido `sed -i 's/%/@/g'` | `test_compile_text_escapes_like_wildcards` y `rg -n '%' src/foto/storage/filter_sql.py` |
| Tests con literales `%` fallan (A5) | Actualizar solo los usos como prefijo, no los comodines | Los 176 tests del subconjunto en verde |
| Documentación desincronizada de la sintaxis (A4, A6) | A.2 + B.1–B.3 en el mismo prompt de ejecución | búsqueda de `%lugar` y `%madrid` con `rg` (comandos de § 1) y tests de contrato docs ↔ `COMMANDS` |
| Historial de comandos con `%madrid` deja de funcionar | D1 cerrada: retirada total sin alias; es solo de sesión (A8) y no se persiste | Criterio 2: `FilterSyntaxError` con offset `0` |
| `@` pudiera tener significado en rutas o texto libre | Comprobar que `_tokenize` solo reacciona a `@` **al inicio de un término**; `/texto/` se tokeniza antes (rama `"/"`, l. 100–109) y no se toca | `test_parse_filter_locations_and_text` y `test_compile_text_escapes_like_wildcards` |

---

## 8. Orden de ejecución recomendado

1. **A.1 + A.2 + A.3 + A.4 + A.5** → nuevo prompt de ejecución
   `prompts/ejecutar-filter-lugar-arroba.md` (D5). D1 ya está cerrada en § 6:
   `@` sustituye a `%` y `%madrid` debe fallar con offset `0`.
2. **B.1 + B.2 + B.3**, en el mismo prompt de ejecución. B.4 es solo verificación.
3. Verificar con los comandos de § 1. La **Fase C no se ejecuta**: D1 la cerró
   como alternativa descartada; cualquier reapertura exige una decisión nueva.

**Qué no refactorizar ahora:** no tocar `storage/filter_sql.py` ni el escape D7;
no migrar a FTS5; no renombrar `LocationTerm` ni `_LOCATION_COLUMNS`; no unificar
el filtro con `:sort location`; no reabrir la gramática de `#`, `/`, AND/OR ni
los offsets de error; no reescribir ADRs ni prompts cerrados; no añadir una
capa de compatibilidad (D1 cerrada: Fase C no autorizada).

---

## 9. Entregable

Este fichero queda como registro de la investigación. Los pasos se ejecutan
**únicamente** mediante el prompt de ejecución que lo cita por número de sección
(§ 3 y § 5); el informe no se convierte en registro de tareas ejecutadas.
