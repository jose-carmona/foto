# Prompt — Ejecutar fase ADR 0001: configuración v3 y lectura de v1 y v2

> Prompt autocontenido y ejecutable por un agente. Cubre **solo** la fase
> **ADR 0001** del plan por ADR
> [`media-library-terminologia-por-adr.md`](media-library-terminologia-por-adr.md)
> (§§ 0, 2 «Reglas del plan», 3.0, 3.1 y 3.2 en sus filas de ADR 0001,
> «Fase ADR 0001», 4, 5, 6, 7 y 8). Parte de que las decisiones **D1–D16**
> están cerradas (§ 6 de [`media-library-terminologia.md`](media-library-terminologia.md))
> y de que las decisiones **N1–N8** están cerradas (§ 6 del plan por ADR), y de
> que la fase ADR 0000 ya está aplicada: existe el test de regresión
> terminológico (`tests/test_media_library_terminology.py`), el `grep` del
> término prohibido da 0 fuera de `docs/adr/` y el último estado verde
> registrado es **1323 passed** (§ 6 de
> [`ejecutar-media-library-adr-0000.md`](ejecutar-media-library-adr-0000.md),
> 2026-12-05). **No reescribas ese contrato: este prompt lo consume y lo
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
| S1 | ADR 0001 reescrito: v3 `[[media_library]]`, lectura de v1/v2, historia en «Alternativas descartadas» | Hecha (2026-12-06) |
| S2 | Lector v3 en `storage/config.py`: conversión de v1 y v2, validación de v3 y `legacy_warning` | Hecha (2026-12-06) |
| S3 | Escritor v3: `save_config` reescribe el bloque de declaración y conserva el resto | Hecha (2026-12-06) |
| S4 | Llamadores: diálogo de primera ejecución, CLI, `resolver.py`, docstrings y `bench_arranque.py` | Hecha (2026-12-06) |
| S5 | Documentación viva: «Configuración» de `AGENT.md`, resolución de README, diálogo en `diseno-ui.md`, sintaxis en `ayuda.md` | Hecha (2026-12-06) |
| S6 | Tests: suite de config en v3, tests de lectura antigua, vigilancia extendida (N3) | Hecha (2026-12-06) |
| S7 | Verificación con `grep`, suite completa y reporte | Hecha (2026-12-06) |

---

## 0. Misión

Estado medido en el árbol del 2026-12-05 (tras la fase ADR 0000) con
`grep -rnE '\[\[library\.locations\]\]|\[library\]\.path' --include='*.py' src tests`
(excluyendo `__pycache__`):

| Elemento | Valor medido | Dónde ocurre hoy |
| --- | ---: | --- |
| `LATEST_CONFIG_VERSION` | 2 | `src/foto/storage/config.py` L29 |
| Sintaxis v1/v2 en `src/` | 42 líneas | `config.py` 21, `ui/app.py` 6, `storage/resolver.py` 4, `indexer/cli.py` 2, `core/indexing.py` 2, `transfer/cli_export.py` 2, `cli_import.py` 2, `storage/catalog.py` 2, `storage/sync.py` 1 |
| Sintaxis v1/v2 en `tests/` | 56 líneas | `test_config_persistence.py` 25, `test_cli.py` 13, `test_ui_arguments.py` 4, `test_library_resolution.py` 4, `conftest.py` 3, `test_current_behavior_v1.py` 3, `test_apple_library.py` 2, `test_apple_import.py` 2 |
| Sintaxis v1/v2 en doc viva | 26 líneas | README 16, `AGENT.md` 5, `docs/diseno-ui.md` 4, `ayuda.md` 1 |
| `AppConfig.library_path` (atributo y kwarg) | 24 apariciones | `config.py` 6, `ui/app.py` 1 (diálogo), `bench_arranque.py` 1, tests 16 |
| Aviso de formato antiguo | no existe | `legacy_warning` (propuesto en el plan) |
| Conversión v1 → entrada `default` | ya existe, sin aviso | `config.py` `load_config` (~L393) |
| Plantillas `/ruta/a/biblioteca` | 3 | `_render_canonical`, `_update_library_path` y su rama `new_line` |

**Objetivo de este prompt:** la declaración de la biblioteca pasa a
`[[media_library]]` en `version = 3`; el lector convierte v1 (`[library].path`
→ entrada `default`) y v2 (`[[library.locations]]` → una entrada por elemento)
con un **aviso único** de formato antiguo, y el escritor guarda siempre v3
reescribiendo el bloque de declaración y conservando comentarios y demás
secciones. `AppConfig.library_path` desaparece (v1 se convierte al leer). Sin
renombrar `Location`, `AppConfig.locations` ni ningún identificador de raíz
(son de la fase ADR 0010) y sin cambiar el comportamiento visible más allá del
aviso nuevo: mismos filtros, orden, recuentos, teclas y rutas derivadas.

