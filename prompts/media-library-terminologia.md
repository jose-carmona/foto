# Informe — Terminología: de «fototeca» a biblioteca / media library

> **Plantilla de investigación y planificación.** Este documento **no ejecuta
> código**: produce evidencia, decisiones y un plan concreto que un prompt de
> ejecución (`_plantilla-ejecucion.md`) convertirá en tareas. Leer `AGENT.md` y
> `README.md` antes de empezar.

- **Fecha:** 2026-11-30 (reescrito 2026-12-03)
- **Ámbito:** todo el árbol versionado salvo binarios y `uv.lock`: `README.md`,
  `AGENT.md`, `pyproject.toml`, `docs/` (11 ADR + `diseno-ui.md` + el nuevo
  ADR-0000), `src/foto/` (núcleo, storage, indexer, transfer, UI y
  `resources/ayuda.md`), `prompts/`, `scripts/` y `tests/`. Estado del árbol
  medido: `ccf6b28` (2026-11-30). El único fichero modificado por esta revisión
  es este informe.
- **Estado:** informe / propuesta. El resto del árbol sigue intacto.
- **Objetivo:** adoptar **`biblioteca`** (término en español) y
  **`media library`** (término en inglés) como nombre canónico de
  **un directorio con contenido a indexar (fotos y vídeos)**. Cada raíz
  declarada en la configuración es una biblioteca. Se eliminan «fototeca» y
  «fotovideoteca»; se renombran identificadores, claves TOML, variable de
  entorno, esquema SQLite y formato de export/import **con migración
  retrocompatible**; el comando es **`:libraries`**; la decisión se registra en
  un **ADR-0000 nuevo**, con notas de adopción en los ADR 0001–0011.
- **Umbral verificable:** **0** apariciones de `fototeca|fotovideoteca` en
  `README.md`, `AGENT.md`, `pyproject.toml`, `docs/` y `src/` (incluidos nombres
  de fichero); **0** usos de `library` como término en prosa española visible;
  `biblioteca` usado como nombre del directorio y `media library` solo en
  contexto inglés; configuración v3, esquema v8 y formato de export/import v2
  con lectura de las versiones anteriores; `:libraries` en `COMMANDS`, ayuda y
  diseño de UI; ADR-0000 creado y los 11 ADR enmendados; suite y `ruff` en verde.
- **Relacionado:** README § «Fase 6 — De fototeca a fotovideoteca» y
  «Fototeca de Apple Photos»; ADR 0001 (configuración), ADR 0007
  (export/import), ADR 0009 § 4 (biblioteca híbrida foto+vídeo), ADR 0010
  (ubicaciones), ADR 0008 (resolución), `prompts/_plantilla-investigacion-planificacion.md`,
  `prompts/_plantilla-ejecucion.md`. **Decisión cerrada (2026-12-03):** se crea
  `docs/adr/0000-terminologia.md` como ADR canónico de terminología; los 11 ADR
  ya acordados se enmiendan in situ con una nota de adopción; **no se crea ADR
  0012**.

> **Reglas de este tipo de prompt:** distinguir siempre lo **medido** de la
> **hipótesis** y de la **propuesta**; toda cifra lleva un comando reproducible
> y las decisiones pendientes llevan recomendación. Sin tocar originales ni la
> biblioteca del dueño, sin dependencias nuevas, sin commits ni pushes.

---

## 0. Misión / resumen ejecutivo

Hoy conviven tres nombres para la misma cosa: **«fototeca»** (nombre elegido en
README, ADRs y mensajes), **«biblioteca»** (sinónimo usado en la UI, docstrings,
CLIs y casi todos los tests) y **`library`** (identificadores, sección TOML,
variable de entorno, tablas del catálogo). El roadmap ya prevé vídeo (README
Fase 6, ADR 0009 § 4, ADR 0010 § 368), pero el vocabulario sigue siendo de
foto: `IMAGE_EXTENSIONS` excluye `.mov`/`.mp4`, la UI dice «visor de fotos» y la
ayuda «Buscar fotos».

Se decide que una **biblioteca** — **`media library`** cuando se use el término
en inglés — es **un directorio con contenido a indexar**, no «el conjunto de
ítems». En prosa española se escribe `biblioteca` en minúscula, salvo al inicio
de frase, como cualquier palabra; en inglés se escribe `media library` con la
misma regla. En código, cada lenguaje impone su convención: `media_library`,
`MediaLibrary`, `FOTO_MEDIA_LIBRARY`. La primera mención de cada documento lleva
la glosa «la biblioteca (media library, directorio de fotos y vídeos a
indexar)».

La consecuencia es más amplia que una sustitución de cadenas:

1. **Cada raíz declarada es una biblioteca.** La configuración pasa a
   `version = 3` con **`[[media_library]]` repetido** (`name`/`path`/`tier`),
   una entrada por directorio; desaparece el array `locations`. `:libraries`
   muestra una fila por biblioteca declarada.
2. **Los ítems siguen siendo foto, vídeo o medio.** «Foto» no se usa para
   vídeos: «no hay medios», «visor de medios», «N medios no visibles».
3. **El renombrado llega al código.** Tablas, columnas, clases, módulos, claves
   JSON y variable de entorno pasan a la familia `media`; se migran el catálogo
   (v7 → v8) y el formato de export/import (v1 → v2) **conservando datos**.
4. **La compatibilidad se resuelve con lectura antigua y aviso:** se siguen
   leyendo `[library]`, `[[library.locations]]` y `FOTO_LIBRARY`, y se reescriben
   en el formato nuevo; el catálogo se migra in situ sin perder etiquetas,
   favoritos ni lugares.
5. **El registro es un ADR-0000 nuevo**, canónico, con el glosario y la tabla de
   renombrado; los ADR 0001–0011 mantienen sus decisiones y reciben una nota de
   adopción. El fichero `0010-fototeca-distribuida.md` se renombra a
   `0010-bibliotecas-distribuidas.md` y se actualizan sus enlaces.

