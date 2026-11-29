# Prompt — Ejecutar Fase A: gramática y AST de consultas `filter`

> Prompt autocontenido y ejecutable por un agente. Cubre **solo** las tareas
> **A.1–A.4** del informe [`filtro-lenguaje-consultas.md`](filtro-lenguaje-consultas.md)
> (§§ 0, 1, 2, 3 «Fase A», 4, 5, 6 y 8) y la **enmienda de ADR 0006** que § 8
> exige como precondición antes de escribir código (S1). Parte de que D1–D9 y
> P1–P14 están cerrados por el product owner (§ 6, 2026-11-29), de que P1–P5 y
> P9 quedan diferidos sin autorización, de que P10 quedó resuelta por la feature
> del indicador de actividad y de que P6–P8 y P11–P14 se implementan en A–C.
> La enmienda se registra en el propio ADR 0006; **no se crea ADR 0012**.
> **No reescribas ese contrato: este prompt lo consume y lo extiende.**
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
| S1 | Enmienda de `docs/adr/0006-etiquetas.md` (contrato, sin código) | Pendiente |
| S2 | A.1: helper de plegado compartido en `src/foto/storage/tags.py` | Pendiente |
| S3 | A.1–A.3: `src/foto/core/filter_query.py` (AST, tokenización, errores) | Pendiente |
| S4 | A.4: `tests/test_filter_query.py` (tests puros, sin Qt) | Pendiente |
| S5 | Verificación de la suite y reporte | Pendiente |

---

## 0. Misión

Estado medido en el informe § 1 (árbol `6cbd7de`, sin perfilado de UI):

| Operación | Coste / valor medido | Dónde ocurre hoy |
| --- | ---: | --- |
| Tests colectados | 1254 | `pytest --collect-only -q`, `offscreen` |
| Predicados SQL de filtrado | 1 | `storage/catalog.py:_SYSTEM_TAG_EXISTS_SQL` (solo `fav`) |
| Funciones de matching en memoria | 2 | `ui/presentation.py:photo_matches_tag_name` e índice `needle in documento` |
| Módulos de gramática de consulta | 0 | no existe `core/filter_query.py` |
| Reglas de plegado de acentos compartidas | 0 | `storage/tags.py:normalize_tag_name` no las pliega (ADR 0006, Decisión 5) |
| Comandos en `ui.commands.COMMANDS` | 8 | `q`, `quit`, 3 `:sort`, `tag`, `locations`, `help` |

**Objetivo de este prompt:** dejar registrado el contrato de filtrado y creada
una gramática pura y determinista que produzca un AST inmutable, con `off` y la
cadena vacía representados como `None`, **sin ningún cambio visible**: mismos
comandos, teclas, textos, recuentos y comportamiento de filtrado. Al terminar la
Fase A no hay SQL de filtro ni comando `:filter`: eso son las fases B y C.

**Cifras de partida:** 1254 tests colectados en `6cbd7de`. No hay bench en esta
fase: las cifras de latencia y memoria del informe § 4 son **hipótesis** y se
medirán en la Fase B con el banco sintético. Lo que S2 introduce es la regla de
plegado compartida que el compilador SQL de B.1 reutilizará; en S4 se comprueba
su exactitud, no su rendimiento. Compara siempre contra el número real de tests
del árbol, no contra el 1254 del informe.

---

## 1. Lectura obligatoria antes de tocar código

1. `AGENT.md` — reglas no negociables: originales intactos, sin Qt en
   `core/`/`storage/`, sin dependencias nuevas, sin `git commit`/`push` sin
   permiso, identificadores en inglés, docstrings y textos en español.
2. `README.md` — alcance, arquitectura y roadmap. Aunque esta fase no cambia la
   UI, confirma que el visor sigue siendo visualización y metadatos.
3. `prompts/filtro-lenguaje-consultas.md` — §§ 0, 1, 2, 3 (Fase A), 4, 5, 6 y 8.
   Es el contrato; **no lo edites**: está modificado en el árbol de trabajo y
   pertenece al dueño.
