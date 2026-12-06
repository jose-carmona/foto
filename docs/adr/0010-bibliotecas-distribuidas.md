# ADR 0010 — Bibliotecas distribuidas: una biblioteca por raíz declarada

- **Estado:** propuesta
- **Fecha:** 2026-11-17
- **Decide:** Jose
- **Ámbito:** el modelo de bibliotecas declaradas en configuración (config v3),
  su resolución, la sincronización config ↔ catálogo, el esquema v8 del
  catálogo, el indexado y el prune multi-biblioteca, la disponibilidad y la
  tolerancia en la UI, y la retirada del descriptor de biblioteca. Amplía y
  recorta [ADR 0001](0001-configuracion.md), revisa
  [ADR 0002](0002-indexado.md) y
  [ADR 0003](0003-consumo-del-indice-desde-el-visor.md) y revisa parcialmente
  [ADR 0008](0008-resolucion-de-ubicaciones.md);
  [ADR 0006](0006-etiquetas.md) y
  [ADR 0009](0009-indexado-apple-photos.md) quedan intactos en sus reglas y se
  apoyan en este modelo (el esquema de Apple pasó a v7 por orden de
  implementación). Quedan fuera la política de emplazamiento y el traslado
  entre bibliotecas (feature futura), el soporte de volúmenes remotos y el
  vídeo (Fase 6 del roadmap).

> Vocabulario: biblioteca / media library; véase [ADR 0000](0000-terminologia.md).

## Contexto

El modelo vigente declara la biblioteca **solo en el fichero de
configuración**: `[[media_library]]` en `version = 3`
([ADR 0001](0001-configuracion.md)), una entrada por biblioteca con `name`,
`path` y `tier`; los formatos antiguos (v1 y v2) se convierten al leer con un
aviso único. Toda la metainformación vive en `.foto/`
([ADR 0008](0008-resolucion-de-ubicaciones.md)).

El catálogo (esquema v7) ya admite **varias bibliotecas por ítem** —
deduplicación por hash SHA-256, una fila de aparición por biblioteca con
`rel_path` y estado `present`/`missing`/`deleted` — y cada aparición sabe de
qué biblioteca viene. El escaneo (`core/scanner.py`) y el indexador
(`core/indexing.py`) recorren solo las bibliotecas declaradas y disponibles, y
la UI construye las rutas absolutas desde la BD
(`load_from_catalog(catalog)`).

La decisión que este ADR registra y hace cumplir: **cada raíz declarada es
una biblioteca**. No hay «una biblioteca repartida en varias raíces»: cada
entrada `[[media_library]]` es una biblioteca con nombre, con su `tier` y con
su estado físico propio, tolerando que una no esté disponible en un momento
dado (USB desmontado) sin bloquear apertura, indexado ni UI.

Tres reglas del modelo, **tomadas como decisiones ya cerradas**:

1. **Declaración.** Las bibliotecas se declaran **solo en el fichero de
   configuración** — `[[media_library]]` en v3. Desaparece el parámetro de
   línea de comandos de biblioteca; la variable de entorno histórica
   desaparece como fuente y su tratamiento se remite al ADR 0008. No existe
   ninguna otra vía (CLI ni entorno) de declarar bibliotecas.
2. **Sincronización.** `foto-index` es el único componente que **lee esa
   declaración para indexar** (ver el carve-out del apartado 7 para los
   resolutores de metainformación y la UI). Al arrancar compara la config
   con el catálogo: registra las bibliotecas nuevas y **marca como
   eliminadas** — a la biblioteca y a sus filas — las que se hayan quitado
   de la config. No borra nada: la limpieza de filas es trabajo de
   `--prune`.
3. **Verdad.** Para la UI (y para export/import) la fuente de verdad es el
   catálogo: bibliotecas, ítems, rutas, etiquetas y contadores salen de la
   BD. La config solo interviene en la cadena de metainformación y en el
   diálogo de primera ejecución.

Más una garantía nueva y una base preparada:

- **Tolerancia:** una biblioteca ausente (USB desmontado) no bloquea la
  apertura, el indexado ni la UI; se avisa y sus ítems se degradan (no se
  borran, no se pierden metadatos). Una biblioteca ausente **nunca** se da
  de baja: la baja solo la provoca quitarla de la config.