**Cifras de partida para comparar:** no hay bench ni medición de rendimiento en
esta fase. Antes de empezar, registra el número real de tests con
`uv run pytest -o addopts='' -q`. El último estado verde registrado es
**1323 passed** (§ 6 de `ejecutar-media-library-adr-0000.md`, 2026-12-05);
compáralo contra el actual, no contra el registrado.

---

## 1. Lectura obligatoria antes de tocar código

1. `AGENT.md` — reglas no negociables: originales intactos, sin Qt en
   `core/`/`storage/`, sin `git commit`/`push` sin permiso, sin dependencias
   nuevas, identificadores en inglés, textos y docstrings en español.
2. `README.md` — alcance y arquitectura; en particular los epígrafes de
   resolución (L260–340) y la tabla de precedencia (L288).
3. `prompts/media-library-terminologia-por-adr.md` — **el contrato de este
   plan**: §§ 0 (tabla de fases), 2 (reglas 1–5), 3.0 (reglas comunes), 3.1
   (filas de ADR 0001), «Fase ADR 0001», 5 (criterio 3), 6 (N1–N8) y 8 (orden).
   No lo edites.
4. `prompts/ejecutar-media-library-adr-0000.md` — § 6: estado que deja esta
   fase (1323 passed, `grep` a 0 fuera de `docs/adr/`, test de regresión
   creado con puntos de extensión `EXCLUDED_DIRECTORIES`, `EXCLUDED_FILES` y
   `RETIRED_IDENTIFIERS`). No lo edites.
5. `docs/adr/0001-configuracion.md` — S1 lo reescribe (título, número, estado
   y fecha intactos). Localiza por encabezado: `## Contexto` (L11),
   `## Decisión` (L29, con los apartados 1 «Configuración global del usuario →
   TOML» L33, 2 «Configuración de la biblioteca → dentro de la biblioteca» L63
   y 3 «Secretos → llavero del sistema» L100), `## Precedencia` (L110),
   `## Reglas de implementación` (L129), `## Consecuencias` (L153),
   `## Alternativas descartadas` (L175) y `## Pendiente` (L187). Las líneas son
   una foto.
6. `docs/adr/0000-terminologia.md` — contrato canónico del vocabulario; **no se
   edita** en esta fase. Y `docs/adr/0010-bibliotecas-distribuidas.md` solo
   como referencia de qué decide ese ADR (su reescritura es la fase siguiente).
7. Código real, localizando por **nombre de función** (las líneas son una foto
   y pueden desplazarse):
   - `src/foto/storage/config.py`: `LATEST_CONFIG_VERSION` (L29),
     `_validate_version`, `_validate_library_section` (L180),
     `_render_canonical` (L452), `_update_library_path` (L508),
     `_path_line_details` (L477), `load_config` (L378), `save_config` (L601),
     `Location` (L102) y `AppConfig` (L115).
   - `src/foto/ui/app.py`: `_resolve_before_dialog` (L87) y el **diálogo de
     primera ejecución** en `main()` (~L1149–1204: el guard de config v2 sin
     declaración, `QFileDialog` y `save_config`).
   - `src/foto/storage/resolver.py`: `resolve_locations` (L83) y sus mensajes
     de `FOTO_LIBRARY` y de ausencia de declaración (L98–102, L168–172).
   - `src/foto/indexer/cli.py`: `_resolve_locations` (L151), el mensaje de
     ausencia (~L292–295) y el `load_config` (~L281).
   - `scripts/bench_arranque.py`: la construcción de `AppConfig` (~L734).
8. Tests de referencia: `tests/test_config_persistence.py` (el grueso: 534
   líneas), `tests/test_current_behavior_v1.py`, `tests/test_cli.py` (parte de
   configuración), `tests/test_library_resolution.py`,
   `tests/test_metadata_resolution.py`, `tests/test_ui_arguments.py`,
   `tests/test_apple_import.py`, `tests/test_apple_library.py`,
   `tests/conftest.py` (`write_v2_config` L168, `default_location` L185) y
   `tests/test_media_library_terminology.py`.

Antes de modificar nada, comprueba el estado del repositorio y ejecuta la
verificación disponible:

```sh
git status --short
uv run pytest -q
uv run ruff check .
```

No hagas `git commit`, `git push` ni cambios de configuración de git sin
permiso explícito. En esta fase no hay `git mv`: ningún fichero cambia de
nombre.

---

## 2. Contrato que debe quedar al terminar

```toml
# config.toml — versión 3 (ADR 0001)
version = 3

[[media_library]]
name = "principal"
path = "/ruta/a/biblioteca"
tier = "fast"
```

```python
# src/foto/storage/config.py — superficie nueva
LATEST_CONFIG_VERSION = 3
MEDIA_LIBRARY_SECTION = "media_library"   # sustituye a LIBRARY_SECTION/LOCATIONS_KEY

@dataclass(frozen=True)
class AppConfig:
    config_path: Path
    metadata_path: Path | None = None
    version: int = 1
    geocoding: GeocodingSettings = field(default_factory=GeocodingSettings)
    apple_photos: ApplePhotosSettings = field(default_factory=ApplePhotosSettings)
    locations: tuple[Location, ...] = ()   # el nombre «locations» se retira en la fase ADR 0010
    legacy_warning: str | None = None      # nuevo: texto del aviso único, None si no hay aviso
    # «library_path» desaparece: v1 se convierte al leer (entrada «default»)
```

