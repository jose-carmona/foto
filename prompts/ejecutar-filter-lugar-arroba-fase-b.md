# Prompt — Ejecutar Fase B: textos visibles y contrato de documentación (`@` en `:filter`)

> Prompt autocontenido y ejecutable por un agente. Cubre **solo** las tareas
> **B.1–B.4** del informe [`filtro-lugar-arroba.md`](filtro-lugar-arroba.md)
> (§§ 0, 1, 3 «Fase B», 4, 5, 6, 7, 8 y 9). Parte de que D1–D5 están
> **cerradas** desde el 2026-12-07 (§ 6 del informe): D1 = retirada total de `%`
> sin alias (por eso `%madrid` debe dar `FilterSyntaxError` con offset `0`); D2 =
> no tocar el comodín `LIKE` ni el logging; D3 = no tocar el AST, las columnas
> `place_*`, el plegado de acentos ni «sin red»; D4 = no reescribir prompts ni
> ADRs históricos; D5 = el vehículo es un prompt nuevo que cita § 3 y § 5.
> Parte también de que la **Fase A ya está ejecutada** y registrada en
> [`ejecutar-filter-lugar-arroba-fase-a.md`](ejecutar-filter-lugar-arroba-fase-a.md)
> (commit `7bcdfcd8226296001204e40dae64623e9fa9d8aa`, «cambia el prefijo de
> lugar de % a @ en :filter»): `_tokenize` ya reconoce `@`, el docstring de
> `LocationTerm` ya dice `@lugar`, los literales de tests y del benchmark ya
> migraron y la SQL quedó congelada byte a byte. Siguiendo la convención del
> repositorio, esta es la **entrega de la Fase B**; la Fase C (alias temporal)
> queda no autorizada. **No reescribas ese contrato: este prompt lo consume y lo
> extiende.**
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
| S1 | B.1: prefijo `@` en la ayuda integrada (`src/foto/resources/ayuda.md`) | Hecho 2026-12-07 |
| S2 | B.2: prefijo `@` en la guía de interfaz (`docs/diseno-ui.md`) | Hecho 2026-12-07 |
| S3 | B.3: prefijo `@` en el roadmap del `README.md` | Hecho 2026-12-07 |
| S4 | B.4: contrato docs ↔ `COMMANDS`, suite completa, `ruff` y reporte | Hecho 2026-12-07 |

---

## 0. Misión

Estado medido en este árbol (2026-12-07, tras la Fase A; verificado con los
comandos de § 1):

| Operación | Coste / valor medido | Dónde ocurre hoy |
| --- | ---: | --- |
| Commit de partida | `7bcdfcd` (Fase A aplicada) | `git log -1` |
| Tests colectados | 1360 | `QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q` |
| `parse_filter("@madrid")` | `LocationTerm(name='madrid')` | Fase A, `core/filter_query.py:_tokenize` |
| `parse_filter("%madrid")` | `FilterSyntaxError`, «término vacío en la posición 0», offset `0` | Fase A, rama `else` del tokenizador |
| SQL de `@madrid` | 2828 caracteres, `sha256=83789ea78e78cd2f0ffa5b48e461621152bd07567c6558b70064afc12a1979b8`, `['%madrid%']` × 6 | sin cambios en B; baseline de la Fase A § 6 |
| Textos vivos que aún enseñan `%` como prefijo | 4 | `ayuda.md` l. 88 y 94; `docs/diseno-ui.md` l. 345; `README.md` l. 113 |
| Descripción de `filter` en `COMMANDS` | 0 menciones del prefijo | `src/foto/ui/commands.py:COMMANDS`: no requiere cambio |
| Usos de `@` como tecla o comando | 0 | `rg -n '@' src/foto/ui docs/diseno-ui.md`: solo decoradores Python |

**Objetivo de este prompt:** dejar la ayuda integrada, la guía de interfaz y el
README enseñando `@` como **único** prefijo de lugar en `:filter`, sin tocar una
sola línea de código de la aplicación: mismo parser, mismo AST (`LocationTerm`),
mismo fragmento SQL y parámetros, mismos tests D1/D7, mismos comandos, teclas y
textos de la UI que no sean esos cuatro fragmentos de documentación. Al terminar
la Fase B, 0 textos vivos enseñan `%lugar` / `%madrid` / `%<lugar>` como prefijo
y los prompts históricos y ADRs siguen intactos (D4).