- **Emplazamiento (base preparada, traslado diferido):** las bibliotecas
  declaran su `tier` (`fast`/`archive`) como base de una futura política de
  emplazamiento. **Esta feature no mueve ficheros**: toda herramienta de
  traslado entre bibliotecas queda fuera del ámbito y se estudiará en una
  feature futura.

El diseño produce **bibliotecas genéricas**: vídeo (Fase 6 del roadmap), una
biblioteca de Apple Photos y volúmenes remotos tipo S3 deben resolverse en el
futuro **añadiendo una biblioteca a la configuración, sin rediseñar nada**
(apartado 9).

## Decisión

### 1. Configuración: `version = 3` y `[[media_library]]`

```toml
version = 3

[[media_library]]
name = "ssd"                     # identificador estable, único
path = "~/Fotos/Principal"       # expansión como hoy (~ y relativa al config)
tier = "fast"                    # fast | archive

[[media_library]]
name = "usb"
path = "/Volumes/FotoVault"
tier = "archive"

[metadata]
# Único para todas las bibliotecas: un solo catálogo, una sola caché de
# miniaturas. Resuelto por la cadena del ADR 0008 (sin cambios).
```

Reglas cerradas:

- **Compatibilidad:** los ficheros v1 y v2 siguen leyéndose tal cual
  (conversión al leer, ADR 0001): v1 equivale a una única biblioteca de
  nombre `default` y `tier = "fast"`; v2 produce una biblioteca por
  elemento. Cero migración para el dueño; el aviso único se muestra una vez
  y el próximo guardado reescribe la declaración a v3.
- `[[media_library]]` solo es válido en `version = 3`; en un fichero antiguo
  es `ConfigError` con mensaje que sugiere subir la versión.
- **Un v3 sin `[[media_library]]` es válido** y significa «cero bibliotecas
  declaradas»: `foto-index` termina con error y mensaje que apunte a la
  lista; la UI **no** abre el diálogo de primera ejecución (no puede
  persistir la lista): muestra un error explícito que pida declarar las
  bibliotecas a mano en `config.toml`. El diálogo queda reservado a la
  primera ejecución sin config y a los ficheros antiguos, y siempre crea o
  completa ficheros v3.
- Nombres: no vacíos, únicos entre sí; `fast`/`archive` son los únicos
  `tier`; las rutas expandidas también deben ser únicas (dos nombres sobre
  el mismo directorio ensucian el diff de sincronización).
- `path` es una **ruta local estricta**: error explícito si el valor
  contiene `://`, con mensaje que indique que los volúmenes remotos no
  están soportados todavía (apartado 9). En memoria siempre `pathlib.Path`
  absoluta, con las reglas de expansión de siempre.
- `save_config` escribe siempre v3 y conserva el resto del fichero byte a
  byte (ADR 0001). Las bibliotecas se editan a mano.
- La regla Apple de metadatos externos se aplica **por biblioteca**
  (extensión del ADR 0009): el enunciado completo vive en el ADR 0008,
  junto a la cadena que valida.

### 2. Resolución: la config es la única fuente de bibliotecas

| Fuente | Con este ADR |
| --- | --- |
| Parámetro de línea de comandos de biblioteca | **desaparece** de los cuatro binarios (argparse lo rechaza) |
| La variable de entorno histórica de biblioteca | **desaparece como fuente**; su tratamiento (error explícito hoy, lectura heredada con aviso después) lo describe el [ADR 0008](0008-resolucion-de-ubicaciones.md) |
| `--metadata` / `FOTO_METADATA` / `[metadata].path` | [ADR 0008](0008-resolucion-de-ubicaciones.md): **sin cambios**, un solo directorio de metadatos para todas las bibliotecas |
| `--config` / `FOTO_CONFIG` | [ADR 0001](0001-configuracion.md): sin cambios |

En `storage/resolver.py`:

- `resolve_media_libraries()` → tupla de `MediaLibrary(name, path, tier)`
  **solo desde la config**. Sin parámetro de biblioteca ni entorno
  inyectable de rutas; la presencia de la variable heredada es un aviso
  explícito, jamás una fuente silenciosa.
