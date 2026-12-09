# AGENT.md

Instrucciones para agentes de IA que trabajen en este repositorio.

`foto` es una biblioteca (media library, directorio de fotos y vídeos a indexar)
local-first en Python + Qt que aspira a sustituir a Apple
Photos. Es una herramienta personal, no un producto: prioriza claridad,
corrección y que la biblioteca sea inspeccionable por su dueño.

Antes de tocar nada, lee `README.md`. Es la fuente de verdad sobre alcance,
arquitectura y roadmap. Para cualquier cambio de interfaz, lee también
`docs/diseno-ui.md`.

## Estado actual

- UI funcional de `foto` en `src/foto/ui/`: la ventana orquestadora
  (`window.py`) monta los widgets enfocados —rejilla (`grid.py`), visor
  (`canvas.py`), paneles de metadatos y estado (`panels.py`) y ayuda
  (`help.py`)— con tokens, tipografía y QSS de los widgets en `theme.py` y el
  vocabulario de comandos de `:` en `commands.py`; demo con datos falsos en
  `prototype.py`.
  El modelo de UI (`MediaItem`) vive en `ui/models.py`, las
  reglas de presentación pura (orden, grupos, búsqueda, navegación vertical,
  teclas de grupo y la aritmética del color atenuado) en `ui/presentation.py`
  y la tabla unificada de teclas con contexto explícito (`(contexto, tecla,
  modificadores) → acción`, sin Qt) en `ui/keybindings.py`; la ventana ejecuta
  las acciones con un único dispatcher (`_dispatch`) con registro acción →
  handler. Todos son módulos sin Qt que la ventana consume.
- Indexador `foto-index` completo en `src/foto/indexer/` + `core/` + `storage/`:
  catálogo SQLite incremental (esquema v10, con las tablas `tags` y
  `media_tags` de [ADR 0006](docs/adr/0006-etiquetas.md)
  —`media_tags.source`
  ampliado con `'import'` por el
  [ADR 0007](docs/adr/0007-exportar-importar-metadatos.md)— y la etiqueta de
  sistema `fav` sembrada por `kind='system'`; la columna `apple_uuid`
  de [ADR 0009](docs/adr/0009-indexado-apple-photos.md) es la clave de unión
  con los assets de Apple), hashes SHA-256 de contenido,
  rutas relativas por biblioteca (`files.media_library_id` + `rel_path`, ADR 0010),
  reconciliación de ausencias, `exiftool` opcional y lock de
  escritor único. Es
  un **pipeline de fases** (`scan`, `geocode` y `apple-import`,
  [ADR 0005](docs/adr/0005-fases-y-geocodificacion.md)):
  la fase `geocode` geocodifica en inverso con Nominatim las fotos con GPS y
  sin lugar (`place_status`), con caché por celda de 3 decimales invalidada
  por zoom, throttle de 1 petición/segundo y parada por rechazo con
  reanudación; de la respuesta guarda la jerarquía normalizada y el detalle
  completo (`municipality`, `display_name` y `address` íntegro). Para hacerla
  correr los tests, el servicio es inyectable (`core/geocoding.py`) y sin red.
  La fase `apple-import` (opt-in con `[apple_photos] enabled = true`,
  ADR 0009) lee `Photos.sqlite` del paquete en solo lectura estricta
  (`storage/apple_photos.py`) e importa solo favoritos y personas al
  catálogo, con revocación import-only y respeto absoluto de lo manual.
- El catálogo vive en `<biblioteca>/.foto/catalog.sqlite`. Es reconstruible en lo
  que deriva del contenido (fotos, bibliotecas, metadatos, lugares); las
  etiquetas y los favoritos no se regeneran y exigen copia de seguridad: la vía
  de respaldo y de migración entre bibliotecas es `foto-export`/`foto-import`
  ([ADR 0007](docs/adr/0007-exportar-importar-metadatos.md), en
  `src/foto/transfer/`, sin Qt: dos ficheros JSON, `tags.json` y
  `places.json`). `foto-export` es solo lectura (no toma lock, WAL) y
  `foto-import` es escritor único: toma `index.lock` como `foto-index` y
  aplica merge aditivo idempotente (nunca borra; las filas que crea nacen
  `source='import'`). El indexador no importa Qt.