**Cifras de partida para comparar** (`rg` sobre `src/`, `docs/`, `README.md`,
`tests/` y `scripts/`; 1360 tests colectados el 2026-12-07): 4 ocurrencias vivas
de prefijo `%` y 0 de prefijo `@` en documentación. El informe § 4 estimaba
«0 tras A+B»; la medición real de partida es 4. **Compara contra esta medición,
no contra la estimación.** No hay bench en esta fase: el cambio es
exclusivamente documental y no hay latencia ni SQL que medir.

---

## 1. Lectura obligatoria antes de tocar código

1. `AGENT.md` — reglas no negociables: originales intactos, sin Qt en
   `core/`/`storage/`, sin dependencias nuevas, sin `git commit`/`push` sin
   permiso, identificadores en inglés, docstrings y textos visibles en español.
2. `README.md` — alcance, arquitectura y roadmap (con especial atención a la
   l. 113). `docs/diseno-ui.md` — subsección «Lenguaje de consulta» (l. 338–353)
   y la tabla «Línea de comandos» (l. 330–336), que **no se edita**.
3. `prompts/filtro-lugar-arroba.md` — §§ 0, 1, 3 (Fase B), 4, 5, 6 (D1–D5), 7,
   8 y 9. Es el contrato; no lo edites. Está **sin seguimiento**: es fichero del
   dueño, no lo modifiques ni lo incluyas en el diff.
4. `prompts/ejecutar-filter-lugar-arroba-fase-a.md` — §§ 2 (API y baseline
   congelado) y 6 (reporte de la Fase A). **No reabras la Fase A.**
5. `prompts/ejecutar-filter-gramatica.md`, `prompts/ejecutar-filter-sql.md` y
   `prompts/ejecutar-filter-ui.md` — prompts de ejecución cerrados: se citan
   como contexto histórico, **no se reabren ni se reescriben** (D4). Contienen
   `%lugar` y `%malaga` en su texto y deben seguir así.
6. `docs/adr/0006-etiquetas.md` (enmienda del 2026-11-29, filtro SQL) y
   `docs/adr/0005-fases-y-geocodificacion.md` (columnas `place_*`). **No se
   modifican**; D3 congela su contrato.
7. Código real, localizando por **nombre de función** (las líneas son una foto y
   pueden desplazarse):
   - `src/foto/ui/help.py`: `_help_markdown` (~75) — confirma que
     `src/foto/resources/ayuda.md` es la fuente única; **no se toca**.
   - `src/foto/ui/commands.py`: `COMMANDS` (~24) — su descripción de `filter` no
     incluye el prefijo; **no se toca**.
   - `src/foto/ui/window.py`: `MediaWindow._run_command` (~2098) y
     `MediaWindow._handle_filter_command` (~2128) — delegan en `parse_filter`;
     **no se tocan**.
   - `src/foto/core/filter_query.py`: `_tokenize` y `LocationTerm` — solo para
     confirmar que la Fase A dejó `@`; **no se tocan**.
8. Tests de referencia: `tests/test_ui_help.py` (render de la ayuda),
   `tests/test_ui_documented_features.py` (contrato docs ↔ `COMMANDS`,
   ~262–285) y `tests/test_filter_query.py` / `tests/test_filter_query_sql.py`
   (no regresión D1 y comodines D7). Ninguno exige cambio para esta fase.

Antes de modificar nada, comprueba el estado del repositorio, captura la línea
base de los cuatro textos y ejecuta la verificación disponible:

```sh
cd /Users/jose/wrk/foto
git status --short
git log -1 --format='%H %ad %s' --date=short
rg -n '%lugar|%madrid|%<lugar>|@lugar|@madrid' \
  src docs README.md tests scripts

QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q 2>&1 \
  | awk '/^tests\/.*: [0-9]+$/ {s+=$NF} END {print "tests colectados:", s}'
QT_QPA_PLATFORM=offscreen uv run pytest -q \
  tests/test_ui_help.py tests/test_ui_documented_features.py \
  tests/test_filter_query.py tests/test_filter_query_sql.py
uv run ruff check .
```

