# Prompt — Ejecutar Fase A: prefijo de lugar en `:filter`, de `%` a `@`

> Prompt autocontenido y ejecutable por un agente. Cubre **solo** las tareas
> **A.1–A.5** del informe [`filtro-lugar-arroba.md`](filtro-lugar-arroba.md)
> (§§ 0, 1, 2, 3 «Fase A», 4, 5, 6, 7, 8 y 9). Parte de que D1–D5 están
> **cerradas** desde el 2026-12-07 (§ 6 del informe): D1 = retirada total de `%`
> sin alias (por eso `%madrid` debe dar `FilterSyntaxError` con offset `0`); D2 =
> no tocar el comodín `LIKE` ni el logging; D3 = no tocar el AST, las columnas
> `place_*`, el plegado de acentos ni «sin red»; D4 = no reescribir prompts ni
> ADRs históricos; D5 = el vehículo es un prompt nuevo que cita § 3 y § 5.
> Siguiendo la convención del repositorio, esta es la **entrega de la Fase A**
> (`ejecutar-filter-lugar-arroba-fase-a.md`); B.1–B.3 quedan para la entrega
> siguiente. **No reescribas ese contrato: este prompt lo consume y lo extiende.**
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
| S1 | A.1: congelar el baseline SQL y cambiar el prefijo en `_tokenize` | Hecho 2026-12-07 |
| S2 | A.2: docstring de `LocationTerm` | Hecho 2026-12-07 |
| S3 | A.3: literales y test de no regresión en `tests/test_filter_query.py` | Hecho 2026-12-07 |
| S4 | A.4: compilación y catálogo (tests, sin tocar `filter_sql.py`) | Hecho 2026-12-07 |
| S5 | A.5: literal del benchmark | Hecho 2026-12-07 |
| S6 | Verificación completa y reporte | Hecho 2026-12-07 |

---

## 0. Misión

Estado medido en el informe § 1 (árbol `556a1e4e`, 2026-12-07; sin perfilado ni
benchmark de una biblioteca real):

| Operación | Coste / valor medido | Dónde ocurre hoy |
| --- | ---: | --- |
| Tests colectados | 1358 | `pytest --collect-only -q`, `offscreen` |
| Subconjunto relevante | 176 en verde | 5 ficheros de test del informe § 1 |
| Puntos de decisión del prefijo | 1 | `core/filter_query.py:_tokenize`, `elif char in "#%"` y la selección de `LocationTerm` |
| `parse_filter("%madrid")` | `LocationTerm(name='madrid')` | intérprete, sin catálogo |
| `parse_filter("@madrid")` | `FilterSyntaxError`, «término vacío en la posición 0», offset `0` | ídem: `@` está libre |
| SQL de `@madrid` | no compila: el parser rechaza `@` | `storage/filter_sql.py` solo ve el AST |
| Textos vivos con `%lugar` / `%madrid` | docstring + ayuda (×2) + guía + README | el docstring se cambia en A.2; los otros tres, en Fase B |
| Usos de `@` como tecla o comando | 0 | `rg -n '@' src/foto/ui docs/diseno-ui.md`: solo decoradores Python |

**Objetivo de este prompt:** dejar `@` como **único** prefijo de lugar en el
argumento de `:filter`, con el mismo AST (`LocationTerm`), el mismo fragmento SQL
y lista de parámetros, el mismo plegado de acentos y los mismos offsets de error;
`%madrid` pasa a ser sintaxis inválida con offset `0`. La Fase A cubre gramática,
tests y el literal del benchmark; **no** actualiza ayuda, guía de UI ni README:
durante esta entrega esos tres textos siguen enseñando `%` y quedan como deuda
explícita de la Fase B (B.1–B.3).

**Cifras de partida para comparar** (intérprete sin catálogo,
`PYTHONPATH=src .venv/bin/python`, medido sobre `556a1e4e` antes de tocar code):

| Métrica | Baseline con `%madrid` |
| --- | --- |
| AST | `LocationTerm(name='madrid')` |
| Longitud del fragmento SQL | 2828 caracteres |
| `sha256` del fragmento SQL (UTF-8) | `83789ea78e78cd2f0ffa5b48e461621152bd07567c6558b70064afc12a1979b8` |
| Parámetros | `['%madrid%']` × 6 (una por columna de `_LOCATION_COLUMNS`) |