4. `prompts/ejecutar-indicador-actividad-fase-a.md` y
   `prompts/indicador-actividad-ui.md` § 3 C.5 — solo para confirmar que el token
   `"filter"` del indicador está previsto para la Fase C y que esta fase no
   conecta nada con `ActivityTracker`.
5. `docs/adr/0006-etiquetas.md` — Decisiones 5 (normalización), 11 (consultas y
   filtros) y 13 (`:tag`), más «Decisiones pendientes y riesgos». Es el fichero
   que S1 enmienda; no se crea ADR 0012 y no se modifica el ADR 0011.
6. Código real, localizando por **nombre de función** (las líneas son una foto y
   pueden desplazarse):
   - `src/foto/storage/tags.py`: `normalize_tag_name` (~70), `TagError`,
     `find_tag_by_name` (~95). S2 añade funciones al lado, sin cambiarlas.
   - `src/foto/core/library.py`: import de `foto.storage.tags` (~14) y
     `load_from_catalog` (~290): precedente de que `core` importa `storage`.
   - `src/foto/ui/presentation.py`: `photo_matches_tag_name` (~56) y
     `find_tag_in_catalog` (~70): la validación contra el catálogo es de la UI
     (Fase C), **no** del parser.
   - `tests/test_tags.py`: tests de `normalize_tag_name` (~53) — fijan que
     `año 2024` ≢ `anio 2024`; no se tocan.
   - `tests/test_ui_tags.py`: coincidencia de etiquetas con acento (~228) — no se toca.
   - `tests/test_presentation.py`: `_PURE_SOURCES` (~707) y
     `test_pure_modules_import_without_pyside6` — `core/filter_query.py` no se
     añade a esa tupla (es `core/`, no `ui/`).
7. Tests de referencia: `tests/test_tags.py` y `tests/test_presentation.py`
   (patrón de tests puros, sin `QApplication`).

Antes de modificar nada, comprueba el estado del repositorio y ejecuta la
verificación disponible:

```sh
git status --short
uv run pytest -q
uv run ruff check .
```

`prompts/filtro-lenguaje-consultas.md` ya aparece modificado en la línea base:
es un fichero del dueño, **no lo modifiques**. Registra el total real de tests;
no asumas que sigue siendo 1254.

---

## 2. API que debe quedar al terminar

```python
# src/foto/storage/tags.py — añadido; normalize_tag_name NO cambia
ACCENT_FOLD_TABLE: dict[int, str]  # tabla explícita ord(c) -> base sin acento
def fold_accents(text: str) -> str: ...
def normalize_filter_term(name: str) -> str: ...

# src/foto/core/filter_query.py — módulo puro, sin Qt
from __future__ import annotations

@dataclass(frozen=True)
class TagTerm:
    name: str        # normalize_filter_term del #nombre

@dataclass(frozen=True)
class LocationTerm:
    name: str        # normalize_filter_term del %lugar

@dataclass(frozen=True)
class TextTerm:
    text: str        # fold_accents del contenido entre /.../, espacios intactos

@dataclass(frozen=True)
class And:
    left: FilterExpr
    right: FilterExpr

@dataclass(frozen=True)
class Or:
    left: FilterExpr
    right: FilterExpr

FilterExpr = TagTerm | LocationTerm | TextTerm | And | Or

class FilterSyntaxError(ValueError):
    offset: int      # índice 0-based sobre la cadena recortada

def parse_filter(text: str) -> FilterExpr | None: ...
```

**Invariantes del contrato:**