Registra el total **real** de tests colectados; no asumas que sigue siendo
1360. `prompts/filtro-lugar-arroba.md` y este prompt pueden aparecer como `??`
en `git status`: son ficheros del dueño/registro, **no los añadas ni los
modifiques** salvo este prompt, que se actualiza como registro de tareas. No
hagas `git commit`, `git push` ni cambios de configuración de git.

---

## 2. API que debe quedar al terminar

**No hay cambios de API en esta fase.** La Fase A dejó este contrato y la Fase B
solo cambia tres ficheros de documentación:

```python
# src/foto/core/filter_query.py — intacto (Fase A)
@dataclass(frozen=True)
class LocationTerm:
    """Lugar @lugar: nombre normalizado y plegado para el filtro."""

    name: str


def parse_filter(text: str) -> FilterExpr | None: ...

# elif char in "#@":                         # Fase A, no tocar
#     term = TagTerm(name) if char == "#" else LocationTerm(name)

# src/foto/ui/help.py — intacto: fuente única de la ayuda
def _help_markdown() -> str: ...             # lee resources/ayuda.md

# src/foto/ui/commands.py — intacto: no incluye el prefijo en la descripción
COMMANDS: tuple[Command, ...]
```

Textos que deben quedar, exactamente, al terminar:

```text
src/foto/resources/ayuda.md:88
**Lenguaje de consulta.** El argumento de `:filter` admite `#etiqueta`, `@lugar` y `/texto/`. Un espacio
src/foto/resources/ayuda.md:94
- `:filter #playa @madrid` — etiqueta `playa` y lugar con «Madrid».

docs/diseno-ui.md:345
- `@lugar` filtra por el lugar resuelto del catálogo, sin red.

README.md:113
    básico ya existe: `:filter #<etiqueta>`, `@<lugar>` y `/<texto>/`)
```

**Invariantes del contrato:**

- `parse_filter("@madrid") == LocationTerm("madrid")` y
  `compile_filter(parse_filter("@madrid"))` siguen devolviendo el baseline
  congelado en la Fase A (§ 0); el compilador no se toca.
- `%madrid` sigue dando `FilterSyntaxError` con offset `0` (D1, retirada total,
  sin alias). No se documenta como válido ni como obsoleto: simplemente no
  aparece como prefijo en fuentes vivas.
- `%` sigue siendo el comodín interno de `LIKE` en `storage/filter_sql.py`
  (`{"%malaga%"}`, `["%madrid%"] * 6`) y los formatos `%s` de logging siguen
  intactos (D2). Los casos de negación D1 con `"%madrid"` en tests también se
  conservan: **0 prefijos `%` vivos no significa 0 caracteres `%` en el repo**.
- `#` → `TagTerm`, `/texto/` → `TextTerm` (incluido `@` dentro del texto),
  AND/OR, comillas dobles, plegado de acentos y offsets de error no cambian
  (D3). `@` no se añade a la tabla de comandos: `_command_names` separa celdas
  por `,` y `/` (informe § 3, B.4).
- El render de ayuda no cambia: se edita solo el markdown; ni una tecla, ni un
  comando, ni un estilo, ni una fila de tabla nueva.
- Sin Qt en `core/` ni `storage/`; sin dependencias nuevas; sin cambios de
  esquema, catálogo, ADRs ni prompts históricos.

---

## 3. Tareas

### [x] S1 — B.1: ayuda integrada (2026-12-07)

1. En `src/foto/resources/ayuda.md`, en el párrafo «Lenguaje de consulta»
   (~l. 88), sustituye `%lugar` por `@lugar` en
   «El argumento de `:filter` admite `#etiqueta`, `%lugar` y `/texto/`».
2. En la misma sección (~l. 94), sustituye
   `` `:filter #playa %madrid` — etiqueta `playa` y lugar con «Madrid». `` por
   `` `:filter #playa @madrid` — etiqueta `playa` y lugar con «Madrid». ``.
