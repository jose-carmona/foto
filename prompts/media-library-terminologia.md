# Informe — Terminología: de «fototeca» a `Media library`

> **Plantilla de investigación y planificación.** Este documento **no ejecuta
> código**: produce evidencia, decisiones y un plan concreto que un prompt de
> ejecución (`_plantilla-ejecucion.md`) convertirá en tareas. Leer `AGENT.md` y
> `README.md` antes de empezar.

- **Fecha:** 2026-11-30
- **Ámbito:** todo el árbol versionado salvo binarios y `uv.lock`: `README.md`,
  `AGENT.md`, `pyproject.toml`, `docs/` (11 ADR + `diseno-ui.md`), `src/foto/`
  (núcleo, storage, indexer, transfer, UI y `resources/ayuda.md`), `prompts/`,
  `scripts/` y `tests/`. Estado del árbol: `ccf6b28` (2026-11-30), limpio.
- **Estado:** informe / propuesta. No se ha modificado ningún fichero.
- **Objetivo:** adoptar **`Media library`** como término canónico en inglés para
  el conjunto completo de fotos **y vídeos**, y eliminar «fototeca»,
  «fotovideoteca» y «biblioteca» como *nombre del conjunto* en texto visible,
  documentación viva y mensajes de código. Umbral verificable: **0** apariciones
  de `fototeca|fotovideoteca` en `README.md`, `AGENT.md`, `pyproject.toml`,
  `docs/` y `src/`; **0** usos de «biblioteca» con sentido de «la colección»
  en esos mismos ficheros; suite y `ruff` en verde sin tocar esquema ni claves
  públicas de configuración; `:libraries` sustituye a `:locations`; decisión
  registrada enmendando los ADR 0001–0011, sin crear ADR nuevo.
- **Relacionado:** README § «Fase 6 — De fototeca a fotovideoteca» y
  «Fototeca de Apple Photos»; ADR 0009 § 4 (biblioteca híbrida foto+vídeo),
  ADR 0010 (ubicaciones), ADR 0008 (resolución), `prompts/_plantilla-investigacion-planificacion.md`,
  `prompts/_plantilla-ejecucion.md`. **Decisión cerrada (2026-12-01):** no se
  crea ningún ADR nuevo; la decisión se registra **enmendando in situ los 11
  ADR ya acordados (0001–0011)**. ADR 0010 lleva el término canónico, el
  glosario y el comando `:libraries`; los otros diez ADR se actualizan de
  vocabulario sin alterar sus decisiones. No existe ADR 0012.

> **Reglas de este tipo de prompt:** distinguir siempre lo **medido** de la
> **hipótesis** y de la **propuesta**; toda cifra lleva un comando reproducible
> y las decisiones pendientes llevan recomendación. Sin tocar originales ni la
> fototeca del dueño, sin dependencias nuevas, sin commits ni pushes.

---

## 0. Misión / resumen ejecutivo

Hoy conviven tres nombres para la misma cosa: **«fototeca»** (nombre elegido en
README, ADRs y mensajes), **«biblioteca»** (sinónimo usado en la UI, docstrings,
CLIs y casi todos los tests) y **`library`** (identificadores, sección TOML,
variable de entorno, tablas del catálogo). El roadmap ya prevé el salto:
README Fase 6 «De fototeca a fotovideoteca», ADR 0009 § 4 y ADR 0010 § 368
reconocen que una biblioteca de Apple es híbrida foto+vídeo, pero el vocabulario
sigue siendo de foto: `IMAGE_EXTENSIONS` excluye `.mov`/`.mp4`, la UI dice
«visor de fotos», «rejilla de fotos», «no hay fotos» y la ayuda «Buscar fotos».

Se decide adoptar **`Media library`** como término canónico del conjunto
completo. La consecuencia no es una traducción masiva del proyecto a inglés,
sino una **disciplina de vocabulario**: el nombre del conjunto pasa a ser
`Media library` en prosa y texto visible (con glosa la primera vez en los
documentos en español); las palabras «foto» y «vídeo» siguen usándose cuando se
habla de un ítem concreto; y los identificadores, claves de configuración y
esquema SQLite quedan **congelados** para no romper compatibilidad. Tampoco se
crea un ADR nuevo: la decisión se escribe dentro de los ADR ya acordados, que se
enmiendan in situ. El comando de bibliotecas pasa a ser `:libraries`, para no
confundirse con la localización GPS (`g m`, `:sort location`).