- El visor **consume el catálogo** (`ADR 0003`): lee solo desde
  `<biblioteca>/.foto/catalog.sqlite` (apariciones `present` de bibliotecas
  activas; las rutas absolutas salen del join con `media_libraries.path`,
  ADR 0010). El arranque es **progresivo** ([ADR
  0011](docs/adr/0011-arranque-progresivo.md)): la ventana se muestra
  inmediatamente con un estado de carga, la carga corre en un hilo worker
  con cancelación cooperativa (`should_continue` →
  `MediaLibraryLoadCancelled`) y la rejilla se popular por lotes de 500 ítems
  con coherencia de búsqueda, favoritos y navegación a medio populate. Si no existe el catálogo, la app avisa y se cierra. Con una
  biblioteca declarada no disponible (USB desmontado) la ventana se degrada
  y avisa: banner sobre la rejilla, panel de bibliotecas (`:libraries` o
  clic en el banner) y fotos fantasma con los datos del catálogo; el visor
  y las acciones que exigen el fichero quedan desactivadas con mensaje
  (tolerancia del ADR 0010, Decisión 6; la evaluación de disponibilidad
  vive en `storage/availability.py` y se ejecuta solo al cargar). Las búsquedas y
  ordenaciones se hacen contra el índice, incluida la búsqueda por lugar y
  el orden `:sort date`/`camera`/`location` con grupos por `Municipio, País`
  (`country` + `municipality`); el lugar llega de las columnas de `place_*`
  que la fase `geocode` llenó. `foto-index` es independiente (CLI/cron/systemd).
- El visor **escribe** las etiquetas y los favoritos en el catálogo con una
  conexión RW dedicada (`storage/tags.py`, `connect_read_write`, ADR 0006):
  no toma `index.lock` (WAL + `busy_timeout`), `f` conmuta la etiqueta de
  sistema `fav` con escritura inmediata y `:filter <expresión>` filtra en SQL
  por etiqueta, lugar o texto antes de materializar la rejilla (taxonomía plana).
- La imagen grande del visor se decodifica en segundo plano. Las miniaturas
  visibles de la rejilla se generan en un pool de trabajo, pidiendo al lector
  una decodificación ya escalada, y se guardan en una caché persistente en
  `<biblioteca>/.foto/thumbs/` indexada por hash de contenido, tamaño y versión.
  La caché es un derivado reconstruible; todavía no tiene poda ni límite de
  tamaño. En memoria solo se mantiene una ventana acotada de miniaturas y la
  navegación usa índices de las filas visibles. XMP no está implementado.
- `tests/` contiene una suite pytest que se ejecuta sin pantalla. Los tests de
  `core/` y `storage/` no necesitan Qt; los de UI importan PySide6 y usan
  `QT_QPA_PLATFORM=offscreen`. `pytest` y `ruff` están en el grupo `dev` de
  `pyproject.toml`.
- El MVP es **visualización y metadatos**, nada más. No adelantes edición,
  álbumes ni IA sin que se pida explícitamente.
- No inventes comandos de instalación, CI ni badges que no existan.

## Reglas no negociables

1. **Nunca modificar, mover ni borrar originales.** Toda escritura va a XMP,
   SQLite o a un nuevo fichero derivado (miniaturas, caché).
2. **El catálogo es la fuente de verdad de etiquetas y favoritos**
   ([ADR 0006](docs/adr/0006-etiquetas.md)). Los metadatos de usuario
   (etiquetas, favoritos) viven solo en `catalog.sqlite`: XMP deja de ser su
   fuente de verdad; el respaldo y la migración entre bibliotecas se hacen con
   `foto-export`/`foto-import` (JSON en `src/foto/transfer/`,
   [ADR 0007](docs/adr/0007-exportar-importar-metadatos.md)); la exportación
   XMP sigue siendo futurible y la importación XMP sigue sin existir.
   Los originales siguen intactos y todo lo escrito por `foto` vive en
   `.foto/` (regla 1), más el fichero de exportación que el usuario pida con
   `--out`. El resto de los datos del catálogo —fotos, bibliotecas,
   metadatos intrínsecos, lugares— sigue siendo derivable del contenido.