3. No toques nada más del fichero: la tabla de comandos (l. 80–86), las teclas,
   el resto de ejemplos, los acentos y los saltos de línea se conservan. No
   edites `src/foto/ui/help.py`: `_help_markdown` ya lee este markdown.
4. Verifica:

   ```sh
   rg -n '@lugar|@madrid|%lugar|%madrid' src/foto/resources/ayuda.md
   QT_QPA_PLATFORM=offscreen uv run pytest -q tests/test_ui_help.py
   ```

   Esperado: dos líneas con `@` y 0 con `%` como prefijo; `test_help_markdown_is_packaged`
   y el resto del fichero en verde.

> Nota: está prohibido un `sed` global de `%` a `@`. No añadas `@` a la tabla de
> comandos ni lo conviertas en una tecla: es solo el prefijo del argumento de
> `:filter`, reconocido por el parser al inicio de un término.

### [x] S2 — B.2: guía de interfaz (2026-12-07)

1. En `docs/diseno-ui.md`, subsección «Lenguaje de consulta» (~l. 345),
   sustituye `- %lugar filtra por el lugar resuelto del catálogo, sin red.` por
   `- @lugar filtra por el lugar resuelto del catálogo, sin red.`
2. Conserva **literalmente** la tabla «Línea de comandos» (l. 330–336) y el
   resto de la subsección: `#etiqueta`, `/texto/`, AND/OR, `#fav` al arrancar,
   `:filter off`, `Esc`, «sin red» y el plegado de acentos. No documentes un
   alias de `%` (Fase C no autorizada).
3. Verifica:

   ```sh
   rg -n '@lugar|%lugar' docs/diseno-ui.md
   QT_QPA_PLATFORM=offscreen uv run pytest -q \
     tests/test_ui_documented_features.py tests/test_ui_help.py
   ```

   Esperado: una línea con `@lugar`, 0 con `%lugar`; los tests de contrato
   `test_documented_commands_exist_in_command_table` y
   `test_command_table_matches_the_documented_vocabulary` en verde.

> Nota: `_command_names` separa las celdas de la tabla por `,` y `/`. Añadir
> `@lugar` a una celda de comandos rompería el contrato docs ↔ `COMMANDS`; la
> gramática se documenta fuera de la tabla, donde ya está.

### [x] S3 — B.3: README (2026-12-07)

1. En `README.md` (~l. 113), dentro del roadmap de la Fase 2, sustituye
   `` `:filter #<etiqueta>`, `%<lugar>` y `/<texto>/` `` por
   `` `:filter #<etiqueta>`, `@<lugar>` y `/<texto>/` ``.
2. No marques casillas nuevas, no reordenes el roadmap y no toques ninguna
   otra línea del fichero (en particular, los enlaces a ADRs).
3. Verifica:

   ```sh
   rg -n '@<lugar>|%<lugar>' README.md
   git diff -- README.md
   ```

   Esperado: una línea cambiada y `git diff` con una sola sustitución.

### [x] S4 — B.4: verificación del contrato y reporte (2026-12-07)

1. Ejecuta desde la raíz del repo:

   ```sh
   git status --short
   git diff --stat
   git diff -- src/foto/resources/ayuda.md docs/diseno-ui.md README.md
   rg -n '%lugar|%madrid|%<lugar>' src docs README.md tests scripts
   rg -n '@lugar|@madrid|@<lugar>' src docs README.md
   QT_QPA_PLATFORM=offscreen uv run pytest -q \
     tests/test_ui_help.py tests/test_ui_documented_features.py \
     tests/test_filter_query.py tests/test_filter_query_sql.py
   QT_QPA_PLATFORM=offscreen uv run pytest -q
   uv run ruff check .
   ```