- La cadena de metainformación (ADR 0008) queda intacta en niveles y sus
  reglas duras se aplican **por biblioteca**: la metainformación no puede
  caer dentro de una biblioteca `archive` ni de un paquete de Apple Photos.
  Los detalles de precedencia y de defaults viven en el ADR 0008; aquí solo
  queda la regla de ámbito: la resolución de rutas no inventa bibliotecas.
- `foto-export` no necesita guardia multi-biblioteca; `foto-import` sí: ver
  apartado 8.

### 3. Sincronización config ↔ catálogo al arrancar `foto-index`

`foto-index` es el único lector de la declaración para indexar. Al arrancar
— tras resolver la metainformación, abrir (y migrar si toca) el catálogo y
dentro del lock del indexador — compara las bibliotecas declaradas en la
config con la tabla `media_libraries` del catálogo. La identidad de una
biblioteca es su `name` (estable; `path` y `tier` pueden cambiar):

- **Alta** — nombre declarado que no está en el catálogo: se registra con
  estado `active` y se escanea en esa misma ejecución (si está disponible).
- **Cambio** — nombre declarado que ya está `active` con otro `path` o
  `tier`: se actualiza, con aviso en el resumen. Las filas siguen siendo
  válidas (`rel_path` + `media_library_id`); el escaneo reconciliará lo que
  haya en la ruta nueva.
- **Baja** — nombre del catálogo `active` que ya no está en la config: la
  biblioteca pasa a `deleted` (con `deleted_at`) y **sus filas se marcan
  `deleted`**. No se borra nada: ni filas ni ficheros. La limpieza de filas
  es de `--prune` (apartado 5). Quitar una biblioteca de la config **jamás
  borra ficheros** (regla 1 del AGENT.md).
- **Reactivación** — nombre declarado que está `deleted`: vuelve a `active`
  con aviso. No restaura filas por sí sola: las restaura el escaneo de esa
  biblioteca (ficheros vistos → `present`). Si `--prune` ya las había
  limpiado, el escaneo las repuebla: el catálogo es derivable.
- **Renombrar** es baja + alta del mismo diff, sin caso especial; el
  escaneo repuebla por hash (deduplicación natural).

Propiedades: idempotente (dos ejecuciones seguidas con la misma config no
cambian nada), determinista y reportada — `--dry-run` calcula el diff sin
escribir; `--json` lleva un bloque `media_libraries` con `added`, `removed`,
`reactivated`, `path_changed`, `scanned` y `unavailable`.

Casos límite con tests obligatorios:

- Catálogo anterior (sin bibliotecas) + config que declara **una**:
  la migración asigna todas las filas heredadas a esa biblioteca **con su
  nombre real** (no se inventa `default`).
- Catálogo anterior + config que declara **varias**: error explícito
  pidiendo ejecutar primero con la biblioteca original declarada sola,
  porque las filas heredadas no saben a qué raíz pertenecen.
- Una biblioteca ausente **nunca** pasa a `deleted` por estar desconectada:
  la baja solo la provoca la config. Ausencia = aviso y degradación
  (apartado 6).

### 4. Catálogo: esquema v8

- **La tabla de raíces pasa a llamarse `media_libraries`** y la columna de
  aparición, `files.media_library_id`; el índice se recrea como
  `files_media_library_idx` (SQLite no tiene `ALTER INDEX RENAME`). La
  clave primaria de `files` sigue siendo compuesta:
  **`(media_library_id, rel_path)`**.
- Tabla `media_libraries`: `id`, `name` único, `path`, `tier`,
  `state` ∈ `active|deleted`, `created_at`, `deleted_at`,
  `last_scanned_at`. `name` es la identidad estable (`path` y `tier`
  pueden cambiar); `state` solo pasa a `deleted` cuando la config deja de
  declarar la biblioteca — nunca por estar el volumen desmontado. No hace
  falta `deleted_at` por fila: la ventana de poda usa el `deleted_at` de la
  biblioteca.
- **Migración v7 → v8, in situ y en una sola transacción**: `ALTER TABLE
  locations RENAME TO media_libraries`, `ALTER TABLE files RENAME COLUMN
  location_id TO media_library_id` y recreación del índice. Sin
  reconstrucción del catálogo: los recuentos, las marcas de tiempo y las
  etiquetas sobreviven tal cual, y `PRAGMA foreign_key_check` no devuelve
  filas tras migrar. La migración a v6 histórica (la que renombró la tabla
  per-ítem) no se toca.