| ID | Hallazgo / palanca | Tipo | Prioridad | Esfuerzo | Riesgo |
| --- | --- | --- | --- | --- | --- |
| A1 | 115 apariciones de «fototeca» en documentación viva (12 ficheros), 44 en `src/`, 5 de «fotovideoteca» | Corrección de vocabulario | P0 | M | Bajo |
| A2 | «biblioteca» (109 usos en docs, 53 en `src/`) pasa de sinónimo tolerado a **término canónico**; no se elimina, se formaliza | Decisión de terminología | P0 | S | Bajo |
| A3 | Texto visible que asume solo fotos: «Seleccionar fototeca», «visor de fotos», «rejilla de fotos», «no hay fotos», «Buscar fotos», «filtrar fotos» | Corrección de UI | P0 | S | Medio |
| A4 | README Fase 6 y ADR 0009/0010 ya anticipan vídeo: la definición de biblioteca lo incluye desde el principio y cierra la deuda documental | Alineación de roadmap | P1 | XS | Bajo |
| A5 | `tests/test_ui_documented_features.py` exige paridad `COMMANDS` ↔ ayuda ↔ `docs/diseno-ui.md` | Restricción de contrato | P0 | S | Alto |
| A6 | Mensajes asertados en tests (`"cargando el resto"`, `"no crea la biblioteca"`, comentario `# Solo hace falta si…`) | Restricción de test | P0 | S | Medio |
| A7 | `docs/adr/0010-fototeca-distribuida.md` contiene «fototeca» en el nombre: hay que renombrarlo y actualizar los enlaces desde README, AGENT y otros ADR | Corrección de enlaces | P0 | XS | Medio |
| A8 | Renombrado de identificadores: 1164 usos de `library`, más `photo_hash`, clases `Photo*`, TOML, entorno, tablas y claves JSON | Migración de contratos | P0 | L | Alto |
| A9 | `:locations` se confunde con la localización GPS (`g m`, `:sort location`) aunque muestra las bibliotecas | Corrección de UI | P1 | XS | Medio |
| A10 | Config v2 → v3 (`[[media_library]]`), esquema v7 → v8 y formato de export/import v1 → v2: tres contratos con lectura retrocompatible | Migración | P0 | L | Alto |

**Regla de trabajo propuesta:** cerrar ADR-0000 y las enmiendas → aplicar el
renombrado y las migraciones en código → documentación viva → texto visible →
tests de contrato → verificación con `grep`. Los IDs son etiquetas; la prioridad
real es la columna `Prioridad`.

### Glosario propuesto (contrato de términos)

| Concepto | Término canónico | No usar | Nota |
| --- | --- | --- | --- |
| Directorio con contenido a indexar (fotos y vídeos) | `biblioteca` (es) / `media library` (en) | fototeca, fotovideoteca, *photo library* | Minúscula salvo inicio de frase. Primera mención: «la biblioteca (media library, directorio de fotos y vídeos a indexar)». |
| Cada raíz declarada en la configuración | una biblioteca / a media library | «ubicación de la biblioteca» (la biblioteca **es** la raíz) | `[[media_library]]` con `name`, `path` y `tier`; una entrada por biblioteca. |
| Directorio de metainformación | `.foto/` | — | Nombre congelado; no se renombra. |
| Un ítem individual | foto / vídeo / **medio** cuando se habla de ambos | «foto» para vídeos | «no hay medios», «visor de medios», «N medios no visibles». |
| Biblioteca de Apple Photos | `biblioteca de Apple Photos` / `Apple Photos library` | traducir el nombre del producto | `Photos Library.photoslibrary`, `Photos.sqlite` se conservan tal cual. |
| Identificadores y esquema | `media_library`, `MediaLibrary`, `FOTO_MEDIA_LIBRARY`, tabla `media`, `media_hash`, `media_tags`, `MediaItem`, `MediaGrid` | `library`, `Photo`, `photos`, `photo_hash` en código nuevo | Renombrados con migración; tabla completa en § 3 Fase D. |
| Comando de bibliotecas | `:libraries` | `:location`, `:locations`, `:library` | Muestra las bibliotecas disponibles: cada fila es un directorio declarado (nombre, tier, ruta, estado y nº de medios). `:sort location` sigue siendo geográfico. |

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
grep -rniE 'biblioteca|photo library|Photos Library' \
  README.md AGENT.md pyproject.toml docs src
grep -rniE '\blibrary\b|library_path|photo_hash|FOTO_LIBRARY|PhotoGrid|PhotoWindow|PhotoCanvas' \
  --include='*.py' --include='*.md' --include='*.toml' src docs README.md AGENT.md
find docs -iname '*fototeca*'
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

**Nota de interpretación:** en la línea base «biblioteca» era un sinónimo a
erradicar; con la decisión de 2026-12-03 pasa a ser el término canónico en
español, por lo que su recuento objetivo ya no es 0. En cambio, `library` deja
de ser un identificador válido y se mide con el tercer comando de § 1.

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
| `docs/adr/0004-cache-de-miniaturas.md` | 3 | 0 | 2 | L21, L28 rutas; L89 «abrir la biblioteca» |
| `docs/adr/0005-fases-y-geocodificacion.md` | 0 | 0 | 5 | «biblioteca» en prosa |
| `docs/adr/0006-etiquetas.md` | 0 | 0 | 5 | ídem |
| `docs/adr/0007-exportar-importar-metadatos.md` | 2 | 0 | 18 | L167, L294 rutas `--out`; además `FORMAT_VERSION = 1` |
| `docs/adr/0008-resolucion-de-ubicaciones.md` | 26 | 0 | 5 | L1 título; L23 cadena de resolución (`--library`/`FOTO_LIBRARY`); L34 `Photos Library.photoslibrary`; L63 «Cadena 2 — Fototeca (sin cambios)»; L81–L231 |
| `docs/adr/0009-indexado-apple-photos.md` | 10 | 2 | 16 | L1 título; L6 nombre de producto; L45–47 «Una fototeca real de Apple es híbrida foto+vídeo … evolución a fotovideoteca»; L102, L109, L139, L188, L255, L284, L437–438 |
| `docs/adr/0010-fototeca-distribuida.md` | 11 | 2 | 3 | L1 título; L6, L22, L32, L70, L101, L148, L269, L301, L368 («Vídeo (fotovideoteca)»), L428, L442, L485 («Feature futura: vídeo/fotovideoteca»). El propio nombre del fichero contiene «fototeca». |