**Invariantes del contrato:**

- **Validaciones idénticas a las de hoy** para cada entrada de
  `[[media_library]]`: `name` de texto no vacío y único, `path` de texto no
  vacío, sin esquema `://`, expandida y absoluta, única entre entradas;
  `tier` en `fast`/`archive`. Reutiliza el validador de la lista de v2: un
  solo validador para v3 y para la conversión de v2.
- **Conversión al leer:** v1 (`[library].path`) equivale a una entrada
  `default` (`DEFAULT_LOCATION_NAME`, `DEFAULT_LOCATION_TIER`); v2
  (`[[library.locations]]`) produce una entrada por elemento, conservando
  `name`, `path` y `tier`. Una config v1/v2 sin declaración sigue devolviendo
  `locations = ()` y sin aviso.
- **Aviso único** (`legacy_warning`): se rellena cuando el fichero existe con
  `version < 3` y declara biblioteca. Un solo texto para v1 y v2 (la
  redacción propuesta está en S2 y el test la fija carácter a carácter). Cada
  binario lo muestra una vez: CLI en stderr sin cambiar el código de salida;
  UI en la barra de estado al arrancar.
- **Sintaxis antigua en un fichero v3** (`[library]` o
  `[[library.locations]]` con `version = 3`): `ConfigError`. Y la sintaxis
  nueva (`[[media_library]]`) en un fichero sin `version` o con
  `version < 3`: `ConfigError` (simétrico a la regla vigente de la lista en
  v1).
- **Escritor:** `save_config` escribe siempre `version = 3`. Fichero nuevo →
  plantilla canónica comentada (abajo). Fichero existente en v1 o v2 con
  declaración → se reescribe el bloque de declaración a `[[media_library]]`
  y se actualiza la línea `version`; comentarios, claves y secciones
  desconocidas, `[metadata]`, `[geocoding]` y `[apple_photos]` se conservan
  byte a byte (C01), con escritura atómica y re-parseo del resultado (C02,
  C06). Fichero existente sin nada que escribir (`config.locations` vacía) →
  queda intacto, versión incluida (mismo conservadurismo de hoy con v2).
- **Diálogo de primera ejecución:** actúa sin fichero y en ficheros v1 y v3
  sin declaración, y persiste una única entrada `default` en v3. En un
  fichero **v2** sin declaración se conserva el guard explícito de hoy (error
  que pide editar a mano), con el texto actualizado a la sintaxis vigente.
  Decisión de este prompt: no amplíes el diálogo a v2.
- **Plantilla canónica** para fichero nuevo (el bloque entero comentado, para
  que el lector no la rechace):

  ```toml
  version = 3

  # [[media_library]]
  # name = "principal"
  # path = "/ruta/a/biblioteca"
  # tier = "fast"
  ```

- **No se toca aquí:** `Location`, `LocationStatus`, `AppConfig.locations`,
  `DEFAULT_LOCATION_NAME`, `DEFAULT_LOCATION_TIER`, `LOCATION_TIERS`
  (fase ADR 0010); `FOTO_LIBRARY`, `ENVIRONMENT_LIBRARY`, `library_path`
  como identificador local o parámetro (fase ADR 0008); el esquema del
  catálogo (fase ADR 0010); `:locations` y la familia `photo` (N7).
- El test de regresión terminológico **se amplía** (N3), no se reescribe.

---

## 3. Tareas

### [x] S1 — ADR 0001: reescritura con el vocabulario y el modelo vigentes (N2)

1. Reescribe `docs/adr/0001-configuracion.md` por completo: el título no
   cambia («Almacenamiento de la configuración») y se conservan el número, el
   estado y la fecha. La declaración pasa a `[[media_library]]` en
   `version = 3` con el ejemplo TOML de § 2; se declara la **lectura de v1 y
   v2** con aviso único y la reescritura en el siguiente guardado;
   `library.toml` se menciona sin detalle como historia retirada, remitiendo
   al ADR 0010 (regla 5 de § 2 del plan).
2. «Configuración de la biblioteca → dentro de la biblioteca» y
   «Precedencia» se actualizan al vocabulario vigente («biblioteca», glosa en
   la primera mención). Las 6 líneas con «fototeca» (L14, L49, L61, L65, L69
   y L97) desaparecen: «fototeca» → «biblioteca», y las rutas
   `<fototeca>/…` → `<biblioteca>/.foto/…` (`.foto/` está congelado).
3. La situación anterior (v1 con `[library].path`, v2 con
   `[[library.locations]]`, escritura conservadora solo de `path`) queda
   registrada como **entrada fechada** (2026-12-05) en «Alternativas
   descartadas», con el motivo y la referencia a ADR-0000.