**No hay bench de rendimiento en esta fase.** El cambio es sintáctico: el
compilador consume el AST y no ve el carácter original. El criterio es la
**igualdad byte a byte** del fragmento y de los parámetros, no una latencia.
Compara siempre contra el baseline medido arriba, no contra las estimaciones del
informe § 4.

---

## 1. Lectura obligatoria antes de tocar código

1. `AGENT.md` — reglas no negociables: originales intactos, sin Qt en
   `core/`/`storage/`, sin dependencias nuevas, sin `git commit`/`push` sin
   permiso, identificadores en inglés, docstrings y textos visibles en español.
2. `README.md` — alcance, arquitectura y roadmap. `docs/diseno-ui.md` — solo el
   apartado «Lenguaje de consulta», como contexto; **no se edita en esta fase**.
3. `prompts/filtro-lugar-arroba.md` — §§ 0, 1, 2, 3 (Fase A), 4, 5, 6 (D1–D5),
   7, 8 y 9. Es el contrato; no lo edites. Está **sin seguimiento**: es fichero
   del dueño, no lo modifiques ni lo incluyas en el diff.
4. `prompts/ejecutar-filter-gramatica.md`,
   `prompts/ejecutar-filter-sql.md` y `prompts/ejecutar-filter-ui.md` — prompts
   de ejecución cerrados: se citan como contexto histórico, **no se reabren ni
   se reescriben** (D4). Contienen `%lugar` en su texto y deben seguir así.
5. `docs/adr/0006-etiquetas.md` (enmienda del 2026-11-29, filtro SQL) y
   `docs/adr/0005-fases-y-geocodificacion.md` (columnas `place_*`). **No se
   modifican** en este prompt; D3 congela su contrato.
6. Código real, localizando por **nombre de función** (las líneas son una foto y
   pueden desplazarse):
   - `src/foto/core/filter_query.py`: `LocationTerm` (~26), `_tokenize` (~79,
     rama del prefijo ~110 y selección de tipo ~134), `parse_filter`.
   - `src/foto/storage/filter_sql.py`: `_compile_node` (rama `LocationTerm`,
     ~125), `_like_term` (~89), `_LOCATION_COLUMNS` (~32) — solo para confirmar
     que **no se tocan**.
   - `src/foto/storage/tags.py`: `normalize_filter_term`, `fold_accents` — ídem.
   - `src/foto/ui/commands.py`: `COMMANDS` — ídem; no incluye el prefijo.
   - `scripts/bench_arranque.py`: punto donde se construye `malaga` (~543).
7. Tests de referencia: `tests/test_filter_query.py`,
   `tests/test_filter_query_sql.py`, `tests/test_catalog_system_tag_filter.py`
   (test `test_filter_expr_location_with_accent_in_database`), más
   `tests/test_ui_documented_features.py` y `tests/test_ui_help.py` para
   comprobar que el contrato docs ↔ `COMMANDS` sigue intacto.

Antes de modificar nada, comprueba el estado del repositorio, **congela el
baseline** y ejecuta la verificación disponible:

```sh
cd /Users/jose/wrk/foto
git status --short
git log -1 --format='%H %ad %s' --date=short
rg -n '%lugar|%madrid|%malaga|%Málaga|%MALAGA|char in "#%"' \
  src tests docs README.md scripts prompts
rg -n '@' src/foto/ui docs/diseno-ui.md

# Baseline completo: guárdalo FUERA del repo (no añadas ficheros al árbol).
PYTHONPATH=src .venv/bin/python - <<'PY' | tee "$TMPDIR/filtro-lugar-arroba-baseline.txt"
from foto.core.filter_query import parse_filter
from foto.storage.filter_sql import compile_filter
ast = parse_filter("%madrid")
fragment, parameters = compile_filter(ast)
print("AST:", repr(ast))
print("FRAGMENT:", repr(fragment))
print("PARAMS:", repr(parameters))
PY

QT_QPA_PLATFORM=offscreen uv run pytest -q \
  tests/test_filter_query.py tests/test_filter_query_sql.py \
  tests/test_catalog_system_tag_filter.py \
  tests/test_ui_documented_features.py tests/test_ui_help.py
uv run ruff check .
```

Registra el total **real** de tests colectados; no asumas que sigue siendo 1358.
No hagas `git commit`, `git push` ni cambios de configuración de git.

---

## 2. API que debe quedar al terminar