`docs/adr/0011-arranque-progresivo.md` aporta 1 uso de «biblioteca» en prosa.

### Código: texto visible, mensajes y docstrings (Fase C)

| Fichero | Conteo | Puntos concretos |
| --- | ---: | --- |
| `src/foto/__init__.py` | 1 | L1 docstring `foto - fototeca local-first.` |
| `src/foto/indexer/__init__.py`, `__main__.py` | 1 + 0 | docstring del indexador |
| `src/foto/indexer/cli.py` | 5 | L33–35 help (`[[library.locations]]`, `FOTO_LIBRARY`), L93, L175, L196–210 resumen (`photos_total`, `duplicate_photos`, `pruned_photos`) |
| `src/foto/core/indexing.py` | 1 + mensajes | L1 docstring; L143–153 contadores; L171–197 claves JSON; L448 «sus fotos no se tocan»; L530; L790 fase `geocode` |
| `src/foto/core/scanner.py` | 5 | L19, L31, L60, L116 mensaje de error, L120; `LibraryScanner` en L131 |
| `src/foto/core/library.py`, `core/errors.py` | 2 + 2 | docstrings «Lógica de biblioteca», «La biblioteca no existe…», «Error al recorrer la biblioteca» |
| `src/foto/storage/catalog.py` | 1 | L43 `SCHEMA_VERSION = 7`; L57–132 SQL con `photos`, `photo_tags`, `files.photo_hash`; docstrings |
| `src/foto/storage/config.py` | 7 | L29 `LATEST_CONFIG_VERSION = 2`; validación v1/v2 (L183–234); L458/L523/L559 plantillas `# … "/ruta/a/fototeca"` (texto observable por tests) |
| `src/foto/storage/resolver.py` | 2 + L99 | L36 `ENVIRONMENT_LIBRARY = "FOTO_LIBRARY"`; L99 mensaje «FOTO_LIBRARY ya no declara la fototeca…» |
| `src/foto/storage/apple_photos.py`, `storage/library.py`, `storage/lock.py`, `storage/sync.py` | — | docstrings y mensajes; `sync.py` compara `[[library.locations]]` con el catálogo |
| `src/foto/transfer/cli_export.py`, `cli_import.py` | 2 + 1 | docstrings, help `--out`, mensajes de error; L225 «no crea la biblioteca» (**asertado en test**) |
| `src/foto/transfer/model.py`, `exporter.py`, `importer.py` | — | `FORMAT_VERSION = 1`; campo `photo`, `validate_photo_hash`, `INSERT … photo_tags` |
| `src/foto/ui/app.py` | 9 | L52–57 docstring; L72 `description="Visor de la fototeca local."`; L200/336/434/543 error «No hay catálogo en la metainformación de la fototeca…»; L906 pinned «cargando el resto de la biblioteca…» (**asertado**); L1170 «Seleccionar fototeca» |
| `src/foto/ui/commands.py` | 1 + L24 | L26 `Command("locations", …)` → `Command("libraries", "bibliotecas de medios disponibles")`; L24 «filtrar fotos» → «filtrar medios» |
| `src/foto/ui/locations.py`, `ui/models.py` | 2 + 1 | L7/L84 docstring del panel; L42 «foto/fotos» → «medio/medios»; clases `Photo`, `PhotoTag`; el módulo pasa a `ui/libraries.py` |
| `src/foto/ui/presentation.py` | 1 + L217 | L205 «Fotos fantasma»; L217 «foto/fotos» del banner |
| `src/foto/ui/thumbnails.py`, `ui/canvas.py`, `ui/grid.py`, `ui/window.py` | — | clases `PhotoCanvas`, `PhotoViewer`, `PhotoGrid`, `PhotoWindow`; nombres accesibles «visor de fotos», «rejilla de fotos», «no hay fotos»; referencias a `:locations` |
| `src/foto/resources/ayuda.md` | 2 | L85 descripción de `:libraries`; L104 `[[library.locations]]`; tablas con `:locations`, «Buscar fotos», «filtrar fotos» |

### Tests y registros históricos

- `tests/`: 31 «fototeca», 196 «biblioteca». Los nombres `tmp_path / "biblioteca"`
  **se conservan**: ahora son canónicos. Sí se actualizan las aserciones de
  texto (`test_ui_progressive.py:1003`, `test_ui_two_phase_startup.py:556`,
  `test_transfer_import.py:814`, `test_config_persistence.py:307` y las que
  comparen mensajes de `core/indexing.py` o `resolver.py`) y todos los usos de
  identificadores renombrados según § 3 Fase D, además de los tests nuevos de
  migración.
- `prompts/`: 15 «fototeca», 25 «biblioteca» en 10 ficheros de informes
  ejecutados. **No se reescriben**: son registro histórico. Solo se actualizan
  las dos plantillas (`_plantilla-investigacion-planificacion.md` L18 y
  `_plantilla-ejecucion.md`) y se añade una nota de adopción en este informe.
- `scripts/bench_arranque.py`: 10 «biblioteca» en nombres de variable/ruta;
  se renombran a la familia `media_library` por ser código, con el mismo mapping
  del § 3 Fase D.

**Limitaciones:** no se ha medido el coste de ejecutar la suite tras el cambio;
no se ha verificado visualmente el texto en tema claro/oscuro ni el efecto de
sustituir nombres accesibles en lectores de pantalla; el inventario de GUIDs de
`docs/adr/0005`–`0007` y `0011` es por conteo y debe completarse durante la
Fase B con `grep` fichero a fichero. Las cifras de impacto del § 4 son
estimaciones: el renombrado completo (A8/A10) no tiene línea base medida por
identifier, solo el total de `library`.

---

## 2. Diagnóstico

**Cadena causal.** El nombre «fototeca» se eligió cuando el producto solo
indexaba imágenes (ADR 0002). El código, en cambio, adoptó `library` como
abstracción (sección `[library]`, `LibraryScanner`, `library_path`, tabla
`photos`). Cuando el roadmap incorporó vídeo (README Fase 6, ADR 0009 § 4,
ADR 0010 § 368), se añadió el término puente «fotovideoteca» en tres sitios en
vez de revisar el vocabulario base. Resultado: tres palabras para una misma
cosa —y, lo que es más importante, ninguna definía qué era la cosa: ¿el conjunto
de ítems o el directorio?—.