| ID | Hallazgo / palanca | Tipo | Prioridad | Esfuerzo | Riesgo |
| --- | --- | --- | --- | --- | --- |
| A1 | 115 apariciones de «fototeca» en documentación viva (12 ficheros), 44 en `src/`, 5 de «fotovideoteca» | Corrección de vocabulario | P0 | M | Bajo |
| A2 | 109 usos de «biblioteca» en docs y 53 en `src/` como sinónimo del conjunto, conviviendo con `library` en identificadores | Corrección de vocabulario | P0 | M | Medio |
| A3 | Texto visible que asume solo fotos: «Seleccionar fototeca», «visor de fotos», «rejilla de fotos», «no hay fotos», «Buscar fotos», «filtrar fotos» | Corrección de UI | P0 | S | Medio |
| A4 | README Fase 6 y ADR 0009/0010 ya anticipan vídeo: el cambio de término cierra una deuda documental, no introduce una feature | Alineación de roadmap | P1 | XS | Bajo |
| A5 | `tests/test_ui_documented_features.py` exige paridad `COMMANDS` ↔ ayuda ↔ `docs/diseno-ui.md` | Restricción de contrato | P0 | S | Alto |
| A6 | Mensajes y plantillas de config con texto asertado en tests (`"cargando el resto"`, `"no crea la biblioteca"`, comentario `# Solo hace falta si…`) | Restricción de test | P0 | S | Medio |
| A7 | `docs/adr/0010-fototeca-distribuida.md` está enlazado por nombre en README, AGENT y otros ADR: renombrarlo rompe enlaces | Restricción de enlaces | P1 | XS | Alto |
| A8 | 15 apariciones en `prompts/` y 31 en `tests/` (casi todas `tmp_path / "biblioteca"`): registros históricos y nombres de fixture | Decisión de alcance | P1 | XS | Bajo |
| A9 | `:locations` se confunde con la localización GPS (`g m`, `photos.gps_*`, `:sort location`) aunque muestra las ubicaciones de la `Media library` | Corrección de UI | P1 | XS | Medio |

**Regla de trabajo propuesta:** cerrar las enmiendas de los ADR → fijar glosario y qué se congela
→ documentación viva → texto visible y docstrings →tests de contrato →
verificación con `grep`. Los IDs son etiquetas; la prioridad real es la columna
`Prioridad`.

### Glosario propuesto (contrato de términos)

| Concepto | Término canónico | No usar | Nota |
| --- | --- | --- | --- |
| Conjunto completo de fotos y vídeos del usuario | `Media library` | fototeca, fotovideoteca, biblioteca, *photo library* | Primera mención en español: «la `Media library` (biblioteca de fotos y vídeos)». |
| Raíz física declarada en `config.toml` | ubicación de la `Media library` | «raíz de la fototeca» | El modelo de ADR 0010 no cambia. |
| Directorio de metainformación | `.foto/` | — | nombre de directorio congelado. |
| Un ítem individual | foto / vídeo / **medio** cuando hable de ambos | «foto» como sinónimo de «ítem» | «no hay medios», «visor de medios», «N medios no visibles». |
| Biblioteca de Apple Photos | `Apple Photos library` / paquete `.photoslibrary` | traducir el nombre del producto | `Photos Library.photoslibrary`, `Photos.sqlite` se conservan tal cual. |
| Identificadores y esquema | `library`, `photos`, `photo_hash`, `Photo`, `LibraryScanner`, `FOTO_LIBRARY` | renombrar «por estilo» | congelados; ver § 3 Fase D. |
| Comando de bibliotecas | `:libraries` | `:location`, `:locations`, `:library` | Muestra las `Media library` disponibles: cada fila es una ubicación declarada en `config.toml` (nombre, tier, ruta, estado y nº de medios). `:sort location` sigue siendo geográfico. |

---

## 1. Estado actual, evidencia y método

**Método:** revisión estática del árbol en `ccf6b28` y conteo de ocurrencias.
**No se ha ejecutado la suite** para este informe: el estado verde es el
registrado en `prompts/indicador-actividad-ui.md` § 10 (1282 tests con GC
desactivado). Toda cifra de este apartado es **medida**; toda propuesta es
**hipótesis** hasta que se ejecute el prompt de ejecución.

**Comandos reproducibles** (`rg` no está instalado en este entorno; se usa
`grep -r`/Python):

```sh
git status --short
git log -1 --format='%H %ad' --date=short
grep -rniE 'fototeca|fotovideoteca' --include='*.md' --include='*.py' --include='*.toml' \
  README.md AGENT.md pyproject.toml docs src
grep -rniE 'biblioteca|photo library|Photos Library|galería' \
  README.md AGENT.md pyproject.toml docs src
grep -rn '"[^"]*\(foto\|fototeca\|biblioteca\|library\|media\)[^"]*"' src/foto/ui
```

**Línea base medida** (conteo insensible a mayúsculas, ficheros
`.py`/`.md`/`.toml`, excluyendo `.git`, `.venv`, cachés y `uv.lock`):

| Término | Total | Ficheros | Docs (12 f.) | `src/` (18 f.) | Tests (26 f.) | `prompts/` (10 f.) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `fototeca` | 205 | 49 | 115 | 44 | 31 | 15 |
| `fotovideoteca` | 5 | 3 | 5 | 0 | 0 | 0 |
| `biblioteca` | 393 | 65 | 109 | 53 | 196 | 25 |
| `library` (cualquier contexto) | 1164 | 64 | — | — | — | — |
| `Photos Library` (nombre de producto) | 7 | 3 | 7 | 0 | 0 | 0 |
| `galería` | 1 | 1 | 1 | 0 | 0 | 0 |

**Desglose / evidencia principal.** Citar siempre por función o sección además
de por línea: las líneas son una foto y se desplazan.

### Documentación viva (Fase B)