```python
# src/foto/core/filter_query.py — módulo puro, sin Qt, sin SQL y sin catálogo
@dataclass(frozen=True)
class LocationTerm:
    """Lugar @lugar: nombre normalizado y plegado para el filtro."""

    name: str


def parse_filter(text: str) -> FilterExpr | None: ...
def _tokenize(text: str) -> list[_Token]: ...

# _tokenize: rama del prefijo, única decisión sintáctica que cambia
# elif char in "#@":                         # antes: "#%"
#     ...
#     term = TagTerm(name) if char == "#" else LocationTerm(name)   # intacto
```

**Invariantes del contrato:**

- El AST no cambia: `parse_filter("@madrid") == LocationTerm("madrid")`, con el
  mismo nombre normalizado y plegado que producía `%madrid`. No se renombran
  `LocationTerm`, `FilterExpr` ni `_LOCATION_COLUMNS`.
- La firma pública no cambia: `parse_filter(text)` sigue admitiendo **un solo**
  argumento y sin conexión; `FilterSyntaxError.message` y `.offset` conservan su
  significado (offset 0-based sobre la entrada recortada).
- `compile_filter(parse_filter("@madrid"))` devuelve el mismo `(fragmento,
  parámetros)` que el baseline congelado en § 0. El compilador no se toca: es
  agnóstico al carácter del prefijo.
- D1, sin alias: `%` ya no es prefijo. `%madrid` y `%` caen en la rama `else` de
  `_tokenize` con «término vacío en la posición 0» y `offset == 0`.
- El plegado de acentos, las comillas dobles, la distinción `#` → `TagTerm`,
  `/texto/` → `TextTerm`, la precedencia AND > OR y los offsets de error se
  conservan carácter a carácter.
- `%` sigue siendo el comodín interno de `LIKE` en `storage/filter_sql.py` y
  los formatos `%s` de logging siguen intactos (D2). `@` dentro de un término
  `/texto/` es texto literal, no prefijo: la rama `"/"` se tokeniza antes.
- Sin Qt en `core/` ni en `storage/`; sin dependencias nuevas; sin cambios de
  esquema, catálogo, ADRs ni prompts históricos.

---

## 3. Tareas

### [x] S1 — A.1: prefijo en el tokenizador (2026-12-07)

1. **Antes de editar**, ejecuta el bloque de § 1 y guarda el `repr` completo del
   fragmento y los parámetros en `$TMPDIR/filtro-lugar-arroba-baseline.txt`
   (fuera del repo). Anota en § 6 la longitud 2828, el `sha256` y los 6
   parámetros; esa es la cifra contra la que se compara, no la estimación.
2. En `src/foto/core/filter_query.py`, función `_tokenize`: sustituye
   `elif char in "#%":` por `elif char in "#@":`. **No toques nada más de la
   rama**: la comprobación de término vacío, el manejo de comillas dobles,
   `name = normalize_filter_term(raw)` y
   `term = TagTerm(name) if char == "#" else LocationTerm(name)` se conservan
   exactamente. La rama `else` sigue gobernando los caracteres no reconocidos
   con el mismo mensaje y offset.
3. Comprueba en el intérprete, sin catálogo y sin escribir ficheros del repo:

   ```sh
   PYTHONPATH=src .venv/bin/python - <<'PY'
   from foto.core.filter_query import parse_filter, FilterSyntaxError
   for text in ("@madrid", "@Málaga", '@"nueva york"', "%madrid", "%", "@", "#fav", "/correo@dominio.com/"):
       try:
           print(text, "->", repr(parse_filter(text)))
       except FilterSyntaxError as exc:
           print(text, "->", str(exc), "| offset", exc.offset)
   PY
   ```

   Esperado: los tres primeros dan `LocationTerm` con nombre plegado;
   `%madrid` y `%` dan «término vacío en la posición 0», offset `0` (D1); `@`
   da el mismo error con offset `0`; `#fav` sigue siendo `TagTerm` y
   `/correo@dominio.com/` sigue siendo `TextTerm`.
4. No ejecutes bench ni midas latencia: la igualdad del AST y de la SQL se
   comprueba en S4. No hay cambio de rendimiento que medir.

> Nota: está prohibido un `sed` global de `%` a `@`. No edites
> `storage/filter_sql.py`, `_like_term`, los formatos de logging ni el
> compilador: `@` solo cambia el reconocimiento del prefijo al **inicio** de un
> término.