**Síntoma vs. causa raíz.** El síntoma es «el texto no nombra lo que la app
guarda»; la causa raíz es que no existía un glosario con una decisión de qué se
traduce, qué se renombra y qué se congela. Cambiar cadenas sin esa decisión
habría producido una mezcla peor: mensajes mitad en español, identificadores
renombrados a medias y enlaces de ADR rotos.

**Decisión de fondo.** Una biblioteca / media library es **un directorio con
contenido a indexar**, no el conjunto de fotos y vídeos. Esta definición resuelve
la ambigüedad de ADR 0010: lo que antes se llamaba «ubicación de la fototeca»
ahora es la biblioteca misma, y por eso una configuración con cuatro raíces
declara cuatro bibliotecas y `:libraries` muestra cuatro filas. El conjunto de
ítems dentro de una o varias bibliotecas se nombra con «fotos», «vídeos» o
«medios» según el caso.

**Prototipos probados sin tocar el repositorio:** ninguno. Se descarta traducir
toda la documentación al inglés: el objetivo es el *término del directorio*, no
el idioma del proyecto. Se descarta mantener «fototeca» como término histórico:
es el nombre que debe desaparecer. Se descarta **no** renombrar identificadores:
la decisión de 2026-12-03 es que el término en inglés se usa también en código,
con migración de los tres contratos afectados.

**Matiz importante.** «Biblioteca» nombra el directorio; no debe sustituir a
«foto» o «vídeo» cuando se habla de un ítem. Los contadores y claves del resumen
pasan a `media_total`, `duplicate_media` y `pruned_media` porque cuentan ítems
(no directorios), pero el criterio para elegir «medio» sigue siendo: donde el
texto signifique «todos los ítems», usar «medios»; donde signifique «ítem
fotográfico», conservar «foto».

---

## 3. Propuesta concreta por fases

> Cada punto indica fichero, sección/función y cambio exacto. Las fases
> condicionadas se marcan como tal y exigen autorización explícita.
> **Precondición de la Fase B:** ADR-0000 y enmiendas de los ADR 0001–0011
> cerradas (Fase A). **La Fase D está autorizada**: ya no es condicionada.

### Fase A — Decisión y glosario (impacto: habilita todo lo demás)

**A.1 — Crear `docs/adr/0000-terminologia.md`.** Estado `aceptada`, fecha
2026-12-03, decide Jose. Es el ADR canónico de terminología y lleva, en este
orden:

1. Términos y casing: `biblioteca` / `media library`, minúscula salvo inicio de
   frase; convenciones de código (`media_library`, `MediaLibrary`,
   `FOTO_MEDIA_LIBRARY`).
2. Definición: biblioteca = directorio con contenido a indexar (fotos, vídeos);
   una entrada por raíz declarada.
3. Glosario completo del § 0, incluida la glosa de primera mención.
4. Tabla de renombrado de identificadores del § 3 Fase D, con la lista de lo que
   queda congelado.
5. Migración: config v3, esquema v8 y formato de export/import v2 con lectura de
   las versiones anteriores y aviso.
6. Regla «foto / vídeo / medio» para ítems y regla de nombres de Apple.
7. Comando `:libraries` y `:sort location` geográfico.
8. Alcance histórico: los informes de `prompts/` no se reescriben.
9. Consecuencia sobre los ADR: nota de adopción en 0001–0011; fichero ADR 0010
   renombrado; no se crea ADR 0012.

**A.2 — Enmiendas in situ de los ADR 0001–0011.** No se crea ADR 0012. Los once
ADR conservan su numeración y sus decisiones, y reciben una nota de una línea:
«Vocabulario: biblioteca / media library; véase [ADR 0000](0000-terminologia.md)».
Casos especiales:

- `0010-fototeca-distribuida.md` → `0010-bibliotecas-distribuidas.md`: además de
  la nota, actualiza el modelo a config v3 (`[[media_library]]`, una entrada por
  biblioteca), esquema v8 y `FOTO_MEDIA_LIBRARY` con fallback. Es el ADR que
  describe la nueva configuración; ADR-0000 sigue siendo el canónico en
  terminología.
- `0001-configuracion.md`: config v3, `[library].path` pasa a `[media_library]`
  con una sola entrada `default`; declara la lectura de v1/v2 con aviso.
- `0008-resolucion-de-ubicaciones.md`: la cadena 2 pasa a `FOTO_MEDIA_LIBRARY`
  (con lectura de `FOTO_LIBRARY` heredada y aviso, en lugar de error).
- `0007-exportar-importar-metadatos.md`: formato v2 con lectura de v1.
- `0009-indexado-apple-photos.md` y `0010`: «fotovideoteca» → «biblioteca
  (media library)»; el soporte de vídeo queda en la Fase 6.
- `README.md` § «Decisiones arquitectónicas»: **añade una fila para ADR-0000** y
  renombra la entrada del ADR 0010. Actualizar los enlaces desde `AGENT.md`,
  `README.md` y los propios ADR al nuevo nombre del fichero 0010.

**A.3 — Plantillas vivas.** En `prompts/_plantilla-investigacion-planificacion.md`
L18 y `prompts/_plantilla-ejecucion.md`: «sin tocar los originales ni la
biblioteca del dueño». Es el único cambio permitido en `prompts/` además de este
informe.

**Impacto esperado (fase A sola):** ningún cambio visible; contrato terminológico
y de renombrado cerrado antes de tocar código o texto.

### Fase B — Documentación viva (impacto: el nombre deja de ser «fototeca»)

Regla de estilo: en prosa española, primera mención «la biblioteca (media
library, directorio de fotos y vídeos a indexar)» y, en adelante, «la
biblioteca»; `biblioteca` siempre en minúscula salvo inicio de frase. En
títulos, «Biblioteca» con mayúscula por ser inicio de título. En consideraciones
técnicas en inglés y en docstrings de código, `media library`. En rutas,
`<biblioteca>/.foto/…` en documentos españoles y `<media library>/.foto/…` en
contextos ingleses; en `config.toml` los comentarios de ejemplo pasan a
`/ruta/a/biblioteca`.