- `ACCENT_FOLD_TABLE` se construye con una tabla finita y explícita: bases
  `a, e, i, o, u, n, c` y sus variantes `áàäâãå`, `éèëê`, `íìïî`, `óòöôõ`,
  `úùüû`, `ñ`, `ç`. `fold_accents` aplica `casefold()` y
  `str.translate(ACCENT_FOLD_TABLE)`; no colapsa espacios y no depende de
  `unicodedata` en tiempo de ejecución. Es la **misma** tabla que el compilador
  SQL de B.1 usará para generar la cadena de `REPLACE` equivalente: sin
  funciones SQLite personalizadas y sin columnas nuevas.
- `normalize_filter_term(name)` = `fold_accents(normalize_tag_name(name))`.
  `normalize_tag_name` conserva su comportamiento (NFC + `casefold` + espacios
  colapsados, **sin plegar**): la identidad de etiquetas del ADR 0006 no cambia.
  La enmienda de S1 aclara que el plegado afecta **solo a la comparación del
  filtro**, no a la identidad ni al esquema (`name_normalized` intacto).
- `FilterExpr` es una unión de los cinco tipos; los cinco son `frozen` y
  comparables por valor. `And`/`Or` son binarios y se asocian a la izquierda:
  `a b c` → `And(And(a, b), c)`; `a, b, c` → `Or(Or(a, b), c)`.
- `parse_filter` recorta la entrada con `strip()`; los offsets son índices
  0-based sobre esa cadena recortada. `off` (case-insensitive) y la cadena vacía
  devuelven `None`, que es el `filter_expr=None` de las fases B y C.
- Gramática mínima: `#tag` y `%lugar` con nombre sin comillas hasta espacio,
  coma o paréntesis, o con comillas inmediatas (`#"cumpleaños 2024"`,
  `%"nueva york"` sin espacio entre prefijo y comilla); `/texto/` literal hasta
  la siguiente `/`, con espacios, comas y paréntesis dentro como texto; espacio
  = AND, coma = OR, paréntesis = agrupación; **AND enlaza más fuerte que OR**
  (D1). `#david, #eva #fav` ⇒
  `Or(TagTerm("david"), And(TagTerm("eva"), TagTerm("fav")))`.
- Mensajes exactos de `FilterSyntaxError` (el bloque `{offset}` se sustituye por
  el decimal correspondiente), todos con `str(exc)` carácter a carácter:
  `falta ')' en la posición {offset}` (offset del `(` sin cerrar),
  `')' sin '(' en la posición {offset}` (offset del `)` huérfano),
  `/texto/ sin cerrar en la posición {offset}` (offset del `/` de apertura),
  `nombre sin cerrar en la posición {offset}` (offset de la `"` de apertura) y
  `término vacío en la posición {offset}` (offset del prefijo `#`/`%` sin nombre
  o de la coma sin término a la izquierda).
- El parser es **puramente sintáctico**: no abre catálogo, no valida etiquetas
  contra `tag_catalog` (D3), no crea etiquetas y no importa Qt, `ui`, ni SQL.
  `core/filter_query.py` importa solo `dataclasses`, `__future__` y
  `foto.storage.tags`, con el mismo patrón que `core/library.py`.

---

## 3. Tareas

### [ ] S1 — Enmienda de `docs/adr/0006-etiquetas.md` (precondición, sin código)

1. Añade una nota de enmienda fechada 2026-11-29 junto a las notas de revisión
   del inicio del ADR, con el mismo estilo que las notas de 2026-11-12 y
   2026-11-24. La nota declara que sustituye el contrato de filtrado en memoria
   de las Decisiones 11 y 13 por `:filter` con gramática compilada a SQL antes
   de materializar, y que **no** es un ADR 0012 nuevo.