> Nota (2026-12-07): baseline congelado en
> `$TMPDIR/filtro-lugar-arroba-baseline.txt` (fuera del repo): AST
> `LocationTerm(name='madrid')`, fragmento de 2828 caracteres,
> `sha256=83789ea78e78cd2f0ffa5b48e461621152bd07567c6558b70064afc12a1979b8`
> y `['%madrid%']` × 6. Comprobado en el intérprete: los tres `@` dan
> `LocationTerm` plegado; `%madrid`, `%` y `@` dan «término vacío en la posición
> 0» con offset `0`; `#fav` sigue siendo `TagTerm` y `/correo@dominio.com/`
> `TextTerm`. Sin bench ni latencias.

### [x] S2 — A.2: docstring del tipo (2026-12-07)

1. En `src/foto/core/filter_query.py`, docstring de `LocationTerm` (~l. 26):
   `Lugar %lugar` → `Lugar @lugar`. Es el único texto visible del módulo que
   nombra el prefijo.
2. Verifica con `git diff -- src/foto/core/filter_query.py` que el fichero
   contiene **únicamente** dos cambios: la rama del tokenizador (S1) y esta
   docstring. No toques el docstring de `TagTerm`, `TextTerm` ni el del módulo.

> Nota: ayuda, `docs/diseno-ui.md` y `README.md` se actualizan en la Fase B;
> dejar `%lugar` en esos tres sitios durante esta entrega es esperado, no un
> fallo. Los prompts históricos y los ADRs se conservan aunque mencionen `%`.

> Nota (2026-12-07): `git diff -- src/foto/core/filter_query.py` muestra
> exactamente dos líneas: la docstring de `LocationTerm` y `elif char in "#@":`.
> Intactos `TagTerm`, `TextTerm`, el docstring del módulo y el resto de la rama.

### [x] S3 — A.3: tests puros de la gramática (2026-12-07)

1. En `tests/test_filter_query.py` actualiza **solo** los literales con prefijo
   de lugar: l. 45 `%madrid` → `@madrid`, l. 54 `%Málaga` → `@Málaga`, l. 63
   `%"nueva york"` → `@"nueva york"`. Conserva el resto de cada test.
2. Añade un test de no regresión, p. ej.
   `test_parse_filter_location_prefix_is_at_and_at_only`, que fije:
   - `parse_filter("@madrid") == LocationTerm("madrid")`;
   - `parse_filter("%madrid")` levanta `FilterSyntaxError` con mensaje
     `término vacío en la posición 0` y `offset == 0` (D1, retirada total);
   - `parse_filter("%")` y `parse_filter("@")` tienen `offset == 0`;
   - `parse_filter("@Málaga") == LocationTerm("malaga")` y
     `parse_filter('@"nueva york"') == LocationTerm("nueva york")`.
3. Añade también `parse_filter("/correo@dominio.com/") ==
   TextTerm("correo@dominio.com")` (o un test propio) para fijar que `@` dentro
   de `/texto/` no se convierte en prefijo: la rama `"/"` se tokeniza antes
   (mitigación del informe § 7). Opcionalmente añade `("%madrid", "término
   vacío en la posición 0", 0)` a los casos de
   `test_parse_filter_syntax_errors_are_exact`.
4. Verifica el fichero suelto:

   ```sh
   QT_QPA_PLATFORM=offscreen uv run pytest -q tests/test_filter_query.py
   ```

> Nota: no cambies la gramática de `#`, `/`, AND/OR ni los offsets; no añadas
> tests de UI, SQL ni catálogo en este fichero.

> Nota (2026-12-07): además se añadió el caso opcional
> `("%madrid", "término vacío en la posición 0", 0)` a
> `test_parse_filter_syntax_errors_are_exact` (misma cobertura que el test
> nuevo). `QT_QPA_PLATFORM=offscreen uv run pytest -q tests/test_filter_query.py`
> en verde: 9 tests (antes 8).

### [x] S4 — A.4: compilación y catálogo (2026-12-07)

1. En `tests/test_filter_query_sql.py`, actualiza **solo** los literales donde
   `%` es prefijo de lugar: docstring de `test_compile_location_folds_accents`
   (l. 40) y las tres llamadas (l. 41–43), más la llamada de
   `test_compile_markers_match_parameters` (l. 100). Usa `@malaga`, `@Málaga`,
   `@MALAGA` y `@madrid` respectivamente.