**B.1 — `README.md`.** Reescribir los 28 puntos del inventario § 1. Cambios
estructurales: L3 definición; L136 «Fase 6 — Vídeo en la biblioteca: soporte de
extremo a extremo» (sustituye «De fototeca a fotovideoteca»); L379
«### Biblioteca de Apple Photos»; L286 celda de la tabla de resolución
«biblioteca»; L234 entrada del ADR 0010 con el fichero renombrado; L250 y L355
`:locations` → `:libraries`; L309/L381/L422 `Photos Library.photoslibrary`
intacto. El índice de ADR gana **una fila para ADR-0000**.

**B.2 — `AGENT.md`.** Reescribir los 13 puntos, usando el enlace renombrado
`docs/adr/0010-bibliotecas-distribuidas.md` y las claves `[[media_library]]`,
`[media_library]` y `FOTO_MEDIA_LIBRARY`. L5: «`foto` es una biblioteca
local-first en Python + Qt…». Añadir referencia a ADR-0000.

**B.3 — `pyproject.toml`.** L4:
`description = "Biblioteca local-first en Python + Qt"`. Es metadato visible en
`uv`/índices; se usa el término en español por ser prosa del proyecto. Sin
cambios en `name = "foto"` ni en entry points.

**B.4 — `docs/diseno-ui.md`.** L4, L8–9, L68, L334, L654, L703: sustituir el
nombre del conjunto por «biblioteca». En la tabla de comandos de «Línea de
comandos» cambiar `:locations` → `:libraries`; el resto de la primera columna
(`:q`, `:sort`, `:filter`, `:help`) y `:sort location` se conservan porque
`test_ui_documented_features.py:_command_names` las parsea. L618/L620 y L706:
actualizar los recordatorios del panel al nuevo comando y a «bibliotecas de
medios disponibles».

**B.5 — ADRs (ejecución de A.2).** Reescribir título y prosa en 0001, 0002,
0003, 0004, 0008, 0009 y 0010; «biblioteca» en 0005, 0006, 0007 y 0011 ya es
canónico y solo recibe la nota de adopción; «galería» en 0003 L83 →
«biblioteca». Los 11 ADR quedan modificados in situ, con su numeración
intacta, más el ADR-0000 nuevo; ADR 0008 L23 deja de describir `--library` como
cadena vigente (retirada en ADR 0010) y pasa a `FOTO_MEDIA_LIBRARY` con
fallback, sin alterar las decisiones del ADR.

**B.6 — `src/foto/resources/ayuda.md`.** L85 y L104; en las tablas cambiar la
columna de acción: «Buscar fotos» → «Buscar medios», «filtrar fotos» → «filtrar
medios», `:libraries` → «bibliotecas de medios disponibles». En la primera
columna, `:locations` pasa a `:libraries`; los demás nombres (`:q`, `:sort`,
`:filter`, `:filter off`, `:help`) y `:sort location` no se tocan. L114 también
usa el comando nuevo. L104 describe `[[media_library]]`, una entrada por
biblioteca.

**Impacto esperado (fase B sola):** documentación coherente; 0 apariciones de
`fototeca|fotovideoteca` en `docs/`, `README.md`, `AGENT.md` y `pyproject.toml`,
incluido el nombre `0010-bibliotecas-distribuidas.md`.

### Fase C — Texto visible y docstrings en código (impacto: cambio observable)

**C.1 — Mensajes y diálogos de `ui/`.** En `src/foto/ui/app.py`, `MediaWindow` y
`_parse_args`: L72 `description="Visor de la biblioteca local."`, L1170
«Seleccionar biblioteca», L200/336/434/543 «No hay catálogo en la
metainformación de la biblioteca. Ejecuta 'foto-index' para crearlo.», L568–569
«No se encontró el índice de la biblioteca…». En L906, pinned «cargando el
resto de la biblioteca…» → actualizar los dos tests que comprueban el substring
«cargando el resto» (sigue válido). L1089 `f"foto — {self.media_library_path.name}"`:
conservar `foto` (nombre de la app).

**C.2 — Nombres accesibles y estados vacíos.** `src/foto/ui/canvas.py`
`MediaCanvas.setAccessibleName("visor de fotos")` → `"visor de medios"`;
`src/foto/ui/grid.py` `MediaGrid` `"rejilla de fotos"` → `"rejilla de medios"`;
`src/foto/ui/window.py` `MediaWindow._update_empty_state` «no hay fotos» → «no
hay medios»; `src/foto/ui/libraries.py` y `presentation.py` recuentos
«foto/fotos» → «medio/medios» cuando cuentan ítems de todas las bibliotecas.

**C.3 — Comandos y docstrings de UI.** `src/foto/ui/commands.py:COMMANDS`:
`:filter` → «filtrar medios (:filter <expresión>)» y `:locations` →
`Command("libraries", "bibliotecas de medios disponibles")`. En
`src/foto/ui/window.py:MediaWindow._run_command` (L2108) reconocer `libraries`
en lugar de `locations`; actualizar las referencias de texto de L204, L584,
L1148, L2477 y L2481. `src/foto/ui/locations.py` pasa a `src/foto/ui/libraries.py`
(con sus clases renombradas en la Fase D); el título del panel pasa a «Panel de
bibliotecas de medios». Actualizar la celda de ayuda y `docs/diseno-ui.md` en la
Fase B para no romper el contrato. Docstrings de
`ui/{app,libraries,models,presentation,thumbnails}.py` según inventario § 1.

**C.4 — CLI y núcleo.** `src/foto/indexer/cli.py:build_parser` y
`src/foto/transfer/cli_{export,import}.py`: help y mensajes con
«fototeca»/«biblioteca» → «biblioteca» en español (o `media library` en
docstrings técnicos), salvo `Photos Library.photoslibrary`, `Photos.sqlite` y
las claves `[[media_library]]`/`FOTO_MEDIA_LIBRARY`. `core/indexing.py`,
`core/scanner.py`, `core/errors.py`, `core/library.py`,
`storage/{catalog,config,resolver,apple_photos,library,lock,sync}.py`: docstrings
y mensajes según inventario. En `storage/config.py` las tres plantillas de
config comentada (L458, L523, L559) pasan a `/ruta/a/biblioteca`; actualizar
`tests/test_config_persistence.py` en consecuencia.