3. **Sin red por defecto.** Las únicas salidas a la red son la copia de
   seguridad a S3 (cuando exista, optativa) y la geocodificación inversa de
   las fotos con GPS contra OpenStreetMap en la fase `geocode` del indexador,
   activada por defecto y desactivable sin tocar código (`--skip geocode` o
   `[geocoding] enabled = false`). Nada de telemetría, analítica ni otros
   servicios externos.
4. **Multiplataforma real.** Omarchy (Arch + Hyprland/Wayland) y macOS son
   objetivos de primera clase. Aísla cualquier diferencia de sistema en
   módulos concretos, no la disperses por la UI.
5. **La UI no contiene lógica de negocio.** `core/` y `storage/` no deben
   importar Qt.
6. **Sin dependencias nuevas sin justificarlo.** Antes de añadir una librería,
   comprueba que la stdlib o una dependencia existente no bastan.
7. **Teclado primero.** Toda acción de la UI debe poder ejecutarse sin ratón.
   Los atajos siguen `docs/diseno-ui.md`; no inventes teclas ni cambies su
   significado sin actualizar ese documento y la ayuda integrada.

## Stack

- Python 3.12+
- PySide6 (LGPL, coherente con la licencia MIT del proyecto)
- `platformdirs` para ubicar configuración, caché y datos en Linux y macOS
- SQLite (catálogo implementado en `storage/catalog.py`; WAL, `user_version`,
  migraciones y `foreign_keys=ON`)
- Sidecars XMP; `exiftool` para lectura/escritura de metadatos. En el indexador
  actual es opcional y de solo lectura.
- pytest y ruff como dependencias de desarrollo, declaradas en
  `[dependency-groups].dev` de `pyproject.toml`
- `uv` como gestor de entorno y dependencias

Formatos de imagen: JPEG, HEIC y RAW vía `exiftool` + extracción de miniaturas
embebidas. No implementes decodificadores de RAW propios.

## Estructura actual

```
foto/
├── docs/
│   ├── adr/          # decisiones de arquitectura
│   └── diseno-ui.md  # reglas de interfaz
├── src/foto/
│   ├── core/         # hashing, scanner, metadatos, geocoding, indexado
│   ├── indexer/      # CLI foto-index, cliente Nominatim y __main__
│   ├── transfer/     # exportación e importación JSON de metadatos
│   │                 # (foto-export / foto-import, ADR 0007, sin Qt)
│   ├── storage/      # catálogo SQLite, exiftool, lock y config TOML
│   └── ui/           # ventana orquestadora, widgets (rejilla, visor,
│                     # paneles, ayuda), tokens y QSS de widgets, comandos,
│                     # modelo y presentación, demo y miniaturas
├── tests/            # suite pytest sin pantalla
└── README.md
```

Comandos disponibles:

```sh
uv sync
uv run foto
uv run foto-index
uv run foto-index --dry-run --json
uv run python -m foto.indexer --help
uv run foto-export --dry-run
uv run foto-export --out ~/backups
uv run foto-import --tags ~/backups/tags.json
PYTHONPATH=src .venv/bin/python -m foto.ui.prototype
uv run pytest
uv run ruff check .
```

## Convenciones de código

- Código e identificadores en inglés; comentarios, docstrings, documentación y
  textos visibles de la UI en español.
- Type hints en todas las funciones públicas.
- Usa `pathlib` para todas las rutas y `platformdirs` para localizar los
  directorios de configuración, caché y datos del usuario. Nunca concatenes
  strings para construir rutas.
- `dataclasses` para modelos de datos; evita dicts sueltos cruzan módulos.
- Errores explícitos: excepciones propias en `core`, nunca `except: pass`.
- Operaciones de disco potencialmente lentas (indexar, miniaturas) fuera del
  hilo de UI.