2. Congela la igualdad SQL contra el baseline de § 0. Añade, por ejemplo,
   `test_compile_location_matches_percent_baseline`: con
   `fragment, parameters = compile_filter(parse_filter("@madrid"))`, comprueba
   `len(fragment) == 2828`,
   `hashlib.sha256(fragment.encode()).hexdigest() ==` el `sha256` de § 0 y
   `parameters == ["%madrid%"] * 6`. Usa `hashlib` de la stdlib (sin
   dependencias nuevas) y no pegues los 2828 caracteres en el test.
3. **No toques** los `%` de los l. 58, 63–84 ni los de
   `test_compile_never_interpolates_user_text`: son comodines `LIKE` de D7 y
   deben seguir escapándose con `ESCAPE '\'`. `test_compile_text_escapes_like_wildcards`
   y `test_compile_never_interpolates_user_text` deben quedar en verde y
   literalmente iguales.
4. En `tests/test_catalog_system_tag_filter.py`, función
   `test_filter_expr_location_with_accent_in_database`: cambia el docstring
   (l. 328) y los cuatro literales (l. 333 y la línea siguiente) de
   `%malaga`/`%Málaga`/`%MALAGA` a `@malaga`/`@Málaga`/`@MALAGA`. La foto con
   `place_city = "Málaga"` y las aserciones de hashes no se tocan.
5. Verifica con `git diff -- src/foto/storage/filter_sql.py` que está vacío y
   ejecuta:

   ```sh
   QT_QPA_PLATFORM=offscreen uv run pytest -q \
     tests/test_filter_query_sql.py tests/test_catalog_system_tag_filter.py
   ```

> Nota: la compilación ya era prefijo-agnóstica; no la «adaptes» a `@`. Si la
> SQL resultante difiere del baseline, la causa está en el parser (S1), no en
> `filter_sql.py`.

> Nota (2026-12-07): `git diff -- src/foto/storage/filter_sql.py` vacío.
> `test_compile_text_escapes_like_wildcards` y
> `test_compile_never_interpolates_user_text` quedan literalmente iguales y en
> verde; `{"%malaga%"}` sigue siendo un parámetro comodín `LIKE` (D2/D7).
> `test_compile_location_matches_percent_baseline` usa `hashlib` de la stdlib,
> sin pegar los 2828 caracteres. Ficheros sueltos: 27 tests en verde (antes 26).

### [x] S5 — A.5: literal del benchmark (2026-12-07)

1. En `scripts/bench_arranque.py` (~l. 543), `parse_filter("%malaga")` →
   `parse_filter("@malaga")` en la construcción de `malaga`. El resto del
   banco —incluida la foto sintética con acento en `place_city` (~l. 535–537),
   los modos existentes y las repeticiones— se conserva.
2. No añadas flags, ni scripts nuevos, ni ejecutes el bench en esta fase: no
   hay biblioteca real ni hipótesis de latencia que medir (informe § 4). Solo
   comprueba que el fichero sigue pasando `uv run ruff check .`.

> Nota: se actualiza el literal para que el bench siga midiendo lo mismo; esto
> no autoriza a correrlo ni a reportar cifras de rendimiento.

> Nota (2026-12-07): además del literal de `parse_filter` se actualizaron
> cuatro menciones textuales de `%malaga` en el propio bench (docstring de
> `_filter_sql`, dos etiquetas de salida y la ayuda de `--filter-sql`, donde
> `%%` era el escape de argparse). Motivo: cumplir § 6.2 (0 prefijos `%` en
> `scripts/`) y que la salida describa la sintaxis vigente. Sin flags nuevos,
> sin ejecutar el bench y sin cifras de rendimiento.

### [x] S6 — Verificación y reporte (2026-12-07)

1. Ejecuta desde la raíz del repo:

   ```sh
   git status --short
   git diff --stat
   git diff
   rg -n '%lugar|%madrid|%malaga|%Málaga|%MALAGA|char in "#%"' \
     src tests scripts docs README.md
   QT_QPA_PLATFORM=offscreen uv run pytest -q
   uv run ruff check .
   ```