2. Registra en esa nota, de forma compacta y verificable:
   - D1–D9 según informe § 6 (AND antes que OR y paréntesis mandan; gramática en
     `core/` y SQL en `storage/`; validación de etiquetas en la UI contra
     `tag_catalog` sin crear etiquetas; `confirmed` + `suggested`, nunca
     `rejected`; `%` sobre `place_*` sin red; plegado de acentos compartido
     **solo en la comparación del filtro**; `LIKE` sobre columnas explícitas con
     escape de `%` y `_`; recuentos «N de M» con M = total del catálogo; `Esc` o
     un nuevo `filter` cancelan la consulta en curso).
   - El cierre de P1–P14: P6–P8 y P11–P14 se implementan en A–C; P1–P5 y P9
     quedan diferidos sin autorización; P10 resuelta por el indicador de
     actividad; sin Fase D autorizada; `off` es solo de sesión y el arranque
     sigue aplicando `#fav` por defecto (ADR 0011 intacto); retirada total de
     `:tag` sin alias; sin cambios de esquema.
3. Aclara la Decisión 5 **sin modificarla**: el plegado introducido por D6 no
   altera la identidad de las etiquetas (`normalize_tag_name` y
   `name_normalized` siguen sin plegar, `año` ≢ `anio`), solo la comparación de
   los términos del filtro. Añade una nota equivalente en las Decisiones 11 y 13
   y en «Decisiones pendientes y riesgos» cada vez que `:tag` aparece como filtro,
   conservando el texto histórico.
4. Verifica con `git diff -- docs/adr/0006-etiquetas.md` que el diff contiene
   únicamente la nota nueva y esas notas de sustitución. No toques ADR 0011,
   `README.md`, `docs/diseno-ui.md`, `src/foto/resources/ayuda.md`, los prompts
   ni el esquema.

> Nota: la enmienda es la precondición de § 8. No la escribas como ADR nuevo,
> no reescribas el ADR y no cambies decisiones ya cerradas.

### [ ] S2 — A.1: helper de plegado compartido en `src/foto/storage/tags.py`

1. Añade `ACCENT_FOLD_TABLE`, `fold_accents` y `normalize_filter_term` según la
   API de § 2, junto a `normalize_tag_name`, con type hints y docstrings en
   español. La tabla es finita y explícita; el mismo orden de pares servirá en
   Fase B para generar los `REPLACE` de la comparación SQL.
2. No cambies ni una línea de `normalize_tag_name`, `TagError` ni
   `find_tag_by_name`. No añadas columnas, migraciones ni funciones SQLite
   personalizadas. No importes Qt.
3. Verificación: la ejecuta S4; no hay medición de rendimiento en esta fase.

> Nota: no «arregles» `normalize_tag_name` para que pliegue acentos: eso rompería
> la Decisión 5 del ADR 0006 y `tests/test_tags.py`. El plegado vive solo en el
> camino del filtro.

### [ ] S3 — A.1–A.3: `src/foto/core/filter_query.py`

1. Crea el módulo con los cinco dataclasses `frozen`, la unión `FilterExpr`,
   `FilterSyntaxError` con `.offset` y `parse_filter(text) -> FilterExpr | None`
   según § 2.
2. Tokeniza en un solo paso sobre la cadena recortada: `#`/`%` con nombre
   simple o entre comillas, `/.../`, `(`, `)`, espacio (AND) y coma (OR).
   Aplica `normalize_filter_term` a `#`/`%` y `fold_accents` al contenido de
   `/.../`. Construye el AST con precedencia AND > OR y asociación a la
   izquierda; los paréntesis fuerzan el orden.
3. Levanta `FilterSyntaxError` con los mensajes literales y los offsets de § 2.
   `off` y la entrada vacía devuelven `None` sin errores. Ningún término crea
   ni valida etiquetas: eso es responsabilidad de la Fase C.
4. Sin Qt, sin SQL, sin catálogo, sin estado global y sin dependencias nuevas.
   La ejecuta S4; no hay bench en esta fase.

> Nota: no añadas negación, comodines, rangos, GPS, filtros guardados ni
> autocompletado (P1–P5 y P9 diferidos). No unifiques `/` con `/texto/` (P8).
> No añadas `core/filter_query.py` a `_PURE_SOURCES` en
> `tests/test_presentation.py`: esa tupla cubre módulos de `ui/`.

### [ ] S4 — A.4: `tests/test_filter_query.py`