- **Numeración: `SCHEMA_VERSION = 8`.** El
  [ADR 0009](0009-indexado-apple-photos.md) lleva el v7 (columna
  `photos.apple_uuid`); el [ADR 0002](0002-indexado.md) tomará el siguiente
  (ver el plan por ADR, § 8).
- Biblioteca canónica por ítem: **el `tier` es el criterio primario**
  (`fast` gana a `archive`) y el menor `rel_path` solo desempata dentro del
  mismo tier. Si un ítem está en los dos discos, la UI lee del SSD. Con la
  biblioteca canónica ausente (apartado 6), la UI sirve el ítem desde una
  copia en una biblioteca disponible si la hay; solo se degrada a
  *placeholder* quien no tenga ninguna.
- El escáner registra `(media_library_id, rel_path)`; el estado `present`
  es por biblioteca, no global. La tabla de ítems no cambia de clave;
  `--prune` sigue limpiando ítems huérfanos (cero filas en `files`) como
  hoy; su diseño vive en el ADR 0002.
- **El descriptor de biblioteca ya no existe** (decisión histórica de este
  ADR): no se crea, no se lee, no se valida, y la tabla `media_libraries`
  del catálogo es la única referencia de bibliotecas; la coherencia del
  sistema es «config ↔ catálogo», responsabilidad de la sincronización del
  apartado 3. Consecuencias cerradas:
  - **Bootstrap sin descriptor:** los binarios crean/abren directamente el
    catálogo en el directorio de metainformación resuelto, con la creación
    atómica del directorio y el lock de escritor único como salvaguarda.
  - **El `id` (uuid) se eliminó:** nada lo consume; si una feature futura
    necesita identidad estable, la reintroducirá con su propio diseño.
  - **Guard de biblioteca preparada:** la UI se apoya en la existencia del
    catálogo (y su esquema vigente): «No hay catálogo. Ejecuta
    foto-index».
  - **Descriptores existentes:** los ya presentes en `.foto/` se ignoran
    (huérfanos); no se borran automáticamente.
  - **Coherencia perdida, riesgo aceptado:** sin `root`, dos bibliotecas
    apuntando a la misma metainformación por error dejan de detectarse como
    error duro al abrir. La sincronización del apartado 3 hace visible la
    divergencia (altas y bajas masivas en el resumen/`--json`); se
    documenta como riesgo abierto.

### 5. Indexado y `--prune` multi-biblioteca

- `foto-index` recorre **solo las bibliotecas declaradas y disponibles** y
  actualiza únicamente las filas de esas bibliotecas. Una biblioteca
  declarada ausente: aviso por stderr/`--json` y salida 0 (no es error); el
  epílogo lo documenta.
- **Regla de seguridad (no negociable):** `--prune` solo borra filas del
  catálogo —**nunca ficheros**— y solo de (a) bibliotecas verificadas
  presentes en esa ejecución y (b) bibliotecas `deleted` (dadas de baja por
  la config, apartado 3). Nunca toca filas de bibliotecas declaradas pero
  no escaneadas por estar ausentes.
- Las filas `deleted` usan la **misma ventana de gracia `--prune-after`**
  que las `missing`, para que una edición desafortunada de la config sea
  reversible sin rescan.

### 6. Disponibilidad y tolerancia

Estados por biblioteca, evaluados con una **función pura e inyectable
compartida en `storage/`** (sin Qt) que usan `foto-index` antes de escanear
y la UI al cargar; no en cada acceso a fichero:

- `available` — la raíz existe y es directorio.
- `unavailable` — no existe (USB desmontado): aviso y degradación.

Solo hay dos estados: no existe marcador de volumen y tampoco existe el
estado `mismatch`. Se mantiene la regla 1 del AGENT.md (ninguna escritura
fuera de `.foto/`) intacta. Consecuencia aceptada y documentada: si se
monta **otro** volumen en el mismo punto de montaje, el escaneo se comporta
con normalidad — muchas filas pasan a `missing` y muchas apariciones nuevas
dan de alta — y, transcurrida la ventana `--prune-after`, `--prune` limpia
las filas ausentes y borra en cascada los ítems huérfanos con sus etiquetas
(datos no derivables, ADR 0006); solo una copia previa de `foto-export`
permite recuperarlas. Riesgo aceptado, sin salvaguardia adicional: la
ventana `--prune-after` es la única mitigación.