| Fichero | `fototeca` | `fotovideoteca` | `biblioteca` | Puntos concretos |
| --- | ---: | ---: | ---: | --- |
| `README.md` | 28 | 1 | 19 | L3 definición; L5 «archivo fotográfico»; L16 ruta `<fototeca>/.foto/thumbs/`; L25 «biblioteca visual»; L39 «migración entre bibliotecas»; L78, L136 (Fase 6), L174, L183, L229–234 (lista de ADR), L251, L261–262, L271–274 (tabla de resolución), L286, L312, L337, L340, L379 (§ «Fototeca de Apple Photos»), L421, L454–455, L513, L548, L560, L610 |
| `AGENT.md` | 13 | 0 | 5 | L5 definición; L51, L62, L88 rutas `<fototeca>/.foto/`; L201, L207, L210 (enlace ADR 0010), L219, L222, L227, L252, L270 («Fototeca de Apple Photos») |
| `pyproject.toml` | 1 | 0 | 0 | L4 `description = "Fototeca local-first en Python + Qt"` |
| `docs/diseno-ui.md` | 7 | 0 | 2 | L4 fecha/revisión, L8–9 ámbito y enlace, L68 declaración, L334 descripción de `:libraries`, L618/L620 recordatorios del panel, L654 flujo de primera ejecución, L703/L706 panel de bibliotecas de medios |
| `docs/adr/0001-configuracion.md` | 6 | 0 | 0 | L1 título implícito, L12, L47 comentario de config, L59, L63, L67 árbol `<fototeca>/`, L95 |
| `docs/adr/0002-indexado.md` | 6 | 0 | 10 | L1 título «Indexado de la fototeca», L16, L44, L88, L330, L342 |
| `docs/adr/0003-consumo-del-indice-desde-el-visor.md` | 2 | 0 | 7 | L10, L27; L83 «mostrar la galería» |
| `docs/adr/0004-cache-de-miniaturas.md` | 3 | 0 | 2 | L21, L28 rutas; L89 «abrir la fototeca» |
| `docs/adr/0005-fases-y-geocodificacion.md` | 0 | 0 | 5 | «biblioteca» en prosa |
| `docs/adr/0006-etiquetas.md` | 0 | 0 | 5 | ídem |
| `docs/adr/0007-exportar-importar-metadatos.md` | 2 | 0 | 18 | L167, L294 rutas `--out` |
| `docs/adr/0008-resolucion-de-ubicaciones.md` | 26 | 0 | 5 | L1 título; L23 cadena de resolución (obsoleta: `--library` ya no existe); L34 `Photos Library.photoslibrary`; L63 «Cadena 2 — Fototeca (sin cambios)»; L81, L94, L111–113, L122–127, L135, L169, L176, L181, L191, L195, L208–209, L213, L217, L231 |
| `docs/adr/0009-indexado-apple-photos.md` | 10 | 2 | 16 | L1 título; L6 nombre de producto; L45–47 «Una fototeca real de Apple es híbrida foto+vídeo … evolución a fotovideoteca»; L102, L109, L139, L188, L255, L284, L437–438 |
| `docs/adr/0010-fototeca-distribuida.md` | 11 | 2 | 3 | L1 título; L6, L22, L32, L70, L101, L148, L269, L301, L368 («Vídeo (fotovideoteca)»), L428, L442, L485 («Feature futura: vídeo/fotovideoteca») |
| `docs/adr/0011-arranque-progresivo.md` | 0 | 0 | 1 | «biblioteca» en prosa |

### Código: texto visible, mensajes y docstrings (Fase C)

| Fichero | Conteo | Puntos concretos |
| --- | ---: | --- |
| `src/foto/__init__.py` | 1 | L1 docstring `foto - fototeca local-first.` |
| `src/foto/indexer/__init__.py`, `__main__.py` | 1 + 0 | docstring del indexador |
| `src/foto/indexer/cli.py` | 5 | L33, L49, L60, L93 (`help` del comando), L175 error de paquete anómalo |
| `src/foto/core/indexing.py` | 1 + mensajes | L1 docstring; resumen JSON `photos`/`duplicate_photos`/`pruned_photos` (claves congeladas); L448 «sus fotos no se tocan»; L456 política Apple; L530 «acceso con fotos borradas»; L790 fase `geocode` |
| `src/foto/core/scanner.py` | 5 | L19, L31, L60, L116 mensaje de error, L120 |
| `src/foto/core/library.py`, `core/errors.py` | 2 + 2 | docstrings «Lógica de biblioteca», «La biblioteca no existe…», «Error al recorrer la biblioteca» |
| `src/foto/storage/catalog.py` | 1 | L1 docstring «Catálogo SQLite reconstruible de la fototeca» (tablas `photos` congeladas) |
| `src/foto/storage/config.py` | 7 | L32, L103 docstrings; L286; L392; **L458, L523, L559** comentarios generados `# … "/ruta/a/fototeca"` (texto observable por tests) |
| `src/foto/storage/resolver.py` | 2 + L99 | L3 docstring; L99 mensaje «FOTO_LIBRARY ya no declara la fototeca…» |
| `src/foto/storage/apple_photos.py`, `storage/library.py`, `storage/lock.py` | 1 + 1 + 1 | L30 docstring; L23 docstring; L43 error «Otro proceso está indexando esta biblioteca» |
| `src/foto/transfer/cli_export.py`, `cli_import.py` | 2 + 1 | L32/L43 docstring; L87 help `--out`; L176/L217 mensaje de error; L225 «no crea la biblioteca» (**asertado en test**) |
| `src/foto/ui/app.py` | 9 | L52 docstring; L72 `description="Visor de la fototeca local."`; L200/336/434/543 error «No hay catálogo en la metainformación de la fototeca…»; L568–569; **L906 pinned «cargando el resto de la biblioteca…»** (**asertado**); L1170 diálogo «Seleccionar fototeca» |
| `src/foto/ui/commands.py` | 1 + L24 | L26 `Command("locations", …)` → `Command("libraries", "bibliotecas de medios disponibles")`; L24 «filtrar fotos» → «filtrar medios» |
| `src/foto/ui/locations.py`, `ui/models.py` | 2 + 1 | L7 y L84 docstring del panel → «Panel de bibliotecas de medios»; L42 «foto/fotos» → «medio/medios»; `models.py` L62/L137 docstrings |
| `src/foto/ui/presentation.py` | 1 + L217 | L205 «Fotos fantasma»; L217 «foto/fotos» del banner |
| `src/foto/ui/thumbnails.py` | 1 | L259 «Cambia la caché … al abrir otra fototeca» |
| `src/foto/ui/canvas.py`, `ui/grid.py`, `ui/panels.py`, `ui/window.py` | — | nombres accesibles «visor de fotos» (canvas L405), «rejilla de fotos» (grid L199); «no hay fotos» (window L1699/L1728); referencias a `:locations` en window L204/L584/L1148/L2108/L2477/L2481; «Buscar fotos» (ayuda L20); ventana `foto — <ruta>` (app L1089, nombre de app congelado) |
| `src/foto/resources/ayuda.md` | 2 | L85 descripción de `:libraries`; L104 «La `Media library` puede repartirse…»; en las tablas cambia `:locations` → `:libraries` y la columna de acción; los nombres `:q`, `:sort`, `:filter`, `:help` y `:sort location` **no** |