4. «Reglas de implementación», «Consecuencias» y «Pendiente» se ajustan a v3;
   «Pendiente» remite al plan por ADR (§ 8). Los apartados que describen algo
   que decide otro ADR (metainformación, Apple) remiten sin detalle.
5. Verificación: `grep -niE 'fototeca' docs/adr/0001-configuracion.md`
   devuelve 0; el ADR menciona `[[library.locations]]` y `[library].path`
   **solo** como formatos de lectura antigua.

> Nota: el cuerpo no conserva nombres antiguos salvo los que el ADR describa
> como lectura de versiones anteriores (§ 3.0.1 del plan). No crees un ADR
> 0012 y no edites otros ADR.
>
> Nota (2026-12-06): hecha. «Precedencia» se reescribe sin `--library` ni
> `FOTO_LIBRARY` como fuentes (ya retirados por ADR 0010) y remite al ADR
> 0008 para la metainformación. «Alternativas descartadas» incorpora la
> situación anterior fechada (2026-12-05) con el motivo y la referencia a
> ADR-0000. Verificación: `grep -niE 'fototeca'` → 0; las menciones de
> `[library]`/`[[library.locations]]` quedan solo como formatos de lectura
> antigua.

### [x] S2 — Lector v3 y conversión en `storage/config.py`

1. `LATEST_CONFIG_VERSION = 3` y constante nueva
   `MEDIA_LIBRARY_SECTION = "media_library"`. `LIBRARY_SECTION`, `LOCATIONS_KEY`
   y `_validate_library_section` se retiran (sus usos quedan solo en el
   conversor de formatos antiguos, con nombres nuevos).
2. Nuevo validador de entradas (`_validate_media_library_entries` o nombre
   equivalente): una entrada por `[[media_library]]` con las mismas reglas que
   hoy tiene `[[library.locations]]` (§ 2). Errores con mensaje en español que
   citen la sintaxis vigente.
3. `load_config`: en v3 lee `[[media_library]]`; en v1/v2 usa un **conversor**
   (`_convert_legacy_library_section` o equivalente) que reemplaza a
   `_validate_library_section`: v1 → entrada `default` (fast) desde
   `[library].path`; v2 → una entrada por elemento de la lista, conservando
   `name`/`path`/`tier`. Mantiene las reglas duras de hoy: lista en v1 es
   error, `path` suelto en v2 es error, ambigüedad prohibida.
4. `legacy_warning: str | None = None` en `AppConfig`; se rellena en la
   conversión de v1/v2 con declaración. Redacción propuesta (ajústala si el
   test la fija mejor): «La configuración usa el formato antiguo (version = 1
   o 2). Se ha leído y se reescribirá en 'version = 3' ('[[media_library]]')
   en el próximo guardado.»..
5. Un fichero `version = 3` con `[library]` o `[[library.locations]]` →
   `ConfigError`; `[[media_library]]` en un fichero `version < 3` o sin
   `version` → `ConfigError`.
6. `AppConfig.library_path` desaparece del dataclass y de todo el árbol
   (llamadores en S4). El conversor de v1 puede usar un `library_path` local
   transitorio: es un identificador de la fase ADR 0008, no lo fuerces.
7. Los docstrings y mensajes del módulo se actualizan a la sintaxis vigente;
   los del conversor antiguo citan v1/v2 como formatos heredados.
>
> Nota (2026-12-06): hecha. Nombres fijados: `MEDIA_LIBRARY_SECTION`,
> `_validate_media_library_entries` (validador único v3 + conversión v2),
> `_convert_legacy_library_section` (v1/v2), `_validate_declaration`
> (despacho por versión + aviso). La redacción del aviso se fijó con «a» en
> lugar de «en» («se reescribirá a 'version = 3'») y con la versión real del
> fichero entre paréntesis; el test la fija carácter a carácter.

### [x] S3 — Escritor v3 en `storage/config.py`

1. `_render_canonical` escribe la plantilla canónica comentada de § 2
   (`version = 3` + bloque `# [[media_library]]` completo). Conserva la
   indentación y el comentario de la ruta de ejemplo tal como lo fija el test.
2. `_update_library_path` (y `_path_line_details` si el reescritor nuevo no la
   usa) se retira. Nuevo `_rewrite_declaration_v3(text, config)` (nombre
   fijado por este prompt): localiza el bloque `[library]` /
   `[[library.locations]]` y lo sustituye por las entradas
   `[[media_library]]` de `config.locations` (con `name`, `path` escapado con
   `_escape_toml_string`, `tier`), actualiza la línea `version` a 3 y deja el
   resto del fichero byte a byte. Si no hay bloque de declaración, lo añade al
   final (como hacía `_update_library_path` con la sección).
3. `save_config`: valida el contenido existente antes de tocarlo (C02),
   reescribe con `_rewrite_declaration_v3`, re-parsea el resultado (C06) y
   persiste con `_write_text_atomic` (C01). Sin fichero previo escribe la
   plantilla canónica. Con `config.locations` vacía y fichero existente con
   declaración: no toca nada (intacto, versión incluida). Los guards que hoy
   rechazan escribir en v2 desaparecen: ahora se convierte.