Comportamiento tolerante:

- **Catálogo/lock:** si la metainformación no está disponible, error duro
  (es la fuente de verdad única de todas las bibliotecas; sin ella no hay
  sesión). Cualquier otra biblioteca ausente no bloquea.
- **UI:** banner de estado («Biblioteca «usb» no disponible:
  /Volumes/FotoVault. 1 234 medios no visibles») y los ítems de esa
  biblioteca como *placeholders* fantasma con fecha y etiquetas del
  catálogo; miniatura desde caché si existe. Favoritar/etiquetar sigue
  funcionando (todo es metadatos, ADR 0006). Las acciones que exigen el
  fichero (ampliar, ver a tamaño real) se desactivan con mensaje claro.
  El refresco de disponibilidad es **por acción manual** (reabrir o
  recargar); sin watcher en `/Volumes`.
- **CLIs export/import:** operan sobre el catálogo; las bibliotecas
  ausentes se informan, no detienen.

### 7. UI: el catálogo es la fuente de verdad

- La UI **no resuelve bibliotecas ni las lista**: abre el catálogo por la
  cadena de metainformación y de la BD salen las bibliotecas (nombre,
  tier, ruta, estado, nº de ítems), los ítems, las **rutas absolutas**
  (join `files.media_library_id` → `media_libraries.path`) y las etiquetas.
- **Carve-out de la regla 2 del modelo** (quién lee la declaración): solo
  `foto-index` la lee para indexar; los resolutores de metainformación la
  consultan para sus reglas (ver el ADR 0008); la UI solo pregunta si hay
  declaración o no (diálogo de primera ejecución) y jamás la lista ni la
  resuelve. Sin este carve-out ni el diálogo ni el default serían
  implementables.
- La config solo interviene en la UI en la cadena de metainformación y en
  el diálogo de primera ejecución; la UI nunca escribe
  `[[media_library]]` (el diálogo persiste v3 con una única entrada
  `default`, ADR 0001). Con una config v3 sin bibliotecas no hay diálogo:
  error explícito que pida editar la lista a mano (apartado 1).
- Ítems de bibliotecas `deleted`: no se muestran (pendientes de
  `--prune`); re-declarar la biblioteca y escanear los recupera. Una
  biblioteca reactivada cuyo escaneo aún no ha corrido se muestra vacía
  (sus filas siguen `deleted` hasta que el escaneo las repuebla).
- **Panel de bibliotecas** con estado (nombre, tier, ruta, estado, nº de
  ítems), accesible desde el banner y con el comando `:libraries`
  («bibliotecas de medios disponibles»).
- Los *placeholders* fantasma solo existen en la vista: el catálogo no
  cambia (nada de marcar «ausente» permanentemente por una desmontada).

### 8. `foto-import`: exige catálogo existente

`foto-import` **no crea nada**: si no hay catálogo en el directorio de
metainformación resuelto, termina con error (código 2) pidiendo ejecutar
`foto-index` primero. Con catálogo, el merge aditivo idempotente no cambia
(ADR 0007). `foto-export` no tiene guardia nueva: solo lee el catálogo por
la cadena de metainformación.

### 9. Horizonte: bibliotecas genéricas (sin rediseño futuro)

Lo que **esta** feature exige — no implementa — para que cada escenario
futuro se resuelva añadiendo (o declarando) una biblioteca en la config:

1. **Vídeo:** las bibliotecas no asumen «fotos» — nada de extensiones,
   filtros de imagen ni conceptos de foto acoplados a la configuración o al
   esquema. La clasificación por tipo de medio es asunto del escaneo y del
   catálogo: la Fase 6 del roadmap («Vídeo en la biblioteca») la lleva.
2. **Apple Photos como biblioteca:** la política de escaneo del ADR 0009
   (solo `originals/`) se aplica **por biblioteca**; la validación de
   paquete de los CLIs pasa de global a por biblioteca. Detección
   **automática por sufijo** (`is_apple_photos_library`), sin campo `kind`
   en la configuración. La metainformación externa del paquete queda
   garantizada por las reglas del ADR 0008.