### Tests y registros históricos (alcance decidido en § 6)

- `tests/`: 31 «fototeca», 196 «biblioteca». Casi todos son `tmp_path / "biblioteca"`,
  docstrings y comentarios: **no se renombran** (detalle de implementación).
  Sí se actualizan las aserciones de texto visible:
  `tests/test_ui_progressive.py:1003` y `tests/test_ui_two_phase_startup.py:556`
  (`"cargando el resto"` sigue siendo substring seguro si se reescribe la frase),
  `tests/test_transfer_import.py:814` (`"no crea la biblioteca"`),
  `tests/test_config_persistence.py:307` (comentario generado),
  `tests/test_ui_locations.py:287/303/319` (`_run_command("locations")` →
  `"libraries"`; docstrings en L3/L129/L162),
  `tests/test_config_persistence.py:53/62/80/…` (rutas de ejemplo «fototeca»,
  solo si se decide cambiar las plantillas de `config.py`), y cualquier test que
  compare mensajes de `core/indexing.py` o `resolver.py`.
- `prompts/`: 15 «fototeca», 25 «biblioteca» en 10 ficheros de informes
  ejecutados. **No se reescriben**: son registro histórico. Solo se actualizan
  las dos plantillas (`_plantilla-investigacion-planificacion.md` L18 y
  `_plantilla-ejecucion.md`) y se añade una nota de adopción en este informe.
- `scripts/bench_arranque.py`: 10 «biblioteca» en nombres de variable/ruta de
  banco sintético; congelado por ser código de medición, no vocabulario de producto.

**Limitaciones:** no se ha medido el coste de ejecutar la suite tras el cambio;
no se ha verificado visualmente el texto en tema claro/oscuro ni el efecto de
sustituir nombres accesibles en lectores de pantalla; no se han abierto los
ADR uno a uno más allá de las líneas citadas, por lo que el inventario de
`docs/adr/0005`–`0007` y `0011` es por conteo y debe completarse durante la
Fase B con `grep` fichero a fichero.

---

## 2. Diagnóstico

**Cadena causal.** El nombre «fototeca» se eligió cuando el producto solo
indexaba imágenes (ADR 0002). El código, en cambio, adoptó `library` como
abstracción (sección `[library]`, `LibraryScanner`, `library_path`, tabla
`photos`). Cuando el roadmap incorporó vídeo (README Fase 6, ADR 0009 § 4,
ADR 0010 § 368), se añadió el término Puente «fotovideoteca» en tres sitios en
vez de revisar el vocabulario base. Resultado: tres palabras para una misma
colección y una UI que sigue diciendo «fotos» cuando ya existen ficheros `.mov`
en los fixtures (`tests/fixtures/apple-photoslibrary/…/B2222222….mov`).

**Síntoma vs. causa raíz.** El síntoma es «el texto no nombra lo que la app
guarda»; la causa es que no existe un glosario con una decisión de qué se
traduce y qué se congela. Cambiar cadenas sin esa decisión produciría una
mezcla peor: mensajes mitad en español, identificadores renombrados a medias y
enlaces de ADR rotos.

**Prototipos probados sin tocar el repositorio:** ninguno. Se descarta traducir
toda la documentación al inglés: 205 + 393 sustituciones incluyen ADRs
históricos y contratos de configuración, y no aporta al objetivo (que es el
*término* del conjunto, no el idioma del proyecto). Se descarta renombrar la
tabla `photos`: exigiría migración de esquema y rompería `foto-export`/`foto-import`.
Se descarta crear un ADR 0012: el 2026-12-01 se decidió enmendar los 11 ADR ya
acordados, que es donde vive hoy el contrato de cada subsistema.