- Nada de estado global mutable; la configuración se pasa explícitamente.

## Configuración

Decisión completa en `docs/adr/0001-configuracion.md`; las tres cadenas de
resolución (configuración, biblioteca y metainformación), en
`docs/adr/0008-resolucion-de-ubicaciones.md`. Resumen operativo:

- **Global del usuario:** `config.toml` en `platformdirs.user_config_dir("foto")`.
  Formato TOML, legible y editable a mano. Sección opcional `[metadata]` con
  `path` (opt-in; `save_config` nunca la escribe ni la reordena). La
  biblioteca se declara aquí —y solo aquí—: `[[media_library]]` en
  `version = 3` (los formatos antiguos `[library].path` en v1 y
  `[[library.locations]]` en v2 se convierten al leer, con un aviso único);
  las demás entradas se editan a mano
  ([ADR 0010](docs/adr/0010-bibliotecas-distribuidas.md)).
- **De la biblioteca:** la tabla `media_libraries` del catálogo
  (esquema v8) es la única referencia de bibliotecas (nombre, path, tier,
  estado). El descriptor `library.toml` ya no existe (ADR 0010): no se
  crea, no se lee y no se valida; los descriptores ya presentes en `.foto/`
  se ignoran (huérfanos) y no se borran. La coherencia del sistema es
  «config ↔ catálogo»: `foto-index` la sincroniza al arrancar, dentro del
  lock.
- **Metainformación:** `catalog.sqlite`, `thumbs/`, `index.lock` y
  `exports/` viven juntos en el directorio resuelto, que por
  defecto es `<biblioteca>/.foto` (con una sola ubicación declarada,
  `<única ubicación>/.foto`; con varias, obligatorio concretarla con
  `--metadata`/`FOTO_METADATA`/`[metadata].path`) y puede vivir fuera de la
  biblioteca (p. ej. la biblioteca de Apple Photos: allí es obligatorio, ADR 0009,
  y *Full Disk Access* es requisito del entorno). Nunca dentro de una
  ubicación `archive` ni de un paquete Apple (ADR 0010).
- **Secretos:** llavero del sistema o variables de entorno. Nunca en `config.toml`.
- **Precedencia (override CLI → entorno → `config.toml` → por defecto):**
  biblioteca: sin CLI: `[[media_library]]` de `config.toml` más
  `FOTO_MEDIA_LIBRARY`, que declara una biblioteca adicional (se añade a las
  de config); `FOTO_LIBRARY` se lee con aviso como valor heredado y
  `--library` no existe (ADR 0008 y ADR 0010). Sin declaración, el diálogo
  de primera ejecución (solo UI, en ficheros nuevos, v1 y v3 sin declaración)
  persiste una única entrada
  `default` en v3.
  Metainformación: `--metadata` → `FOTO_METADATA` → `[metadata].path` →
  `<única ubicación>/.foto`. Config: `--config` → `FOTO_CONFIG` →
  `platformdirs`. Los cuatro binarios comparten los resolutores de
  `storage/resolver.py`; la UI acepta `--config` y `--metadata` y nunca
  escribe `[metadata].path` ni entradas `[[media_library]]` adicionales.
- **Requisitos:** lectura con `tomllib`, escritura atómica, campo `version` con
  migración, errores explícitos y `pathlib`.
- **Prohibido:** `.env` como fuente de verdad y `QSettings`. La carga y la
  escritura de configuración no viven en la UI.

## Indexador y catálogo

Decisión completa en `docs/adr/0002-indexado.md`.
El marco de fases y la geocodificación, en `docs/adr/0005-fases-y-geocodificacion.md`.
Resumen operativo:

- **Identidad:** `sha256:<64 hex>` del contenido. Una fila en `media` por hash y
  N filas en `files` (esquema v9 del ADR 0002, más la columna
  `apple_uuid` del v7, ADR 0009) por `(media_library_id, rel_path)`,
  con la tabla `media_libraries` de bibliotecas declaradas como única
  referencia de bibliotecas.