**C.5 — Tests de contrato y texto.** Actualizar únicamente los tests que asertan
texto modificado (lista de § 1) y añadir `tests/test_media_library_terminology.py`
que falle si reaparece `fototeca|fotovideoteca` —o el fichero ADR con ese
nombre— en los ficheros de la Fase B (lectura de archivos, sin Qt). Los nombres
`tmp_path / "biblioteca"` se conservan.

**Impacto esperado (fase C):** el cambio pedido queda visible; la app sigue
siendo `foto`, pero cada directorio que gestiona se llama biblioteca / media
library y los ítems se llaman medios cuando no son específicamente fotos.

### Fase D — Autorizada: renombrado integral y migración

**D.1 — Tabla de renombrado.** Una sola fuente de verdad, copiada en ADR-0000:

| Antes | Después | Superficie |
| --- | --- | --- |
| `[library]` / `[library].path` (v1) | `[media_library]` (v3) | `config.toml`, ADR 0001/0008 |
| `[[library.locations]]` (v2) | `[[media_library]]` repetido (v3) | config, resolver, sync, CLI, UI |
| `FOTO_LIBRARY` | `FOTO_MEDIA_LIBRARY` | `resolver.py`, entorno, tests |
| `library_path` | `media_library_path` | UI, resolver, indexer |
| tabla `photos` | tabla `media` | `catalog.py`, SQL, export/import, `filter_sql.py` |
| tabla `photo_tags` | tabla `media_tags` | `tags.py`, `catalog.py` |
| tabla `locations` (raíces) | tabla `media_libraries` | `catalog.py`, `sync.py`, panel |
| columna `files.photo_hash` | `files.media_hash` | `catalog.py`, todo el SQL |
| `photo_hash` (Python/JSON) | `media_hash` | core, storage, transfer, UI, thumbnails |
| `Photo` (modelo de UI) | `MediaItem` | `ui/models.py`, filtros, tests |
| `PhotoTag` | `MediaTag` | `ui/models.py` |
| `LibraryScanner` | `MediaLibraryScanner` | `core/scanner.py`, indexer, tests |
| `PhotoCanvas`, `PhotoViewer` | `MediaCanvas`, `MediaViewer` | `ui/canvas.py` |
| `PhotoGrid` | `MediaGrid` | `ui/grid.py` |
| `PhotoWindow` | `MediaWindow` | `ui/window.py` |
| `ui/locations.py` | `ui/libraries.py` | imports, panel, tests |
| `photos_total`, `duplicate_photos`, `pruned_photos` | `media_total`, `duplicate_media`, `pruned_media` | `core/indexing.py`, resumen JSON, CLI |
| campo `photo` / `photo_hash` del JSON de transfer | `media` / `media_hash` (formato v2) | `transfer/model.py`, exporter, importer, ADR 0007 |
| `docs/adr/0010-fototeca-distribuida.md` | `docs/adr/0010-bibliotecas-distribuidas.md` | README, AGENT, ADR, tests |
| variables de `scripts/bench_arranque.py` | familia `media_library_*` | bench |

**Congelado explícitamente:** `.foto/`, el nombre de la app `foto`,
`FOTO_CONFIG`, `FOTO_METADATA`, los nombres de producto de Apple
(`Apple Photos`, `Photos Library.photoslibrary`, `Photos.sqlite`, `.photoslibrary`),
`:sort location` y los nombres de etiquetas del sistema.

**D.2 — Migración retrocompatible.**

- **Configuración:** `LATEST_CONFIG_VERSION = 3`. v1 (`[library].path`) equivale
  a una biblioteca `default`; v2 (`[[library.locations]]`) se convierte en una
  entrada `[[media_library]]` por elemento, conservando `name`, `path` y `tier`.
  Se leen con un aviso único y se reescriben en v3 en el siguiente guardado.
  `FOTO_LIBRARY` pasa de error a **lectura heredada con aviso**;
  `FOTO_MEDIA_LIBRARY` manda si ambas están definidas. `--library` sigue sin
  existir (ADR 0001/0008/0010 enmendados).
- **Catálogo:** `SCHEMA_VERSION = 8`. Migración in situ v7 → v8 en una sola
  transacción: renombrar tablas y columnas, conservar ids, `created_at`,
  `updated_at`, etiquetas, favoritos, lugares y estados `present`/`missing`.
  Verificar recuentos antes/después en tests. No se descarta ni regenera el
  catálogo: se perderían metadatos escritos por el visor.
- **Export/import:** `FORMAT_VERSION = 2`. El importador acepta v1 (`photo`,
  `photo_hash`) y v2 (`media`, `media_hash`); el exportador escribe solo v2.
  ADR 0007 enmendado en consecuencia.
- **Tests nuevos:** migración de config v1/v2, lectura de `FOTO_LIBRARY` con
  aviso, migración v7 → v8 con conservación de etiquetas/favoritos/lugares e
  import de formato v1.

**D.3 — Verificación del renombrado:** `grep` de `library` (salvo en prosa
inglesa legítima), `photo_hash`, `LibraryScanner`, `PhotoGrid`, `PhotoWindow`,
`PhotoCanvas` y `fototeca` en `src/`, `docs/`, `README.md` y `AGENT.md` debe
devolver solo las referencias explícitas de ADR-0000 a los nombres antiguos.

**Impacto esperado (fase D):** ningún término del vocabulario viejo queda en
código; los datos del dueño sobreviven a las tres migraciones sin importación
manual.

---

## 4. Impacto estimado e hipótesis a medir