**Matiz importante.** «Media library» es el nombre del **conjunto**; no debe
sustituir a «foto» cuando se habla de un ítem real. En `core/indexing.py` los
contadores `photos_total`, `duplicate_photos`, `pruned_photos` siguen siendo
correctos mientras el índice solo contenga fotos; el día que se indexen vídeos
habrá que revisarlos en su feature (Fase 6), no en este cambio de vocabulario.
La regla práctica es: **donde el texto signifique «todos los ítems», usar
«medios»/`Media library`; donde signifique «ítem fotográfico», conservar
«foto»**.

---

## 3. Propuesta concreta por fases

> Cada punto indica fichero, sección/función y cambio exacto. Las fases
> condicionadas se marcan como tal y exigen autorización explícita.
> **Precondición de la Fase B:** enmiendas de los ADR 0001–0011 cerradas (Fase A).

### Fase A — Decisión y glosario (impacto: habilita todo lo demás)

**A.1 — Enmiendas in situ de los ADR 0001–0011 (no ADR nuevo).** No se crea
`docs/adr/0012-media-library.md`. La decisión se registra dentro de los ADR ya
acordados, en sus propios ficheros y con sus números:

- `docs/adr/0010-fototeca-distribuida.md` lleva el registro de la decisión:
  (1) término canónico `Media library` y su glosa; (2) el glosario del § 0;
  (3) la lista de identificadores congelados del § 3 D; (4) que «foto» sigue
  vigente para ítems individuales; (5) que los nombres de Apple y el sufijo
  `.photoslibrary` no se traducen; (6) que `:locations` pasa a `:libraries` y
  que `:sort location` sigue siendo geográfico; (7) que los informes de
  `prompts/` son registros históricos y no se reescriben.
- Los otros diez ADR (0001–0009 y 0011) reciben una nota de adopción de una
  línea: «Vocabulario: `Media library`; véase la enmienda de ADR 0010», sin
  cambiar sus decisiones, y conservan sus nombres de fichero (D5).
- `README.md` § «Decisiones arquitectónicas» actualiza los títulos de las
  entradas existentes; **no se añade una fila nueva** de ADR 0012.

**A.2 — Plantillas vivas.** En `prompts/_plantilla-investigacion-planificacion.md`
L18 y `prompts/_plantilla-ejecucion.md`: sustituir la frase «sin tocar
originales ni la fototeca del dueño» por «sin tocar los originales ni la
`Media library` del dueño». Es el único cambio permitido en `prompts/`
además de este informe.

**Impacto esperado (fase A sola):** ningún cambio visible; contrato cerrado
antes de tocar texto.

### Fase B — Documentación viva (impacto: el nombre deja de ser «fototeca»)

Regla de estilo: en prosa en español, primera mención
«la `Media library` (biblioteca de fotos y vídeos)» y, en adelante,
«la `Media library`». En títulos, usar `Media library` sin artículo. En rutas
`<fototeca>/.foto/…` → `<media library>/.foto/…`; en `config.toml` los comentarios
de ejemplo → `/ruta/a/media-library`.

**B.1 — `README.md`.** Reescribir los 28 puntos del inventario § 1. Cambios
estructurales: L3 definición; L136 «Fase 6 — `Media library`: soporte de vídeo
de extremo a extremo» (sustituye «De fototeca a fotovideoteca»); L379
«### `Media library` de Apple Photos»; L286 celda de la tabla de resolución
«`Media library`»; L234 entrada del ADR 0010 conservando el nombre de fichero;
L250 y L355 `:locations` → `:libraries`; L309/L381/L422
`Photos Library.photoslibrary` intacto. El índice de ADR solo actualiza
títulos: no se añade ninguna fila nueva.

**B.2 — `AGENT.md`.** Reescribir los 13 puntos, conservando los enlaces
`docs/adr/0010-fototeca-distribuida.md` (nombre de fichero congelado, § 6 D5) y
las claves `[[library.locations]]`, `[library].path`, `FOTO_LIBRARY`. L5:
«`foto` es una `Media library` local-first en Python + Qt…».

**B.3 — `pyproject.toml`.** L4:
`description = "Media library local-first en Python + Qt"`. Es metadato
visible en `uv`/índices; sin cambios en `name = "foto"` ni en entry points.

**B.4 — `docs/diseno-ui.md`.** L4, L8–9, L68, L334, L654, L703: sustituir el
nombre del conjunto. En la tabla de comandos de «Línea de comandos» cambiar
`:locations` → `:libraries`; el resto de celdas de la primera columna (`:q`,
`:sort`, `:filter`, `:help`) y `:sort location` se conservan porque
`test_ui_documented_features.py:_command_names` las parsea. L618/L620 y L706:
actualizar los recordatorios del panel al nuevo comando.

**B.5 — ADRs (ejecución de las enmiendas de A.1).** Reescribir título y prosa
en 0001, 0002, 0003, 0004, 0008, 0009 y 0010; «biblioteca» en 0005, 0006,
0007 y 0011; «galería» en 0003 L83 → «`Media library`». Los 11 ADR quedan
modificados in situ, con su numeración y nombre de fichero intactos (D5), y
sin crear ADR 0012. Casos especiales: ADR 0008 L23 describe `--library` como
cadena de resolución aunque ADR 0010 la retiró: actualizar la frase para
decir que la ubicación se declara solo en `config.toml` (congruente con
`resolver.py`), **sin alterar las decisiones del ADR**. ADR 0009 L45–47 y
ADR 0010 L368/L485: sustituir «fotovideoteca» por `Media library` y anotar que
la decisión de vídeo queda en la Fase 6.