2. Comprueba:
   - suite completa en verde con el total real de tests (1358 previos más los
     nuevos; los 176 del subconjunto siguen en verde) y `ruff` limpio;
   - `git diff --name-only` contiene **solo** `src/foto/core/filter_query.py`,
     `tests/test_filter_query.py`, `tests/test_filter_query_sql.py`,
     `tests/test_catalog_system_tag_filter.py`, `scripts/bench_arranque.py` y
     este prompt (si se usa como registro). Ningún `prompts/*.md` previo, ADR,
     `src/foto/storage/filter_sql.py`, ayuda, guía de UI ni `README.md`;
   - en `src/`, `tests/` y `scripts/` no queda ningún `%` como **prefijo** de
     lugar: los `%` restantes son comodines `LIKE` y formatos de logging;
   - el `rg` sobre `docs/`, `README.md` y `src/foto/resources/ayuda.md` todavía
     muestra `%lugar` / `%<lugar>`: es **esperado en la Fase A** y se anota como
     pendiente de B.1–B.3, no como incumplimiento del criterio § 5.4, que es de
     A+B completas.
3. Compara la SQL de `@madrid` contra el fichero de baseline guardado en § 1:
   mismo `repr` del fragmento, mismos 6 parámetros. Adjunta el veredicto a § 6.
4. Rellena § 6 con tests nuevos, total real de la suite, resultado de `ruff`,
   diff revisado, cifras antes/después del baseline SQL y desviaciones. **No
   hagas commit ni push.**

> Nota: si una verificación falla, marca la tarea como no cerrada y corrígela
> antes de continuar; no reordenes ni borres tareas del resumen.

> Nota (2026-12-07): incidencia de entorno, no del cambio. Varias ejecuciones
> de la suite completa terminaron con `Fatal Python error: Segmentation fault`
> de PySide6 en el teardown de `tests/test_ui_tags.py` (sin aserciones
> fallidas; el test aislado pasa). Una ejecución limpia dio `1360 passed in
> 45.88s`; `uv run ruff check .` limpio. No se tocó código de UI.

---

## 4. Fuera del alcance de este prompt

- **Fase B** (B.1–B.4): `src/foto/resources/ayuda.md`, `docs/diseno-ui.md`,
  `README.md` y la verificación del contrato docs ↔ `COMMANDS`. No se editan
  aquí aunque sigan enseñando `%lugar` al terminar esta entrega.
- **Fase C** (alias temporal de `%`): D1 la cerró como alternativa descartada;
  no se implementa ni se insinúa un aviso de compatibilidad.
- `src/foto/storage/filter_sql.py`, `_like_term`, el escape D7, los formatos
  `%s` de logging y `storage/tags.py`: el comodín `%` y el plegado no cambian.
- `LocationTerm`, `_LOCATION_COLUMNS`, los offsets de error, la precedencia
  AND/OR, las comillas dobles y el comportamiento «sin red».
- `src/foto/ui/commands.py`, `ui/help.py`, `ui/window.py`, teclas, textos
  visibles de la UI y apariencia.
- Esquema del catálogo, migraciones, ADRs, `AGENT.md`, prompts históricos
  (`ejecutar-filter-gramatica.md`, `ejecutar-filter-sql.md`,
  `ejecutar-filter-ui.md`) ni el informe `filtro-lugar-arroba.md`.
- Ejecución del benchmark, nuevos flags, medición de latencia (no hay banco
  real ni hipótesis que medir en esta fase).
- Nuevas dependencias, commits, pushes, cambios de configuración de git o
  escritura en los originales de la biblioteca del dueño.

---

## 5. Definición de done

- [x] `src/foto/core/filter_query.py`: `_tokenize` reconoce `#` y `@`, con
      `TagTerm` para `#` y `LocationTerm` para `@`; `%madrid` da
      `FilterSyntaxError` con offset `0`; docstring de `LocationTerm` con
      `@lugar` y ningún otro cambio en el fichero.
- [x] Baseline SQL congelado fuera del repo y reproducción byte a byte
      (fragmento de 2828 caracteres, `sha256` de § 0, 6 × `%madrid%`).
- [x] Tests: literales de prefijo migrados en los tres ficheros de test y en el
      benchmark, con test de no regresión de `@`/`%` y de `@` dentro de
      `/texto/`; comodines `LIKE` de D7 intactos y en verde.
- [x] `git diff --name-only`: solo los cinco ficheros de código/tests/bench y
      este prompt; ayuda, guía, README, ADRs y prompts históricos intactos.
- [x] Suite completa en verde con el total real de tests y
      `uv run ruff check .` limpio.
- [x] § 6 rellenado; sin commits ni pushes y sin ficheros nuevos en el repo
      aparte del prompt de ejecución.

---