| Métrica | Hoy (medido) | Tras A+B+C+D | Naturaleza |
| --- | ---: | ---: | --- |
| `fototeca` en documentación viva | 115 | 0 | Medida / objetivo |
| `fototeca` en `src/` | 44 | 0 | Medida / objetivo |
| `fotovideoteca` en el árbol | 5 | 0 | Medida / objetivo |
| `biblioteca` con sentido de «directorio» en docs y `src/` | 162 | canónico (> 0) | Medida / objetivo (cambia de sentido) |
| `library` como identificador/prosa en `src/` y docs | 1164 (total, medido) | 0 salvo ADR-0000 | Medida / objetivo |
| `media library` / `media_library` en docs y código | 0 | > 0 | Medida / objetivo |
| Versiones migradas (config / esquema / formato) | 2 / 7 / 1 | 3 / 8 / 2 | Diseño |
| Tests colectados | 1282 (registrado en `ccf6b28`) | 1282 + N (regresión y migración) | Registro / propuesta |
| ADR nuevos creados | 0 | 1 (ADR-0000); ningún 0012 | Decisión D9 (2026-12-03) |

**Protocolo de medición:** ejecutar los comandos de § 1 antes y después;
reportar recuentos por grupo (docs / `src/` / tests / prompts). La suite se
ejecuta con `QT_QPA_PLATFORM=offscreen` y GC desactivado, como en
`prompts/indicador-actividad-ui.md` § 10, por el segfault intermitente
preexistente.

| Hipótesis | Cómo medir | Criterio para aceptarla |
| --- | --- | --- |
| El contrato docs↔comandos sobrevive al cambio de acciones | `uv run pytest tests/test_ui_documented_features.py` | en verde sin tocar las celdas de primera columna |
| Los mensajes asertados siguen coincidiendo | tests de UI, transfer y config | en verde tras actualizar las aserciones listadas |
| Ningún enlace de ADR se rompe | `grep -rn '0010-fototeca-distribuida\|0010-bibliotecas-distribuidas' README.md AGENT.md docs` | solo aparece el nombre nuevo y apunta a un fichero existente |
| El renombrado no pierde datos | tests de migración v7→v8 y v1→v2 de config y JSON | etiquetas, favoritos y lugares idénticos antes/después |
| El cambio no deja identificadores viejos | `grep` de D.3 | 0 usos fuera de ADR-0000 |
| `FOTO_LIBRARY` sigue siendo útil para el dueño | test de config con la variable antigua | aviso claro y reescritura en v3 |

---

## 5. Criterios de aceptación

1. `grep -rniE 'fototeca|fotovideoteca' README.md AGENT.md pyproject.toml docs src`
   devuelve **0** líneas, y `find docs -iname '*fototeca*'` devuelve **0**
   ficheros.
2. `biblioteca` es el término canónico en español y `media library` el usado en
   inglés; **0** usos de `library` como término en prosa española visible. Se
   permiten «biblioteca de Apple Photos» como nombre de producto y las
   referencias explícitas al glosario de ADR-0000.
3. Existe `docs/adr/0000-terminologia.md` con estado `aceptada`; los ADR
   0001–0011 llevan la nota de adopción; ADR 0010 se llama
   `0010-bibliotecas-distribuidas.md` y no quedan enlaces rotos; el índice de
   `README.md` tiene una fila para ADR-0000; **no existe ADR 0012**.
4. UI: «Seleccionar biblioteca», «visor de medios», «rejilla de medios», «no hay
   medios», «Buscar medios» y `:libraries` → «bibliotecas de medios
   disponibles»; la ventana sigue titulándose `foto — …`.
5. `COMMANDS` ↔ `ayuda.md` ↔ `docs/diseno-ui.md` en verde en los dos sentidos;
   el único nombre de comando que cambia es `:locations` → `:libraries` (en los
   tres sitios a la vez); `:sort location` y el resto de atajos no cambian.
6. Configuración `version = 3` con `[[media_library]]` (una entrada por
   biblioteca); `FOTO_MEDIA_LIBRARY`; lectura de v1/v2 y de `FOTO_LIBRARY` con
   aviso; esquema v8 migrado in situ conservando etiquetas, favoritos y lugares;
   formato de export/import v2 con lectura de v1. Sin --library.
7. `uv run pytest` (1282 + N) y `uv run ruff check .` completos; sin dependencias
   nuevas; sin tocar los originales de la biblioteca del dueño.
8. `prompts/` solo cambia en las dos plantillas y en este informe; los informes
   de ejecución anteriores conservan su texto histórico.

---

## 6. Decisiones cerradas y abiertas

### Cerradas (recomendación adoptada; D15–D16 cerradas el 2026-12-03)

| # | Decisión | Elección | Alternativa descartada |
| --- | --- | --- | --- |
| D1 | Término canónico | **`biblioteca`** (es) / **`media library`** (en), minúscula salvo inicio de frase | *photo library*, «fototeca», «fotovideoteca» |
| D2 | Alcance del cambio | documentación viva + texto visible + renombrado de identificadores + migración | solo cambiar cadenas y dejar el código igual |
| D3 | Idioma de la prosa | español con «biblioteca»; `media library` solo cuando el término se use en inglés (docstrings técnicos y ADR-0000) | mezclar frases inglesas completas |
| D4 | Informes `prompts/` | registros históricos: no se reescriben; solo plantillas y nota de adopción | reescribir 10 informes ejecutados |
| D5 | Fichero ADR 0010 | renombrar a `0010-bibliotecas-distribuidas.md` y actualizar todos los enlaces | conservar «fototeca» en el nombre: contradice el objetivo 1 |
| D6 | Identificadores | **renombrados** según tabla de D.1; congelados solo `.foto/`, app `foto`, nombres de Apple y `:sort location` | congelar `library`, `photos`, `Photo`, `FOTO_LIBRARY` |
| D7 | Nombres de Apple | `Apple Photos`, `Photos Library.photoslibrary`, `Photos.sqlite`, `.photoslibrary` intactos | traducirlos o adaptarlos |
| D8 | Palabra del ítem | «foto» para ítems fotográficos; «vídeo» para vídeos; «medio/medios» para el conjunto | sustituir «foto» por «medio» en todas partes |
| D9 | Vehículo de registro | **ADR-0000 canónico** + nota de adopción en los 11 ADR existentes; no se crea ADR 0012 | enmendar solo los 11 ADR sin ADR nuevo (decisión anterior); crear 0012 |
| D10 | Fixtures y bench | `tmp_path / "biblioteca"` se conserva (ya es canónico); variables de `scripts/bench_arranque.py` se renombran | homogeneizar todos los nombres de fixture |
| D11 | Formato de la glosa | «la biblioteca (media library, directorio de fotos y vídeos a indexar)» en la primera mención de cada documento | repetir la glosa en cada aparición; omitir el inglés |
| D12 | Nombres accesibles | «visor de medios» / «rejilla de medios» | dejar «visor de fotos» hasta la Fase 6 |
| D13 | Contadores y claves JSON | renombrados a `media_total` / `duplicate_media` / `pruned_media` (y `media` en el resumen) | conservar `photos_total` / `duplicate_photos` / `pruned_photos` |
| D14 | Comando de bibliotecas | **`:libraries`** → «bibliotecas de medios disponibles»; `:sort location` se conserva | `:location`/`:locations` (confusión con GPS), `:library` (singular) |
| D15 | Forma de la configuración | **`[[media_library]]` repetido**, una entrada por biblioteca; `version = 3` | `[media_library]` con array `locations` (heredado de v2) |
| D16 | Migración | lectura antigua con aviso + reescritura; catálogo v8 migrado in situ; JSON v2 con lectura de v1 | rechazar la config antigua; reconstruir el catálogo desde cero |