**B.6 — `src/foto/resources/ayuda.md`.** L85 y L104; en las tablas cambiar la
columna de acción: «Buscar fotos» → «Buscar medios», «filtrar fotos» →
«filtrar medios», `:locations` → «bibliotecas de medios disponibles». En la
primera columna, `:locations` pasa a `:libraries`; los demás nombres (`:q`,
`:sort`, `:filter`, `:filter off`, `:help`) y `:sort location` no se tocan.
L114 también usa el comando nuevo.

**Impacto esperado (fase B sola):** documentación coherente; 0 apariciones de
`fototeca|fotovideoteca` en `docs/`, `README.md`, `AGENT.md` y `pyproject.toml`.

### Fase C — Texto visible y docstrings en código (impacto: cambio observable)

**C.1 — Mensajes y diálogos de `ui/`.** En `src/foto/ui/app.py`, `MainWindow`
y `_parse_args`: L72 `description="Visor de la Media library local."`, L1170
«Seleccionar Media library», L200/336/434/543 «No hay catálogo en la
metainformación de la Media library. Ejecuta 'foto-index' para crearlo.»,
L568–569 «No se encontró el índice de la Media library…». En L906, pinned
«cargando el resto de la Media library…» → actualizar los dos tests que
comprueban el substring «cargando el resto» (sigue válido). L1089
`f"foto — {self.library_path.name}"`: conservar `foto` (nombre de la app).

**C.2 — Nombres accesibles y estados vacíos.** `src/foto/ui/canvas.py:PhotoCanvas`
`setAccessibleName("visor de fotos")` → `"visor de medios"`;
`src/foto/ui/grid.py:PhotoGrid` `"rejilla de fotos"` → `"rejilla de medios"`;
`src/foto/ui/window.py:PhotoWindow._update_empty_state` «no hay fotos» →
«no hay medios»; `src/foto/ui/locations.py` y `presentation.py` recuentos
«foto/fotos» → «medio/medios» cuando cuentan ítems de todas las ubicaciones.
No se renombran clases (`Photo`, `PhotoGrid`, `PhotoWindow`): son
identificadores congelados.

**C.3 — Comandos y docstrings de UI.** `src/foto/ui/commands.py:COMMANDS`:
`:filter` → «filtrar medios (:filter <expresión>)» y `:locations` →
`Command("libraries", "bibliotecas de medios disponibles")`. En
`src/foto/ui/window.py:PhotoWindow._run_command` (L2108) reconocer `libraries`
en lugar de `locations`; actualizar las referencias de texto de L204, L584,
L1148, L2477 y L2481. En `src/foto/ui/locations.py` L7/L84, el título del panel
pasa a «Panel de bibliotecas de medios»; el módulo conserva su nombre de fichero
y sus clases (congelados, D6). Actualizar la celda de ayuda y
`docs/diseno-ui.md` en la Fase B para no romper el contrato. Docstrings de
`ui/{app,locations,models,presentation,thumbnails}.py` según inventario § 1.

**C.4 — CLI y núcleo.** `src/foto/indexer/cli.py:build_parser` y
`src/foto/transfer/cli_{export,import}.py`: `help` y mensajes de error con
«fototeca»/«biblioteca» → `Media library`, salvo `Photos Library.photoslibrary`,
`Photos.sqlite` y las claves `[[library.locations]]`/`FOTO_LIBRARY`.
`core/indexing.py`, `core/scanner.py`, `core/errors.py`, `core/library.py`,
`storage/{catalog,config,resolver,apple_photos,library,lock}.py`: docstrings y
mensajes según inventario. En `storage/config.py` las tres plantillas de
config comentada (L458, L523, L559) pasan a `/ruta/a/media-library`; actualizar
`tests/test_config_persistence.py` en consecuencia.

**C.5 — Tests de contrato y texto.** Actualizar únicamente los tests que
asertan texto modificado (lista de § 1) y añadir un test de regresión
`tests/test_media_library_terminology.py` que falle si reaparece
`fototeca|fotovideoteca` en los ficheros de la Fase B (lectura de archivos,
sin Qt). No renombrar fixtures `tmp_path / "biblioteca"` ni docstrings de tests.

**Impacto esperado (fase C):** el cambio pedido queda completo y visible; la
app sigue siendo `foto`, pero el conjunto que gestiona se llama `Media library`.

### Fase D — Condicionada: renombrado de identificadores (no autorizada)

Solo si el product owner aprueba explícitamente una migración mediante enmienda
de los ADR ya acordados (sin ADR nuevo) y prompt de ejecución separado: (D-a) renombrar la tabla `photos` a `media` y
`photo_hash` a `media_hash` — exige migración v8 y revisión de export/import;
(D-b) renombrar `[library]`/`FOTO_LIBRARY` a `[media_library]`/`FOTO_MEDIA_LIBRARY`
— rompe configuraciones existentes y ADR 0001/0008/0010; (D-c) renombrar el
fichero `docs/adr/0010-fototeca-distribuida.md` — exige actualizar todos los
enlaces; (D-d) renombrar el modelo `Photo` a `MediaItem`. **Nada de esto se
ejecuta** en las fases A–C. La recomendación es no hacerlo: el coste es alto y
el beneficio es estético.

---

## 4. Impacto estimado e hipótesis a medir