2. Comprueba:
   - 0 usos de `%` como **prefijo de lugar** en `src/`, `docs/diseno-ui.md`,
     `README.md`, `tests/` y `scripts/`. Los `%` que siguen apareciendo en
     tests (`"%madrid"` en casos de negación D1, `{"%malaga%"}` y
     `["%madrid%"] * 6` como comodines `LIKE`) son esperados y no se tocan;
   - los prompts históricos y los ADRs siguen con su texto original y **no**
     aparecen en `git diff --name-only` (D4);
   - `git diff --name-only` contiene **solo**
     `src/foto/resources/ayuda.md`, `docs/diseno-ui.md`, `README.md` y este
     prompt (si se usa como registro). Ningún fichero de `src/foto/core/`,
     `src/foto/storage/`, `src/foto/ui/`, `tests/`, `scripts/`, ADR ni el
     informe `filtro-lugar-arroba.md`;
   - suite completa en verde con el total **real** de tests (1360 de partida;
     más los que se hayan añadido) y `uv run ruff check .` limpio;
   - la SQL y el baseline de la Fase A no se revalidan aquí porque B no toca
     código: basta con que los tests D1/D7 sigan en verde.
3. Opcional (única adición de test permitida, y solo si se decide como
   refuerzo de B.4): añadir en `tests/test_ui_help.py` un test tipo
   `test_filter_location_prefix_is_documented_in_both_sources` que compruebe
   que `@lugar` está en `_help_markdown()` y en `docs/diseno-ui.md`, y que
   `%lugar` / `%madrid` / `%<lugar>` no aparecen en esas fuentes vivas. Si se
   añade, regístralo como desviación en una nota y ajusta el total de tests;
   no modifiques las aserciones existentes ni dupliques los tests de Fase A.
4. Rellena § 6 con: tests nuevos (si los hubo), total real de la suite,
   resultado de `ruff`, diff revisado, contador de textos antes/después y
   desviaciones. **No hagas commit ni push.**

> Nota: si una verificación falla, marca la tarea como no cerrada y corrígela
> antes de continuar; no reordenes ni borres tareas del resumen. Incidencia
> conocida de entorno en la Fase A: la suite completa abortó en algunas
> ejecuciones con un `Segmentation fault` de PySide6 en el teardown de
> `tests/test_ui_tags.py` (sin aserciones fallidas; el test aislado pasa). Si
> reaparece, repite la ejecución y reporta el resultado limpio sin añadir
> scripts ni cambios al repo.

> Nota (2026-12-07): no se añadió el test opcional de S4.3: los contratos ya
> están cubiertos por `test_ui_help.py`, `test_ui_documented_features.py` y los
> tests D1/D7, y la fase es solo documental. No reapareció el `Segmentation
> fault` de PySide6. La suite se ejecutó dos veces en verde; `pytest -q` con
> `addopts = -q` imprime `-qq` y suprime el resumen, por lo que el total de 1360
> `passed` se confirmó con `pytest -o addopts='' -q`.

---

## 4. Fuera del alcance de este prompt

- **Fase A** (A.1–A.5): no reescribas `_tokenize`, el docstring de
  `LocationTerm`, los tests de gramática/SQL/catálogo ni el benchmark; su
  contrato (AST, SQL byte a byte, D1 y D7) se consume, no se reabre.
- **Fase C** (alias temporal de `%`): D1 la cerró como alternativa descartada;
  no se implementa, no se documenta como obsoleto y no se insinúa aviso de
  compatibilidad.
- `src/foto/storage/filter_sql.py`, `_like_term`, el escape D7, los formatos
  `%s` de logging y `storage/tags.py`: el comodín `%` y el plegado no cambian.
- `LocationTerm`, `_LOCATION_COLUMNS`, los offsets de error, la precedencia
  AND/OR, las comillas dobles y el comportamiento «sin red».
- `src/foto/ui/commands.py`, `ui/help.py`, `ui/window.py`, teclas, comandos `:`,
  textos visibles de la UI y apariencia. La única excepción es el contenido de
  `resources/ayuda.md` (B.1).
- Esquema del catálogo, migraciones, ADRs, `AGENT.md`, prompts históricos
  (`ejecutar-filter-gramatica.md`, `ejecutar-filter-sql.md`,
  `ejecutar-filter-ui.md`), el prompt de la Fase A ni el informe
  `filtro-lugar-arroba.md`.