3. **Volúmenes remotos (S3 u otro):** la comprobación de disponibilidad se
   encapsula tras una abstracción por biblioteca (en el futuro, «disponible»
   será «el backend responde»); no se añaden operaciones que solo tengan
   sentido en disco local; la caché de miniaturas se mantiene como pieza
   independiente del volumen donde vivan los ítems. El campo `path` queda
   como ruta local; el soporte de esquemas (`s3://…`) se reserva para el
   futuro (error explícito si aparece hoy).

### 10. Fuera del ámbito de esta decisión

- Sincronización automática en segundo plano entre discos.
- Trasladar ficheros entre bibliotecas (política de emplazamiento,
  traslado seguro, `foto-rebalance`): diferido a una feature futura; esta
  feature solo prepara la base (`tier`).
- Soporte real de volúmenes remotos y de vídeo (Fase 6 del roadmap).
- Borrar ficheros al quitar una biblioteca de la config: nunca.
- Flags de simulación de disponibilidad; los tests usan configs de fixture
  con rutas inexistentes.
- Dependencias nuevas de runtime.

## Reglas de implementación

- La precedencia y las reglas de default viven en **un solo sitio**:
  `storage/resolver.py`. Ningún módulo lee la variable de entorno histórica
  de biblioteca, `FOTO_METADATA` ni el `config.toml` por su cuenta (ver el
  ADR 0008 para la lectura heredada con aviso).
- Sin Qt en la resolución, la sincronización, la evaluación de
  disponibilidad ni el catálogo; la UI solo muestra resultados.
- `pathlib` siempre; en memoria solo rutas absolutas; nada de concatenar
  strings para construir rutas.
- Escrituras atómicas y lock de escritor único como hasta ahora; la
  sincronización corre **dentro del lock** del indexador, antes de
  escanear.
- Errores explícitos (`ConfigError`, `LibraryError`), nunca silencio:
  variable heredada con aviso, sintaxis antigua fuera de su versión,
  metainformación ambigua o en biblioteca `archive`/paquete Apple, catálogo
  antiguo con config multi-biblioteca, config v3 sin bibliotecas al abrir
  la UI (sin diálogo: la lista se edita a mano).
- `--help` de los cuatro binarios documenta la cadena vigente; los epílogos
  no enseñan el parámetro de biblioteca retirado.
- Tests: migración v7→v8 (recuentos y `foreign_key_check`), migración a v6
  (nombre real y caso multi), sincronización
  (alta/cambio/baja/reactivación/renombrado, idempotencia, `--dry-run`,
  `--json`), prune adversarial, disponibilidad, desempate canónico por
  tier, UI con rutas desde la BD, y el test de regresión terminológico.

## Consecuencias

**Positivas**

- Bibliotecas repartidas entre discos con avisos explícitos y sin pérdida
  de metadatos cuando el USB no está.
- Una sola fuente de bibliotecas (la config) y una sola verdad (el
  catálogo); se elimina el descriptor y su segundo fichero de verdad.
- Los ficheros de config antiguos siguen funcionando sin migración para el
  dueño (conversión al leer).
- Base preparada para vídeo, Apple Photos y S3 sin rediseño.

**Negativas**

- El parámetro de biblioteca y la variable de entorno histórica dejan de
  ser fuentes: rompe scripts y cron existentes (aviso explícito con la vía
  nueva, pero rotura al fin).
- El catálogo migra a v8 (renombre de tabla y de columna: trabajo de
  migración real, in situ).
- Sin `root`, se pierde la detección dura de «esta metainformación
  pertenece a esta biblioteca»; mitigada (no eliminada) por la visibilidad
  de la sincronización.
- Quitar una biblioteca de la config marca sus filas `deleted`; si el dueño
  pasa del `--prune-after` sin darse cuenta, el prune limpia las filas
  (recuperables con rescan; los ficheros jamás se borran).

**Riesgos abiertos**

- Volumen distinto montado en el mismo punto: riesgo aceptado y documentado
  (apartado 6); la única mitigación es la ventana `--prune-after`.
- Config editada a mano: la validación de v3 cubre los errores sintácticos,
  pero una ruta mal escrita solo se manifiesta como biblioteca ausente
  (aviso, degradación) — comportamiento correcto por diseño.