### Abiertas

Ninguna decisión bloqueante. Los detalles de implementación que queden (título
exacto del ADR-0000, orden de las notas de adopción y el número concreto de
tests nuevos) se resuelven en los prompts de ejecución sin volver a abrir el
glosario ni la tabla de renombrado.

---

## 7. Riesgos y mitigaciones

| Riesgo | Mitigación | Cómo se verifica |
| --- | --- | --- |
| Romper `test_ui_documented_features.py` al tocar las tablas | cambiar `:locations` → `:libraries` en las tres tablas y la columna de acción; el resto de celdas y la precedencia intactas | test en verde en ambos sentidos |
| Aserciones de texto queden obsoletas | lista explícita en § 1 y actualización en C.1/C.4/C.5 | suite completa |
| Enlaces al ADR 0010 se rompan al renombrar el fichero | D5: actualizar los enlaces de README, AGENT y ADR; ninguna referencia al nombre viejo | `grep` de § 4 + lectura del fichero |
| «fototeca» sobreviva en el nombre del ADR 0010 | renombrar el fichero y añadirlo al test de regresión | `find docs -iname '*fototeca*'` |
| Confundir biblioteca con la biblioteca de Apple Photos | D7: nombres de producto intactos y glosa en ADR-0000 | revisión de README/ADR 0009 |
| Confundir `:libraries` con `:sort location` (GPS) | D14: descripción «bibliotecas de medios disponibles» y `:sort location` intacto | tablas de ayuda y diseño + `test_ui_documented_features.py` |
| Renombrado a medias: convivan `library` y `media_library` | tabla única en ADR-0000 (D.1) aplicada en una sola Fase D | `grep` de D.3 |
| La migración v7→v8 pierda etiquetas, favoritos o lugares | migración in situ en transacción única, sin reconstruir el catálogo | tests de recuentos antes/después |
| El dueño tenga config v1/v2 o `FOTO_LIBRARY` y la app deje de abrir | D16: lectura heredada con aviso y reescritura en v3 | test de config antigua |
| ADR 0008/0010 decían que `FOTO_LIBRARY` era error | enmienda explícita en esos ADR que registre el cambio a aviso | revisión de los ADR enmendados |
| Prosa mitad española, mitad inglesa ilegible | D3: «biblioteca» en español, `media library` solo en contexto inglés, minúscula salvo inicio de frase | revisión de estilo de los 12 ficheros |
| Se cree un ADR 0012 «por costumbre» | D9: solo ADR-0000 nuevo | `ls docs/adr/` y revisión del índice de README |
| `fototeca` reaparezca en el código | test de regresión `tests/test_media_library_terminology.py` | grep de § 5 |

---

## 8. Orden de ejecución recomendado

1. **Fase A** (A.1–A.3) → crear ADR-0000, enmendar los ADR 0001–0011 y
   actualizar plantillas. Es el contrato; sin él no se escribe código ni texto.
   D1–D16 están cerradas, incluida la forma de la configuración (D15) y la
   migración (D16).
2. **Fase D** (D.1–D.3) → renombrado integral y migraciones de config, catálogo
   y formato de export/import. Va antes que B y C para no documentar dos veces
   nombres que aún no existen en el código. No se crea ADR 0012.
3. **Fase B** (B.1–B.6) → prompt de ejecución
   `prompts/ejecutar-media-library-docs.md`. Documentación viva; aquí se cumple
   el objetivo principal de coherencia.
4. **Fase C** (C.1–C.5) → `prompts/ejecutar-media-library-ui.md`: texto visible,
   ayuda, docstrings y tests de contrato. Es el único cambio observable.
5. **Verificación final:** comandos de § 5, suite con GC desactivado y `ruff`.
   Sin commits ni pushes.

**Qué no refactorizar ahora:** traducir los ADR al inglés, crear un ADR 0012,
renombrar `.foto/`, `FOTO_CONFIG`, `FOTO_METADATA` ni los nombres de Apple,
cambiar `:sort location` ni ningún otro comando que no sea `:locations`,
reescribir informes de ejecución anteriores, renombrar los fixtures
`tmp_path / "biblioteca"` ni añadir soporte de vídeo (ese es el trabajo de la
Fase 6 del roadmap, con su propia enmienda de los ADR ya acordados y su propio
prompt, ajena a esta decisión).

---

## 9. Entregable

Este fichero queda como registro de la investigación y de las decisiones
cerradas (D1–D16, todas cerradas el 2026-12-03). El cambio se ejecuta
**únicamente** mediante prompts de ejecución autocontenidos que lo citan por
sección (§ 8). Se crea **ADR-0000** como ADR canónico de terminología; los ADR
0001–0011 se enmiendan in situ con una nota de adopción; **no se crea ningún
ADR 0012**. El informe no se convierte en registro de tareas ejecutadas; los
informes históricos de `prompts/` conservan su redacción original.