## 6. Reporte de ejecución (2026-12-07)

**Tests nuevos:** 2. `tests/test_filter_query.py::test_parse_filter_location_prefix_is_at_and_at_only`
(AST con `@madrid`, `@Málaga` y `@"nueva york"`; `FilterSyntaxError` con mensaje
«término vacío en la posición 0» y offset `0` para `%madrid`, `%` y `@`; `@`
literal dentro de `/correo@dominio.com/`) y
`tests/test_filter_query_sql.py::test_compile_location_matches_percent_baseline`
(longitud 2828, `sha256` y `['%madrid%']` × 6). Además se añadió el caso
`("%madrid", …)` a `test_parse_filter_syntax_errors_are_exact` (opcional, sin
test nuevo). **Suite completa:** `1360 passed in 45.88s` — los 1358 previos
más 2 nuevos; el subconjunto de 176 pasó a 178. **Incidencia de entorno:**
varias ejecuciones de la suite completa abortaron con un `Segmentation fault`
de PySide6 en el teardown de `tests/test_ui_tags.py`, sin aserciones fallidas
(el test aislado pasa); la ejecución limpia citada es la que se reporta.
**`uv run ruff check .`:** limpio (`All checks passed!`).

**Baseline SQL (medido antes de tocar código, § 0; comparado contra
`$TMPDIR/filtro-lugar-arroba-baseline.txt`):**

| Métrica | Antes (`%madrid`) | Después (`@madrid`) | Veredicto |
| --- | --- | --- | --- |
| AST | `LocationTerm(name='madrid')` | `LocationTerm(name='madrid')` | Igual |
| Longitud del fragmento | 2828 | 2828 | Igual |
| `sha256` del fragmento | `83789ea78e78cd2f0ffa5b48e461621152bd07567c6558b70064afc12a1979b8` | `83789ea78e78cd2f0ffa5b48e461621152bd07567c6558b70064afc12a1979b8` | Igual |
| Parámetros | `['%madrid%']` × 6 | `['%madrid%']` × 6 | Igual, byte a byte |
| `%madrid` | `LocationTerm` | `FilterSyntaxError`, offset `0`, «término vacío en la posición 0» | D1 cumplida |

| Ítem verificado | Resultado |
| --- | --- |
| Rama del tokenizador y docstring | Confirmado: `git diff -- src/foto/core/filter_query.py` muestra solo la docstring (l. 26) y `elif char in "#@":` (l. 110) |
| Tests D7 (`LIKE` con escape) | En verde y literalmente intactos: `test_compile_text_escapes_like_wildcards` y `test_compile_never_interpolates_user_text`; `{"%malaga%"}` sigue siendo parámetro comodín |
| `git diff -- src/foto/storage/filter_sql.py` | Vacío |
| `rg` en `src/`, `tests/`, `scripts/` | 0 prefijos `%` de lugar. Restos: `{"%malaga%"}` y `["%madrid%"] * 6` (comodines `LIKE`) y `"%madrid"` en los casos de negación de D1 |
| `rg` en ayuda / guía / README | `%lugar` / `%madrid` / `%<lugar>` siguen en `src/foto/resources/ayuda.md` (l. 88, 94), `docs/diseno-ui.md` (l. 345) y `README.md` (l. 113): pendiente de B.1–B.3, esperado en Fase A |
| `git diff --name-only` | `scripts/bench_arranque.py`, `src/foto/core/filter_query.py`, `tests/test_catalog_system_tag_filter.py`, `tests/test_filter_query.py`, `tests/test_filter_query_sql.py`; el prompt de registro está sin seguimiento (`??`). Sin ADRs, prompts históricos, ayuda, guía ni README |

**Sin bench en la Fase A:** el literal de `scripts/bench_arranque.py` se
actualizó para seguir midiendo lo mismo; no se ejecutó ni se reportan latencias.

**Desviaciones:** las registradas en las notas `[x]` de S1–S6; en resumen:
(1) S3 añadió también el caso opcional de `%madrid` en
`test_parse_filter_syntax_errors_are_exact`; (2) S5 actualizó cuatro menciones
textuales de `%malaga` en el bench además del literal de `parse_filter`, para
cumplir § 6.2 y mantener la salida coherente; (3) S6 encontró crashes
intermitentes de PySide6 en el teardown de UI, ajenos a los ficheros tocados,
con una ejecución limpia de 1360 tests en verde. **Sin commits ni pushes.**