1. Crea el fichero sin fixture `qapp` y sin importar PySide6: son tests puros.
   Importa `normalize_tag_name` y `normalize_filter_term` para demostrar que el
   plegado del filtro no cambia la identidad de etiquetas.
2. Fija al menos estos casos, con nombres explícitos:
   - `test_parse_filter_precedence_and_associativity`: `#david, #eva #fav` →
     `Or(TagTerm("david"), And(TagTerm("eva"), TagTerm("fav")))`; `a b c` y
     `a, b, c` anidados a la izquierda.
   - `test_parse_filter_parentheses_override_and_nest`: `(#david, #eva) #fav` →
     `And(Or(...), TagTerm("fav"))`, con al menos un nivel de paréntesis anidados.
   - `test_parse_filter_locations_and_text`: `%madrid` → `LocationTerm`,
     `/texto/` → `TextTerm`; en `/dos palabras, (literal)/` la coma, los
     paréntesis y los espacios permanecen en el texto.
   - `test_parse_filter_folds_accents_in_every_term`: `#ANIO` → `name == "anio"`,
     `%Málaga` → `name == "malaga"`, `/Málaga/` → `text == "malaga"`; además
     `normalize_tag_name("año 2024") == "año 2024"` y
     `normalize_filter_term("AÑO 2024") == "ano 2024"`.
   - `test_parse_filter_quoted_names`: `#"cumpleaños 2024"` y
     `%"nueva york"` —sin espacio entre prefijo y comilla— producen un único
     término con los espacios colapsados por `normalize_tag_name`.
   - `test_parse_filter_off_and_empty_are_none`: `"off"`, `" OFF "`, `""` y
     `"   "` devuelven `None`; `#off` es un `TagTerm`, no `None`.
   - `test_parse_filter_syntax_errors_are_exact`: `/texto` →
     `/texto/ sin cerrar en la posición 0`; `(#fav` →
     `falta ')' en la posición 0`; `#fav)` → `')' sin '(' en la posición 4`;
     `#"ana` → `nombre sin cerrar en la posición 1`; `, #fav` →
     `término vacío en la posición 0`. Comprueba `str(exc)` y `.offset`.
   - `test_parse_filter_is_pure`: no abre catálogo ni crea etiquetas (la firma
     de `parse_filter` no admite conexión) y los AST son inmutables
     (`dataclasses.FrozenInstanceError` al asignar).
3. Verifica el fichero suelto antes de seguir:

   ```sh
   uv run pytest -q tests/test_filter_query.py
   ```

> Nota: no pruebes UI, worker, SQL, recuentos, pinned ni comandos: eso son las
> fases B y C. No modifiques `tests/test_tags.py` ni `tests/test_ui_tags.py`.

### [ ] S5 — Verificación y reporte

1. Ejecuta desde la raíz del repo:

   ```sh
   git status --short
   git diff --stat
   uv run pytest -q
   uv run ruff check .
   ```

2. Comprueba: suite completa en verde con los tests nuevos (1254 previos más
   los añadidos, o el total real si ha cambiado), `ruff` limpio, y que los
   únicos ficheros nuevos son `src/foto/core/filter_query.py` y
   `tests/test_filter_query.py`; modificados, solo `docs/adr/0006-etiquetas.md`
   y `src/foto/storage/tags.py`, además de este prompt como registro. Confirma
   que `prompts/filtro-lenguaje-consultas.md` sigue exactamente como estaba.
3. Rellena § 6 con tests nuevos, total real de la suite, resultado de `ruff`, el
   diff del ADR y las desviaciones. **No hagas commit ni push.**

> Nota: si una verificación falla, marca la tarea como no cerrada y corrígela
> antes de continuar; no reordenes ni borres tareas del resumen.

---

## 4. Fuera del alcance de este prompt