- Los caracteres `%` de tests y bench que son comodines `LIKE` o casos de
  negación D1; sustituirlos sería el error de alcance A2.
- Ejecución del benchmark, nuevos flags y medición de latencia: no hay cambio
  de código ni hipótesis de rendimiento en esta fase.
- Nuevas dependencias, commits, pushes, cambios de configuración de git o
  escritura en los originales de la biblioteca del dueño.

---

## 5. Definición de done

- [x] `src/foto/resources/ayuda.md` enseña `@lugar` y `:filter #playa @madrid`,
      sin otros cambios en el fichero y con el render de `ui/help.py` intacto.
- [x] `docs/diseno-ui.md` enseña `@lugar` en «Lenguaje de consulta»; la tabla
      de comandos y el resto de la guía quedan literalmente iguales.
- [x] `README.md` enseña `@<lugar>` en el roadmap de la Fase 2, con una sola
      línea modificada.
- [x] 0 usos de `%` como prefijo de lugar en fuentes vivas; los comodines `LIKE`
      y los casos de negación D1 siguen intactos; 0 textos nuevos sobre alias de
      `%`.
- [x] `git diff --name-only`: solo los tres ficheros de documentación y este
      prompt; ADRs, prompts históricos, informe, código, tests y bench intactos.
- [x] Suite completa en verde con el total real de tests (D1 y D7 incluidos) y
      `uv run ruff check .` limpio.
- [x] § 6 rellenado; sin commits ni pushes y sin ficheros nuevos en el repo
      aparte de este prompt de ejecución.

---

## 6. Reporte de ejecución (rellenar al terminar)

Ejecutado el 2026-12-07 desde el commit `7bcdfcd` (Fase A aplicada). Antes de
tocar nada: `git status --short` solo mostraba los dos prompts sin seguimiento,
1360 tests colectados, subconjunto relevante en verde y `ruff` limpio.

**Tests nuevos:** ninguno (S4.3 es opcional y no se ejerció: la fase es solo
documental y los contratos ya están cubiertos).
**Suite completa:** 1360 `passed` en la ejecución final (`-o addopts='' -q`,
43.55 s); la ejecución `-q` anterior también terminó en verde. Los tests D1/D7
y el resto de la Fase A siguen en verde.
**`uv run ruff check .`:** limpio («All checks passed!», antes y después).

**Contador de textos vivos (prefijo de lugar):**

| Texto | Antes | Después | Veredicto |
| --- | ---: | ---: | --- |
| `ayuda.md` (`%lugar` / `%madrid`) | 2 | 0 | OK |
| `docs/diseno-ui.md` (`%lugar`) | 1 | 0 | OK |
| `README.md` (`%<lugar>`) | 1 | 0 | OK |
| `@lugar` / `@madrid` / `@<lugar>` en documentación | 0 | 3 textos (4 líneas: ayuda ×2, guía, README) | OK |

| Ítem verificado | Resultado |
| --- | --- |
| `git diff --name-only` | solo `README.md`, `docs/diseno-ui.md` y `src/foto/resources/ayuda.md` (3 ficheros, 4 inserciones / 4 borrados); este prompt queda sin seguimiento, como el informe |
| Prompts históricos y ADRs | intactos; ausentes del diff (D4) |
| `%` en tests (`"%madrid"` de D1, `{"%malaga%"}` de D7) | intactos; `rg` devuelve solo `test_filter_query.py:72,97` y `test_filter_query_sql.py:73`; suite en verde |
| Contrato docs ↔ `COMMANDS` | tests de `test_ui_documented_features.py` (y `test_ui_help.py`) en verde; tabla de comandos sin cambios |
| SQL / baseline de la Fase A | sin cambios: no se revalidó en B (D2) |

**Desviaciones:** ninguna respecto al enunciado de S1–S3. En S4 se documenta la
decisión de no añadir el test opcional (S4.3), la ausencia del `Segmentation
fault` conocido y el matiz de `-qq` para obtener el total real de tests; véase la
nota `[x]` de S4. El docstring de `LocationTerm` ya estaba en `@` desde la Fase
A y no se tocó. **Sin commits ni pushes.**