- **Escrituras:** solo en `<biblioteca>/.foto/`. Nunca se modifican, mueven ni
  borran originales. El catálogo es un índice reconstruible.
- **Incremental:** firma `(size, mtime_ns, inode, device)`; el hash solo se
  calcula para altas y cambios. `--full` fuerza un rehash completo y reextrae
  metadatos. El resumen expone `hashed_files` y `metadata_extracted` para que ese
  trabajo sea visible aunque `unchanged` no cambie.
- **Multi-biblioteca (ADR 0010):** al arrancar, `foto-index` sincroniza la
  declaración de la config con la tabla `media_libraries` (alta, cambio,
  baja con filas marcadas `deleted`, reactivación; idempotente,
  `--dry-run` calcula el diff sin escribir y `--json` lo reporta en el
  bloque `media_libraries`) y después recorre solo las bibliotecas
  declaradas y disponibles: una ausente avisa y degrada (salida 0, sus
  filas no se tocan).
- **Ausencias:** se marcan `missing` por reconciliación con la tabla temporal
  `seen`, por biblioteca; un recorrido parcial o una raíz ausente no marcan
  nada. `--prune` solo borra filas del catálogo —nunca ficheros— y solo de
  bibliotecas verificadas presentes en esa ejecución y de bibliotecas
  `deleted` (ventana `--prune-after` medida desde el `deleted_at` de la
  biblioteca).
- **Biblioteca de Apple Photos** ([ADR 0009](docs/adr/0009-indexado-apple-photos.md)):
  si la raíz es un paquete `.photoslibrary`, el escaneo se restringe a
  `originals/` con una `ScanPolicy` declarativa (`core/scanner.py`), inyectada
  en el `Indexer` como el resto de dependencias; la metainformación no puede
  resolverse dentro del paquete por ninguna vía (`storage/resolver.py` lo
  exige con un error explícito) y un permiso denegado por TCC se reporta como
  recorrido `partial` sugiriendo *Full Disk Access*, sin marcar ausencias.
  Sin *Full Disk Access* el paquete ni siquiera se puede leer: requisito del
  entorno. La fase `apple-import` (opt-in, `[apple_photos] enabled = true`)
  lee `database/Photos.sqlite` en solo lectura estricta
  (`mode=ro&immutable=1`, sin `-wal`/`-shm`) e importa únicamente
  favoritos (`fav`, `source='import'`) y personas con su región facial
  (etiquetas `person` sugeridas); el vínculo es `media.apple_uuid` y lo
  puesto a mano jamás se sobrescribe ni se revoca (quitar con `f` un
  favorito importado deja una fila `rejected` que impide que la
  importación lo reviva). El resto de metadatos de Apple queda fuera
  (roadmap, Fase 5).
- **Metadatos:** EXIF de la imagen, normalizados; `exiftool` es opcional, de solo
  lectura, sin shell y por lotes. Sin él quedan `pending`.
- **Fases:** una pasada ejecuta `scan`, `geocode` y `apple-import` (este
  último solo con la sección activada); `--skip` excluye fases y cada
  fase se registra en `run_phases` con estado y contadores. La
  geocodificación (`geocode`) consulta Nominatim con un User-Agent propio
  y como máximo 1 petición por segundo; ante un rechazo se detiene sin
  marcar error, reanudando en la siguiente pasada.
- **Concurrencia:** WAL, `foreign_keys=ON`, `busy_timeout` y lock exclusivo en
  `.foto/index.lock`. Un solo escritor; el futuro lector no debe bloquearse.
- **Transferencia:** `foto-export` (solo lectura del catálogo, sin lock) y
  `foto-import` (escritor único: toma `index.lock` porque rellena `place_*`)
  viven en `src/foto/transfer/`, sin Qt
  ([ADR 0007](docs/adr/0007-exportar-importar-metadatos.md)).
- **Sin Qt:** `core/`, `storage/` e `indexer/` no importan `foto.ui` ni PySide6.

## Tests

- `pytest` para todo; los tests de `core/` y `storage/` no deben necesitar Qt ni
  pantalla.