| Métrica | Hoy (medido) | Tras A+B+C | Naturaleza |
| --- | ---: | ---: | --- |
| `fototeca` en documentación viva | 115 | 0 | Medida / objetivo |
| `fototeca` en `src/` | 44 | 0 | Medida / objetivo |
| `fotovideoteca` en el árbol | 5 | 0 | Medida / objetivo |
| `biblioteca` con sentido de «conjunto» en docs y `src/` | 162 | 0 | Medida / objetivo |
| `Media library` en documentación viva | 0 | > 0 | Medida / objetivo |
| Tests colectados | 1282 (registrado en `ccf6b28`) | 1283 (nuevo test de regresión) | Registro / propuesta |
| Cambios de esquema, claves TOML o entry points | 0 | 0 | Diseño |
| ADR nuevos creados | 0 | 0 | Decisión D9 (2026-12-01) |

**Protocolo de medición:** ejecutar los comandos de § 1 antes y después;
reportar recuentos por grupo (docs / `src/` / tests / prompts). La suite se
ejecuta con `QT_QPA_PLATFORM=offscreen` y GC desactivado, como en
`prompts/indicador-actividad-ui.md` § 10, por el segfault intermitente
preexistente.

| Hipótesis | Cómo medir | Criterio para aceptarla |
| --- | --- | --- |
| El contrato docs↔comandos sobrevive al cambio de acciones | `uv run pytest tests/test_ui_documented_features.py` | en verde sin tocar las celdas de primera columna |
| Los mensajes asertados siguen coincidiendo | tests de UI, transfer y config | en verde tras actualizar las 6 aserciones listadas |
| Ningún enlace de ADR se rompe | `grep -rn '0010-fototeca-distribuida' README.md AGENT.md docs` | los enlaces siguen apuntando a un fichero existente |
| El cambio no altera el esquema | `git diff --stat` sobre `storage/catalog.py` | solo docstrings/mensajes, sin SQL nuevo |

---

## 5. Criterios de aceptación

1. `grep -rniE 'fototeca|fotovideoteca' README.md AGENT.md pyproject.toml docs src`
   devuelve **0** líneas.
2. `grep -rni 'biblioteca' README.md AGENT.md pyproject.toml docs src` devuelve
   **0** líneas con sentido de «el conjunto»; se permiten solo «biblioteca de
   Apple Photos» como nombre de producto y las referencias explícitas al
   glosario enmendado del ADR 0010.
3. Los ADR 0001–0011 quedan modificados in situ: ADR 0010 registra término
   canónico, glosario, congelados, alcance histórico y `:libraries`; los otros
   diez llevan la nota de adopción. **No existe ADR 0012** y el índice de
   `README.md` no gana una fila nueva.
4. UI: «Seleccionar Media library», «visor de medios», «rejilla de medios»,
   «no hay medios», «Buscar medios» y `:libraries` → «bibliotecas de medios
   disponibles»; la ventana sigue titulándose `foto — …`.
5. `COMMANDS` ↔ `ayuda.md` ↔ `docs/diseno-ui.md` en verde en los dos sentidos;
   el único nombre de comando que cambia es `:locations` → `:libraries` (en
   los tres sitios a la vez); `:sort location` y el resto de atajos no cambian.
6. Sin cambios en esquema SQLite, claves `[library]`/`FOTO_LIBRARY`, entry
   points, nombre de ficheros de ADR ni nombre de producto de Apple.
7. `uv run pytest` (1282 + 1) y `uv run ruff check .` completos; sin
   dependencias nuevas; sin tocar originales de la `Media library` del dueño.
8. `prompts/` solo cambia en las dos plantillas y en este informe; los informes
   de ejecución anteriores conservan su texto histórico.

---

## 6. Decisiones cerradas y abiertas

### Cerradas en este informe (recomendación adoptada; D14 cerrada el 2026-12-01)

| # | Decisión | Elección | Alternativa descartada |
| --- | --- | --- | --- |
| D1 | Término canónico | **`Media library`** | *photo library* (excluye vídeo), *photothèque* (raro), «fotovideoteca» (no es inglés) |
| D2 | Alcance del cambio | documentación viva + texto visible + docstrings | traducir todo el proyecto al inglés |
| D3 | Idioma de la prosa | se mantiene en español; `Media library` se usa como nombre propio con glosa en la primera mención | mezclar frases inglesas completas |
| D4 | Informes `prompts/` | registros históricos: no se reescriben; solo plantillas y nota de adopción | reescribir 10 informes ejecutados |
| D5 | Fichero ADR 0010 | se conserva `0010-fototeca-distribuida.md` y todos sus enlaces | renombrarlo: rompe enlaces sin beneficio funcional |
| D6 | Identificadores y esquema | congelados (`library`, `photos`, `photo_hash`, `Photo`, `FOTO_LIBRARY`, `.foto/`) | renombrarlos en esta feature |
| D7 | Nombres de Apple | `Apple Photos`, `Photos Library.photoslibrary`, `Photos.sqlite`, `.photoslibrary` intactos | traducirlos o «adaptarlos» |
| D8 | Palabra «foto» para ítems | se conserva cuando el ítem es fotográfico; «medio/medios» cuando se habla del conjunto | sustituir «foto» por «medio» en todas partes |
| D9 | Vehículo de registro | **enmiendas in situ de los ADR 0001–0011**; ADR 0010 lleva la decisión y los otros diez la nota de adopción | crear ADR 0012 (descartado el 2026-12-01); enmendar solo ADR 0010 |
| D10 | Fixtures y `scripts/bench_arranque.py` | no se renombran; son nombres locales de prueba/medición | homogeneizar 196 nombres de fixture sin valor de producto |
| D14 | Comando de bibliotecas | **`:libraries`** → «bibliotecas de medios disponibles»; `:sort location` se conserva | `:location`/`:locations` (confusión con GPS), `:library` (singular: oculta las varias raíces) |