4. El diálogo de primera ejecución (S4.1) es el único llamador en producción;
   su entrada es `default`.

> Nota: la reescritura debe poder aplicar dos veces seguidas (idempotente) y
> conservar los comentarios del bloque que sustituye no es exigible; lo que se
> exige es conservar comentarios y secciones **fuera** del bloque de
> declaración. Fija ambos comportamientos en el test, carácter a carácter.
>
> Nota (2026-12-06): hecha. Nombres fijados: `_rewrite_declaration_v3`,
> `_declaration_header`, `_declaration_block_v3`, `_update_version_line`
> (la línea `version` solo se toca en el nivel raíz; si no existe se inserta
> antes de la primera cabecera). Fichero nuevo con entradas escribe el bloque
> real; la plantilla canónica comentada es el caso sin entradas (necesario
> para que el diálogo persista la entrada `default`). Los comentarios y
> líneas en blanco posteriores a la última clave del bloque sustituido se
> conservan (separan las secciones siguientes). Tests de idempotencia,
> conservación y plantilla: carácter a carácter.

### [x] S4 — Llamadores: diálogo, CLI, resolver, docstrings y bench

1. `src/foto/ui/app.py` — diálogo de primera ejecución (~L1149–1204):
   construye `AppConfig(config_path=…, locations=(Location(DEFAULT_LOCATION_NAME,
   library_path, DEFAULT_LOCATION_TIER),), version=3)` y guarda. El guard de
   config v2 sin declaración pasa a dispararse **solo** para ficheros v2 (no
   para v3) y su texto cita la sintaxis vigente: para v3 el diálogo sí escribe.
   Actualiza el docstring del módulo (L54–57) y el comentario del diálogo.
2. `src/foto/storage/resolver.py`: los mensajes de `FOTO_LIBRARY` (L98–102) y
   de ausencia de declaración (L168–172) citan `[[media_library]]` como
   sintaxis vigente y v1/v2 como heredada. `resolve_locations` y el resto de
   identificadores no cambian de nombre (fase ADR 0010).
3. `src/foto/indexer/cli.py`: docstring (L34), mensaje de ausencia (~L292–295)
   y emisión del aviso único: si `config.legacy_warning` no es `None`,
   imprímelo una vez en stderr sin cambiar el código de salida.
4. Docstrings con la sintaxis antigua fuera del lector: `core/indexing.py`
   (2 líneas), `transfer/cli_export.py` (2), `transfer/cli_import.py` (2),
   `storage/catalog.py` (2), `storage/sync.py` (1) → citan `[[media_library]]`
   (o v3) en los pasajes que describen la declaración actual.
5. `scripts/bench_arranque.py` (~L734): construye el `AppConfig` con
   `locations=(default_location(raiz),)` y `version=3` (importar el helper de
   `tests/conftest.py` no está permitido: replica la construcción
   localmente). Se ejecuta una vez al cerrar la fase (S7) para comprobar que
   termina con código de salida 0.
6. Tests que construyen `AppConfig` con `library_path=`: `test_ui_worker_preparation.py`
   (L90), `test_ui_progressive.py` (L867), `test_ui_two_phase_startup.py`
   (L65), `test_ui_locations.py` (L222) y `test_ui_tags.py` (L182) →
   `locations=(…)`. Los literales de config v1/v2 que **ejercitan la lectura
   antigua** no se tocan (S6).

> Nota (2026-12-06): hecha. El aviso único se emite también en
> `foto-export`/`foto-import` (stderr, código de salida intacto), porque el
> contrato (§ 2) lo pide para **cada binario** y S4.3 solo nombraba al
> indexador: dos lecturas de config por binario (load_config +
> resolve_locations), al estilo del indexador. El diálogo de primera
> ejecución pasa a construir el `AppConfig` con la entrada y a usar
> `config.locations` tras el guardado.

### [x] S5 — Documentación viva: los pasajes de configuración (por temas)

1. `AGENT.md` § «Configuración» (L199–241): la viñeta de declaración
   (L208–209), la tabla de precedencia (L228–231) y la nota de guardado
   (L236) pasan a la sintaxis v3: la declaración es `[[media_library]]`, la
   UI persiste una única entrada `default` y no escribe `[metadata].path`;
   las demás entradas se editan a mano.
2. README: el pasaje de guardado (L267–268), el epígrafe de resolución
   (L276–277) y su fila de la tabla (L288), el ejemplo de config (L310–336:
   bloque `[library]`, lista `[[library.locations]]` y sus comentarios) y las
   menciones de L424–425, L456–457 y L515–516 pasan a `[[media_library]]` en
   `version = 3`, conservando los avisos de edición manual donde los haya.