- Usa `tmp_path` y fixtures con ficheros de imagen mínimos en lugar de imágenes
  reales grandes.
- La suite cubre hash e identidad, indexado incremental, borrados y `--prune`,
  recorrido parcial, metadatos, catálogo, sincronización config ↔ catálogo
  (altas, cambios, bajas, reactivaciones), bibliotecas ausentes, lock y CLI;
  la geometría y
  los nombres de la caché de miniaturas, así como la lógica de presentación de
  la UI (`tests/test_presentation.py`), se prueban sin Qt.
- Todo bug corregido lleva su test de regresión.
- **Gate rápido:** `QT_QPA_PLATFORM=offscreen uv run pytest -m "not ui"` ejecuta
  los 861 tests puros. Es el comando que se ejecuta en cada cambio; **no** se
  presenta como «suite completa».
- **UI habitual:**
  `QT_QPA_PLATFORM=offscreen uv run pytest -m "ui and not quarantine"` ejecuta
  458 tests. Los 1362 tests son la unión del gate rápido, esta selección y el
  job separado de la cuarentena.
- **Cuarentena temporal:** los 43 tests de `tests/test_ui_tags.py` están marcados
  `quarantine` a causa del `SIGSEGV` pendiente descrito en
  `prompts/segfault-tests-informe-preliminar.md`. Se mantienen en el
  repositorio, no son `skip`/`xfail` y se elevan al cerrar la Fase D. La
  cuarentena es visible: están aislados temporalmente, no eliminados ni
  omitidos.
- **Job separado con reintento:** los tests en cuarentena se ejecutan aparte,
  hasta 5 intentos, registrando el código de salida de cada uno. Un reintento
  verde no borra los volcados previos, y un código 139 es el fallo preexistente
  de la Fase D, no una regresión de la cuarentena. Resultado del job:

  ```sh
  ok=0
  for intento in 1 2 3 4 5; do
    QT_QPA_PLATFORM=offscreen PYTHONFAULTHANDLER=1 uv run pytest -q -m quarantine
    status=$?
    echo "intento $intento: exit=$status"
    if [ "$status" -eq 0 ]; then ok=1; break; fi
  done
  test "$ok" -eq 1
  ```

  `test "$ok" -eq 1` es el resultado del job: si los 5 intentos fallan, el job
  falla y se reporta `FALLA`, sin maquillarlo. El «job separado» es este par de
  comandos, ejecutable por CI o a mano; no hay scripts ni configuración de CI
  nuevos.
- `uv run pytest` sin filtros recoge los 1362 tests y puede terminar en 139
  mientras la Fase D no se arregle; por eso **no es el gate**.

## Flujo de trabajo

- Cambios pequeños y revisables. Nada de refactors masivos no pedidos.
- Cuando te pidan preparar una feature nueva, escribe primero el informe de
  investigación y planificación y después el prompt de ejecución autocontenido,
  siguiendo `prompts/_plantilla-investigacion-planificacion.md` y
  `prompts/_plantilla-ejecucion.md`. El informe no modifica código; el agente de
  programación ejecuta solo el prompt de ejecución, que lo cita por sección.
- Si implementas una funcionalidad del roadmap, marca su casilla en el
  `README.md` y ajusta la documentación afectada.
- No hagas `git commit`, `git push` ni cambios de configuración de git sin
  confirmación explícita.
- Mensajes de commit cortos, en imperativo y en español (p. ej.
  `añade indexado de carpetas`).
- Si una decisión de diseño no está clara, pregunta antes de asumirla.

## Datos y privacidad

- No incluyas fotos, rutas personales, bases de datos ni sidecars XMP en el
  repositorio. Añade los patrones necesarios a `.gitignore` cuando aparezcan.
- `.foto/` está ignorado: contiene catálogos y locks generados por el indexador.
- Credenciales de S3 vía variables de entorno o llavero del sistema, nunca en
  el repo ni en ficheros de configuración versionados.
- Los logs no deben volcar rutas completas de la biblioteca salvo en modo
  depuración explícito.