- La regla Apple por biblioteca exige que la validación de paquetes de los
  CLIs corra por biblioteca; los detalles viven en el ADR 0008 y en el
  ADR 0009.

## Alternativas descartadas

**Situación anterior (registro fechado: 2026-12-05).** Hasta esta fecha el
modelo era «una biblioteca repartida en varias ubicaciones»: la declaración
v2 usaba `[[library.locations]]` (una lista de raíces bajo una sola
biblioteca), el catálogo (esquemas v6 y v7) guardaba las raíces en la tabla
`locations` con la columna `files.location_id` y el índice
`files_location_idx`, el resumen del indexador usaba los contadores de la
familia «ubicación» (`locations_total`, `pruned_locations`, …), la UI
presentaba un «Panel de ubicaciones» abierto con `:locations`, y el título
de este ADR nombraba el modelo antiguo y describía la declaración en v2 y
la retirada del descriptor de biblioteca. Se abandona
porque el nombre nombra mal la realidad (cada raíz es una unidad autónoma
con su estado físico propio) y porque la terminología canónica de
[ADR 0000](0000-terminologia.md) fija «biblioteca / media library» como
nombre del concepto: cada raíz declarada es una biblioteca. La migración es
un paso más del historial del esquema (v8), in situ y conservando datos.

| Alternativa | Motivo |
| --- | --- |
| Tabla nueva `volumes` en lugar de renombrar la tabla per-ítem a `files` | Deja el nombre de la tabla per-ítem mal usado para siempre; el renombre es lo que la tabla contiene (apariciones de fichero). |
| Mantener el descriptor de biblioteca con `root` solo para biblioteca única | Doble criterio de coherencia según el caso y un segundo fichero con verdad sobre la biblioteca; el catálogo ya la tiene toda. |
| Trasladar el `id` del descriptor al catálogo | Nada lo consume fuera de los tests; reintroducir identidad estable es trivial si una feature futura la necesita. |
| Componer la columna de Apple dentro de este paso de migración | Acopla dos features con ritmos de implementación distintos; el número es barato, la coordinación no. Renumeración por orden de ejecución: v7 en Apple, v8 aquí. |
| Marcador de volumen en `.foto/` + estado `mismatch` | Exigía escribir fuera de `.foto/` (contra la regla 1 del AGENT.md), bucle huevo-gallina en bibliotecas nuevas/migradas y un uuid sin sitio donde vivir. Descartado: solo `available`/`unavailable`. |
| Metainformación en biblioteca `archive` con solo aviso | Anula la garantía «el catálogo siempre disponible» (el USB desmontado dejaría el sistema sin sesión). Error duro, como la regla Apple. |
| Declarar la biblioteca por CLI/entorno (`--library`, variables) | Segunda vía de verdad que el diff de sincronización no puede reconciliar con fiabilidad; la config es la única fuente. La variable histórica se lee con aviso como valor heredado (ADR 0008). |
| `foto-import` crea el catálogo si falta | El bootstrap del catálogo es trabajo del indexador (sincronización inicial); crearlo desde import duplicaría el arranque y ocultaría errores de config. |
| Watcher en `/Volumes` para refrescar disponibilidad | Fuera del objetivo de esta feature; la acción manual basta. |
| Una sola biblioteca con `[[library.locations]]` (la situación anterior) | Registrada arriba con fecha: el modelo nombraba «ubicaciones» a las raíces y lo abandonó la terminología canónica de ADR-0000. |
| `path` con esquema (`s3://…`) desde la configuración | El backend remoto es una feature propia; validar `://` como error da mensajes claros hoy. |
| Ignorar la variable de entorno heredada en silencio | Ocultaría una fuente de configuración que ya no existe: rompería scripts sin explicación. Se lee con aviso (ADR 0008). |

## Pendiente

El plan por ADR ([prompts/media-library-terminologia-por-adr.md](../../prompts/media-library-terminologia-por-adr.md),
§ 8) recoge el orden de ejecución y el reparto por fases del resto de
trabajo pendiente: resolución de rutas (ADR 0008), tabla de ítems y
escáner (ADR 0002), etiquetas (ADR 0006), export/import (ADR 0007), carga
progresiva (ADR 0011) y soporte de vídeo (Fase 6 del roadmap). La política
de emplazamiento y el traslado seguro (`foto-rebalance`) siguen siendo una
feature futura.