### Abiertas (cerrar en las enmiendas de los ADR antes de la Fase B)

| # | Decisión | Recomendación | Alternativa descartada |
| --- | --- | --- | --- |
| D11 | Format de la glosa | «la `Media library` (biblioteca de fotos y vídeos)» solo en la primera mención de cada documento | repetir la glosa en cada aparición: ruido |
| D12 | Nombres accesibles | «visor de medios» / «rejilla de medios» | dejar «visor de fotos» hasta la Fase 6: contradice el objetivo |
| D13 | Contadores `photos_total`, `duplicate_photos`, `pruned_photos` | se conservan **en esta feature**; se revisarán cuando se indexen vídeos | renombrar las claves del resumen JSON: rompe consumidores |

---

## 7. Riesgos y mitigaciones

| Riesgo | Mitigación | Cómo se verifica |
| --- | --- | --- |
| Romper `test_ui_documented_features.py` al tocar las tablas | cambiar `:locations` → `:libraries` en las tres tablas y la columna de acción; el resto de celdas y la precedencia intactas | test en verde en ambos sentidos |
| Aserciones de texto (`cargando el resto`, `no crea la biblioteca`, comentario de config) queden obsoletas | lista explícita en § 1 y actualización en C.1/C.4/C.5 | suite completa |
| Enlaces a `0010-fototeca-distribuida.md` se rompan | D5: no renombrar ficheros de ADR | `grep` de enlaces + lectura del fichero |
| Confundir `Media library` con la biblioteca de Apple Photos | D7: nombres de producto intactos y glosa en la enmienda de ADR 0010 | revisión de README/ADR 0009 |
| Confundir `:libraries` con `:sort location` (GPS) | D14: descripción «bibliotecas de medios disponibles» y `:sort location` intacto | tablas de ayuda y diseño + `test_ui_documented_features.py` |
| Prosa mitad española, mitad inglesa ilegible | D3: nombre propio entre backticks y glosa única | revisión de estilo de los 12 ficheros |
| `fototeca` reaparezca en el código | test de regresión `tests/test_media_library_terminology.py` | grep de § 5 |
| Migrar identificadores «de paso» | Fase D condicionada, sin autorización | `git diff` sin cambios de esquema ni TOML |
| `FOTO_LIBRARY` se malinterprete como término nuevo | ADR 0010 enmendado congela la clave y explica que es legacy de configuración | criterio 6 |
| Se crea un ADR 0012 «por costumbre» | D9: decisión del 2026-12-01 de enmendar los 11 ADR existentes | `ls docs/adr/` y revisión del índice de README |

---

## 8. Orden de ejecución recomendado

1. **Fase A** (A.1–A.2) → enmiendas in situ de los ADR 0001–0011 y plantillas.
   Es el contrato; sin él no se escribe texto. D1–D10 y D14 ya están cerradas;
   cerrar D11–D13 durante esta fase, antes de la Fase B. No se crea ADR 0012.
2. **Fase B** (B.1–B.6) → prompt de ejecución `prompts/ejecutar-media-library-docs.md`.
   Documentación viva; aquí se cumple el objetivo principal de coherencia.
3. **Fase C** (C.1–C.5) → `prompts/ejecutar-media-library-ui.md`: texto visible,
   CLI, docstrings y tests de contrato. Es el único cambio observable.
4. **Verificación final:** comandos de § 5, suite con GC desactivado y
   `ruff`. Sin commits ni pushes.
5. **Fase D** — sin aprobación hoy. D-a…D-d requieren enmienda de los ADR ya
   acordados (sin ADR nuevo) y prompt separado.

**Qué no refactorizar ahora:** traducir los ADR al inglés, crear un ADR 0012,
renombrar la tabla `photos` ni `photo_hash`, tocar `[library]`/`FOTO_LIBRARY`,
renombrar `Fotos.photoslibrary` ni `Photos.sqlite`, renombrar el fichero ADR
0010, cambiar `:sort location` ni ningún otro comando que no sea `:locations`,
reescribir informes de ejecución anteriores, renombrar 196 fixtures
`tmp_path / "biblioteca"` ni añadir soporte de vídeo (ese es el trabajo de la
Fase 6 del roadmap, con su propia enmienda de los ADR ya acordados y su propio
prompt, ajena a esta decisión).

---

## 9. Entregable

Este fichero queda como registro de la investigación y de las decisiones
cerradas (D1–D10 y D14). El cambio se ejecuta **únicamente** mediante prompts de
ejecución autocontenidos que lo citan por sección (§ 8). Las decisiones D11–D13
se cierran en las enmiendas de los ADR 0001–0011 antes de escribir esos prompts.
No se crea ningún ADR nuevo. El informe no se convierte en registro de tareas
ejecutadas; los informes históricos de
`prompts/` conservan su redacción original.