3. `docs/diseno-ui.md` «Apertura de la sesión» (L654–660): «sin config» pasa
   a describir el diálogo persistiendo la entrada `default` en v3; «Config v1
   sin `[library].path`» → diálogo; «Config v2 sin `[[library.locations]]`» →
   el guard explícito se conserva, con la sintaxis vigente en el texto.
4. `src/foto/resources/ayuda.md` L104: solo la sintaxis citada pasa a
   `[[media_library]]`; la prosa del modelo multi-biblioteca la reescribe la
   fase ADR 0010 — no la anticipes.
5. Verificación parcial de la tarea: las menciones a la sintaxis antigua que
   queden en doc viva son solo de **lectura heredada** (si decides conservar
   alguna, anótala en el reporte; el criterio del plan es que la sintaxis
   vigente sea la única que aparezca como vigente).

> Nota: `docs/adr/0000-terminologia.md` no se edita y los demás pasajes de
> README/`AGENT.md` (tolerancia, panel, indexado) son de la fase ADR 0010.
>
> Nota (2026-12-06): hecha. Menciones de sintaxis antigua que se conservan en
> doc viva, todas como lectura heredada explícita: README L278-279 y L521-522
> («los formatos antiguos … se convierten al leer»), `AGENT.md` L209-210 (el
> mismo pasaje) y `docs/diseno-ui.md` L661 (el nombre del estado «Config v2
> sin `[[library.locations]]`», que describe un fichero antiguo). El ejemplo
> TOML del paquete Apple del README pasa a v3 con la declaración única.

### [x] S6 — Tests: suite de config en v3, lectura antigua y vigilancia (N3)

1. `tests/test_config_persistence.py` (25 líneas con la sintaxis, 12 con el
   atributo): los tests de escritura pasan a v3 (plantilla canónica, idempotencia,
   conservación de comentarios y secciones fuera del bloque, `version = 3` en la
   línea). Los de lectura antigua conservan v1/v2 y añaden la aserción del
   aviso único. Los que hoy esperan «v2 se deja intacto» pasan a esperar
   reescritura a v3 cuando hay entradas que escribir. Los literales de
   **contenido de config** cambian en pareja con las plantillas de
   `storage/config.py`.
2. `tests/test_current_behavior_v1.py`: sigue ejercitando v1; añade la
   aserción de `legacy_warning` donde cargue un fichero con declaración.
3. `tests/test_cli.py` (13 líneas): actualiza la parte de configuración a v3;
   los tests de `FOTO_LIBRARY` conservan su expectativa de error, con el
   texto nuevo del mensaje.
4. `tests/test_library_resolution.py` (4), `tests/test_metadata_resolution.py`,
   `tests/test_ui_arguments.py` (4), `tests/test_apple_import.py` (2) y
   `tests/test_apple_library.py` (2): literales de fixtures que declaran
   biblioteca pasan a v3 salvo los que prueben la lectura antigua.
5. `tests/conftest.py`: `write_v2_config` se queda (es el generador de
   formatos antiguos); añade `write_v3_config(path, entries)` con el mismo
   estilo. `default_location` no cambia de nombre (fase ADR 0010).
6. Tests nuevos: conversión de v1 (entrada `default`, `tier = "fast"`),
   conversión de v2 (una entrada por elemento), aviso único (texto y una sola
   emisión), reescritura a v3 sobre v1 y sobre v2 conservando el resto
   (carácter a carácter), rechazo de sintaxis antigua en v3, rechazo de
   `[[media_library]]` en `version < 3`, diálogo de primera ejecución
   persistiendo la entrada `default`, y plantilla canónica carácter a
   carácter.
7. `tests/test_media_library_terminology.py`: amplía `RETIRED_IDENTIFIERS`
   (N3) con `LIBRARY_SECTION`, `LOCATIONS_KEY`, `_validate_library_section`,
   `_update_library_path` y el patrón del atributo retirado `\.library_path`
   en `src/` y `tests/`. Excepción documentada en el test: los literales TOML
   `[library].path` y `[[library.locations]]` dentro de los mensajes del
   lector antiguo (`storage/config.py` y `storage/resolver.py`) se permiten;
   la vigilancia es por identificador, no por el literal.

> Nota: no renombres ficheros de test (N8 llega con su ADR) ni toques
> aserciones de «cargando el resto», banner o textos de UI de otras fases.
>
> Nota (2026-12-06): hecha. Tests nuevos: conversión v1→`default` y v2→lista
> con el aviso carácter a carácter (`test_config_persistence.py`, que se
> reescribe entero), aviso sin declaración (v1/v2 sin nada que declarar),
> reescritura v1→v3 y v2→v3 conservando el resto, idempotencia, plantilla
> canónica, rechazo de sintaxis antigua en v3 y de `[[media_library]]` fuera
> de v3, lectura v3 (sin aviso, validaciones), emisión única en CLI
> (`test_cli.py`, `test_transfer_export.py`), diálogo de primera ejecución
> persistiendo `default` y guard v2 conservado (`test_ui_arguments.py`, con
> sustitutos sin pantalla) y resolución v3 (`test_library_resolution.py`).
> La vigilancia (N3) usa regex con límites de palabra: `LEGACY_*` no dispara
> falsos positivos; el patrón del atributo lleva un lookbehind que excluye
> `self.library_path` (atributo de la ventana, fase ADR 0008) y se verificó
> que falla ante una reintroducción.