- **Fase B** (`B.1`–`B.5`): `storage/filter_sql.py`, `compile_filter`, la API de
  `Catalog` (`list_present_files(filter_expr=...)` y `count_present_photos`),
  la propagación por `core/library.py` y `ui/app.py`, el banco sintético y todas
  las cifras de § 4.
- **Fase C** (`C.1`–`C.8`): `:filter`, `filter off`, el worker de recarga, `/`
  acotado, pinned «estableciendo filtro…», el token `"filter"` del indicador,
  manejo de documentos y tests de UI.
- **Fase D** y propuestas P1–P5 y P9: diferidas, sin autorización; no se
  implementan ni se deciden aquí. P6–P8 y P11–P14 solo se registran en la
  enmienda de S1.
- Cambios en `normalize_tag_name`, `name_normalized`, esquema, migraciones,
  ADR 0011, ADR 0012, `README.md`, `AGENT.md`, ayuda integrada,
  `docs/diseno-ui.md`, comandos, teclas, textos visibles ni recuentos.
- Cambios en `tests/test_tags.py`, `tests/test_ui_tags.py` ni en
  `tests/test_presentation.py` (incluida su tupla `_PURE_SOURCES`).
- Modificar `prompts/filtro-lenguaje-consultas.md`, los prompts del indicador ni
  cualquier otro prompt distinto de este fichero, que solo se actualiza como
  registro de tareas.
- Nuevas dependencias, commits, pushes, cambios de configuración de git o
  escritura en los originales de la fototeca del dueño.

---

## 5. Definición de done

- [ ] `docs/adr/0006-etiquetas.md` enmendado solo con la nota de 2026-11-29 y las
       notas de sustitución de S1; sin ADR nuevo, sin esquema y sin tocar la
       identidad de etiquetas.
- [ ] `src/foto/storage/tags.py` con `ACCENT_FOLD_TABLE`, `fold_accents` y
       `normalize_filter_term`, reutilizables por Fase B; `normalize_tag_name`
       intacto.
- [ ] `src/foto/core/filter_query.py` puro, sin Qt, con AST inmutable,
       precedencia AND > OR, paréntesis, comillas, plegado de acentos, `off` →
       `None` y mensajes de error literales con offset.
- [ ] `tests/test_filter_query.py` cubre precedencia, asociatividad, paréntesis,
       anidamiento, lugares, texto literal, acentos, comillas, `off`, errores
       exactos e inmutabilidad; sin `QApplication`.
- [ ] Suite completa en verde con el total real de tests y
       `uv run ruff check .` limpio.
- [ ] § 6 rellenado; sin commits ni pushes y sin ficheros nuevos en el repo
       aparte de los dos indicados.

---

## 6. Reporte de ejecución (rellenar al terminar)

**Tests nuevos:** (rellenar: número y cobertura de `tests/test_filter_query.py`).
**Suite completa:** (rellenar: total real de passed y número previo; colectación
verificada con `pytest --collect-only -q`). **`uv run ruff check .`:**
(rellenar: limpio / incidencias).

| Ítem verificado | Resultado |
| --- | --- |
| Enmienda de ADR 0006 | (rellenar: diff real — nota nueva, D1–D9, cierre de P1–P14, aclaración de Decisión 5; sin ADR 0012) |
| Helper de plegado | (rellenar: tabla explícita; `normalize_tag_name` intacto; `test_tags.py` y `test_ui_tags.py` sin cambios) |
| AST y precedencia | (rellenar: resultados de los casos de S4) |
| Errores y offsets | (rellenar: mensajes literales comprobados carácter a carácter) |
| Ficheros nuevos / modificados | (rellenar: listado real de `git status`) |

**Sin bench en la Fase A:** las hipótesis de memoria y latencia del informe § 4
se miden en Fase B con el banco sintético; aquí solo se comprueba la exactitud
de la gramática y del plegado compartido.

**Desviaciones:** las registradas en las notas `[x]` de S1–S5. (Rellenar con el
resumen de las principales.) **Sin commits ni pushes.**