### [x] S7 — Verificación, suite y reporte

1. Ejecuta y registra la salida de:

   ```sh
   git status --short
   grep -rnE '\[\[library\.locations\]\]|\[library\]\.path' --include='*.py' src tests
   grep -rnE '\[\[library\.locations\]\]|\[library\]\.path' README.md AGENT.md docs/diseno-ui.md src/foto/resources/ayuda.md
   grep -rn 'legacy_warning' --include='*.py' src
   uv run pytest -o addopts='' -q
   uv run ruff check .
   uv run python -m scripts.bench_arranque --help >/dev/null 2>&1 || \
     uv run python scripts/bench_arranque.py --help >/dev/null 2>&1
   ```

2. Veredictos esperados: el primer `grep` devuelve líneas **solo** en el
   conversor de formatos antiguos de `storage/config.py` y en los mensajes
   heredados de `storage/resolver.py` e `indexer/cli.py`; el segundo devuelve
   0 líneas con la sintaxis antigua como vigente (solo menciones explícitas
   de lectura heredada, si las conservas); `legacy_warning` aparece en
   `config.py` y en los puntos de emisión (CLI y UI); `uv run
   ruff check .` limpio; la suite completa en verde con los tests nuevos. Si
   aparece el segfault intermitente conocido, repite con
   `QT_QPA_PLATFORM=offscreen` y el recolector de basura desactivado, como
   documenta `prompts/indicador-actividad-ui.md` § 10, y registra el código
   de salida; no añadas scripts al repo para sortearlo.
3. Revisa `git diff --stat`: solo los ficheros de S1–S6 más este prompt.
   Ningún ADR distinto del 0001, ningún renombrado de identificadores de raíz
   y ningún fichero renombrado. Verifica que `tests/test_ui_documented_features.py`
   pasa (esta fase no toca comandos ni ayuda).
4. Rellena el § 6 con: tests nuevos, suite completa, recuentos antes/después
   de los `grep` y las notas `[x]` de S1–S6 con sus desviaciones. **No hagas
   commit ni push.**

---

## 4. Fuera del alcance de este prompt

- **Fase ADR 0010:** `Location` → `MediaLibrary`, `AppConfig.locations` →
  `AppConfig.media_libraries`, `LocationStatus`, `DEFAULT_LOCATION_*`,
  `LOCATION_TIERS`, esquema v8, `sync_locations`, panel y `:libraries`. No
  anticipes nada de eso.
- **Fase ADR 0008:** `FOTO_LIBRARY`, `ENVIRONMENT_LIBRARY`, `library_path`
  como identificador (locales incluidos), `LibraryError` y el módulo
  `storage/library.py`.
- **Fases ADR 0002/0006/0007:** esquema, `photo_hash`, `photo_tags`, formato
  de export/import.
- La familia `photo` (N7), los fixtures `tmp_path / "biblioteca"`, `.foto/`,
  `FOTO_CONFIG`, `FOTO_METADATA`, los nombres de Apple y `:sort location`.
- Los demás pasajes de README/`AGENT.md`/`diseno-ui.md` que no tratan de
  configuración, y la prosa del modelo multi-biblioteca de `ayuda.md` (la
  reescribe la fase ADR 0010; aquí solo la sintaxis citada).
- Los informes históricos de `prompts/` (solo se añade este prompt) y
  cualquier ADR 0012.
- Nuevas dependencias, commits, pushes o escritura en los originales de la
  biblioteca del dueño.

---

## 5. Definición de done

- [x] ADR 0001 reescrito con v3 `[[media_library]]`, lectura de v1/v2 con
      aviso, `library.toml` remitido al ADR 0010, situación anterior fechada
      en «Alternativas descartadas», título/estado/fecha intactos y 0 líneas
      con «fototeca».
- [x] `load_config` lee v3 y convierte v1/v2 con las validaciones de hoy;
      `legacy_warning` en `AppConfig` y aviso único emitido por CLI (stderr,
      código de salida intacto) y UI (barra de estado).
- [x] `save_config` escribe siempre v3, reescribe el bloque de declaración y
      conserva el resto byte a byte; plantilla canónica comentada; fichero
      v2 sin nada que escribir queda intacto; diálogo persiste la entrada
      `default` (y el guard v2 se conserva).
- [x] `AppConfig.library_path` retirado del árbol; `_update_library_path`,
      `LIBRARY_SECTION`, `LOCATIONS_KEY` y `_validate_library_section` sin
      usos fuera del conversor antiguo.
- [x] `[[library.locations]]` y `[library].path` en `src/` solo en el lector
      de formatos antiguos y sus mensajes; la sintaxis vigente en doc viva es
      `[[media_library]]` en `version = 3`; vigilancia del test de regresión
      ampliada (N3) y verificada que falla ante una reintroducción.
- [x] Suite completa en verde (1323 + los tests nuevos de esta fase) y
      `uv run ruff check .` limpio.
- [x] `git diff --stat` revisado, sin commits ni pushes y sin ficheros nuevos
      aparte de este prompt y de los tests nuevos.

---

## 6. Reporte de ejecución (rellenar al terminar)

**Tests nuevos:** 15 (1323 → 1338). `tests/test_config_persistence.py`: 10
(lectura y conversión de v1/v2 con el aviso carácter a carácter, aviso
ausente sin declaración, reescritura v1→v3 y v2→v3 conservando el resto,
idempotencia, plantilla canónica, sintaxis antigua en v3 y
`[[media_library]]` fuera de v3, lectura v3 y sus validaciones);
`tests/test_ui_arguments.py`: 2 (diálogo de primera ejecución persistiendo la
entrada `default` en v3 y guard v2 conservado, con sustitutos sin pantalla);
`tests/test_cli.py`: 1 (emisión única del aviso en `foto-index`, código de
salida intacto); `tests/test_transfer_export.py`: 1 (misma emisión en
`foto-export`); `tests/test_library_resolution.py`: 1 (resolución de una
declaración v3); `tests/test_media_library_terminology.py`: 1 (vigilancia de
identificadores retirados, N3, verificada que falla ante una
reintroducción).
**Suite completa:** 1338 passed con `uv run pytest -o addopts='' -q` (los
1323 previos siguen en verde). **`uv run ruff check .`:** limpio.

**Recuentos antes/después** (`grep -rnE '\[\[library\.locations\]\]|\[library\]\.path' …`,
excluyendo `__pycache__`):

| Grupo | Antes | Después | Veredicto |
| --- | ---: | ---: | --- |
| `src/` (total) | 42 | 25 (solo lector antiguo y mensajes) | OK: `config.py` 10 (conversor y sus comentarios), `resolver.py` 4 (docstring, error de `FOTO_LIBRARY` y ausencia de declaración), `indexer/cli.py`, `cli_export.py`, `cli_import.py` 3+3+3 (epílogos y mensajes citando v1/v2 como heredados), `ui/app.py` 2 (epílogo) |
| `tests/` | 56 | 23 | OK: literales de lectura antigua (`test_config_persistence.py` 16, `test_library_resolution.py` 2, `test_current_behavior_v1.py` 1), generador del formato antiguo (`conftest.py` 2) y la excepción documentada del test terminológico (2) |
| Doc viva (README, `AGENT.md`, `diseno-ui.md`, `ayuda.md`) | 26 | 7 | OK: README 5, `AGENT.md` 2 y `diseno-ui.md` 1, todas como menciones explícitas de lectura heredada («los formatos antiguos … se convierten al leer»); `ayuda.md` a 0 |

`legacy_warning` aparece en `storage/config.py` (definición y relleno) y en
los puntos de emisión: `indexer/cli.py`, `transfer/cli_export.py`,
`transfer/cli_import.py` (stderr, sin cambiar el código de salida) y
`ui/app.py` (barra de estado al arrancar, `QTimer.singleShot` con contexto).

**Bench:** `uv run python scripts/bench_arranque.py` con
`QT_QPA_PLATFORM=offscreen`: código de salida 0; la construcción del
`AppConfig` (v3, entrada `default`) funciona en el arranque progresivo
(populate completo de 25000 fotos: mediana 4087 ms).

**Segfault intermitente:** apareció en la suite completa (4 ejecuciones con
exit 139 a lo largo de la fase, siempre en los tests de filtro con `QThread`
de `tests/test_ui_tags.py`, incluido el estado previo a esta fase: el
baseline de 1323 también necesitó 3 intentos). Protocolo aplicado según
`prompts/indicador-actividad-ui.md` § 10 (`QT_QPA_PLATFORM=offscreen` +
`gc.disable()`, sin pantallas, sin scripts añadidos al repo): con el estado
final de la fase, la suite cerró en verde en el primer intento (1338 passed,
exit 0).

**Desviaciones:** las registradas en las notas `[x]` de S1–S7. Las
principales: (1) el aviso único se emite también en `foto-export` y
`foto-import` —el contrato (§ 2) lo pide para cada binario y S4.3 solo
nombraba al indexador— con su test en `test_transfer_export.py`; (2) un
fichero nuevo con entradas escribe el bloque `[[media_library]]` real y la
plantilla canónica comentada queda reservada al caso sin entradas
(necesario para que el diálogo persista la entrada `default`; el enunciado
de S3.1 se lee en ese sentido); (3) la vigilancia del atributo retirado usa
el patrón `(?<!self)\.library_path` para no forzar el renombrado del
atributo `self.library_path` de la ventana, que es de la fase ADR 0008;
(4) el texto del aviso usa «se reescribirá a 'version = 3'» (en vez de
«en»). **Sin commits ni pushes.**
