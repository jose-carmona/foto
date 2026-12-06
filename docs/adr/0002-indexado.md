# ADR 0002 — Indexado de la biblioteca

- **Estado:** aceptada
- **Fecha:** 2026-10-30
- **Decide:** Jose
- **Ámbito:** identidad, catálogo e indexado incremental de los originales.
  Quedan fuera las miniaturas, la lectura/escritura de XMP, los tags, las caras
  y la IA. La integración con el visor queda regulada por `ADR 0003`.

> Vocabulario: biblioteca / media library (directorio de fotos y vídeos a
> indexar); véase [ADR 0000](0000-terminologia.md), del que toma los nombres de
> tablas, columnas e identificadores vigentes.

## Contexto

El MVP necesita saber qué fotos hay en una biblioteca, cuáles son la misma foto
aunque estén en rutas distintas y qué metadatos intrínsecos tienen. El
visualizador actual recorre la carpeta y genera miniaturas con Qt, pero no tiene
un índice estable ni incremental. Este ADR fija el proceso que llena
`<biblioteca>/.foto/catalog.sqlite` sin acoplarse a Qt.

> **Nota de revisión 2026-11-12:** las columnas `place_*` ya no las llena
> solo la fase `geocode` del indexador: `foto-import` también las rellena con
> el paquete de lugares exportado, siempre aditivamente (solo estados
> `pending`/`none`, y `error` con `--force`; jamás un `ok`), según el
> [`ADR 0007`](0007-exportar-importar-metadatos.md). Por escribir en
> `media` es escritor único y firma `index.lock` como `foto-index`. El resto
> de la decisión no cambia.
>
> **Nota de revisión 2026-11-10:** las tablas de tags han llegado con
> [`ADR 0006`](0006-etiquetas.md) (`tags` + `media_tags`) ligadas
> por `media_hash`, tal como se anticipaba en las notas de implementación y en
> «Evolución futura». A diferencia de lo previsto en § 10, **XMP ya no es la
> fuente de verdad de los datos de usuario**: el catálogo lo es de las
> etiquetas y los favoritos, y la exportación a XMP queda como futurible.
>
> **Nota 2026-11-09:** el indexador es ahora un **pipeline de fases** (`scan`,
> `geocode`) con una tabla nueva `run_phases` en el historial y metadatos de
> lugar (`place_status` y jerarquía país/región/ciudad con caché por celda) en
> el esquema. Las decisiones completas
> están en [`ADR 0005`](0005-fases-y-geocodificacion.md), que amplía sin
> reemplazar este ADR: el recorrido, la reconciliación y `--prune` siguen
> siendo tal como se describen aquí, ahora como fase `scan`.

Restricciones ya fijadas en `AGENT.md` y en el prompt de esta entrega:

- Los originales **no se modifican, mueven ni borran**. El indexador solo escribe
  dentro de `<biblioteca>/.foto/`.
- `core/` y `storage/` no importan Qt. El indexador debe funcionar desde bash,
  cron o un `systemd` oneshot, sin pantalla ni interacción.
- Sin dependencias nuevas de runtime: `hashlib`, `sqlite3`, `subprocess`,
  `json`, `logging`, `pathlib`, `dataclasses` y `fcntl` bastan.
- El catálogo es un **índice reconstruible**. Si se borra, otra pasada lo
  regenera desde disco.
- La declaración de bibliotecas y la metainformación siguen el ADR 0001 y
  [`ADR 0008`](0008-resolucion-de-ubicaciones.md).
- Linux (Omarchy) y macOS son objetivos de primera clase.

## Decisión

### 1. Una foto es su contenido

La clave primaria de la tabla de ítems (`media`, desde el esquema v9) es el
hash SHA-256 de los bytes del original, con el formato:

```
sha256:<64 dígitos hexadecimales en minúsculas>
```

Se calcula con `hashlib.sha256` en streaming, por bloques de 1 MiB. El hash no
depende del nombre, la ruta, la fecha del sistema de ficheros ni los metadatos.
Dos ficheros con los mismos bytes son **una foto con dos ubicaciones**; dos
ficheros visualmente parecidos pero con bytes distintos son fotos distintas.

El prefijo `sha256:` permite cambiar de algoritmo en el futuro sin ambigüedad.
Ese cambio no se implementa ahora.

Para evitar insertar un hash de contenido inestable, cada fichero se firma antes
y después de leerlo. Si la firma cambia durante la lectura, se reintenta una vez;
si vuelve a cambiar, se registra un error y se deja para la siguiente pasada.

### 2. Tabla de ítems y tabla de apariciones

El modelo separa la identidad del contenido de sus apariciones en disco:

- `media` (desde el esquema v9): una fila por hash. Contiene los metadatos
  intrínsecos normalizados y el estado de extracción.
- `files`: una fila por ruta relativa. Contiene la firma de `stat`, el estado
  `present`/`missing` y las fechas de seguimiento.
- `scan_runs`: historial de pasadas, con contadores y estado.

**Nota de nombre:** este ADR llamó `locations` a la tabla de apariciones; esa
tabla es la que desde el esquema v6 se llama `files` (cadena de migraciones en
[ADR-0000 § 5](0000-terminologia.md)). No confundirla con la tabla de raíces
declaradas, que desde el esquema v8 se llama `media_libraries`
([ADR 0010](0010-bibliotecas-distribuidas.md)).

Las rutas se guardan **relativas a la biblioteca a la que pertenece la
aparición** (`files.media_library_id` + `rel_path`, ADR 0010), en formato
POSIX, sin `./` ni `..`. Mover la biblioteca o el disco no invalida el
catálogo. `.foto/` se ignora siempre durante el
recorrido y no se indexan symlinks de ficheros ni de directorios.

### 3. Esquema SQLite

El esquema vigente es el resultado de la cadena de migraciones de
[ADR-0000 § 5](0000-terminologia.md) (v1 → v10, un paso por ADR que toca el
esquema). Con los nombres vigentes, el modelo es:

```sql
CREATE TABLE media (
    hash                TEXT PRIMARY KEY,   -- 'sha256:<64 hex>'
    -- metadatos intrínsecos normalizados, estado de extracción,
    -- columnas de lugar (place_*, ADR 0005) y apple_uuid (ADR 0009)
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL
);

CREATE TABLE files (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    media_library_id    INTEGER NOT NULL REFERENCES media_libraries(id),  -- v8, ADR 0010
    rel_path            TEXT NOT NULL,      -- ruta relativa a la biblioteca
    media_hash          TEXT NOT NULL REFERENCES media(hash) ON DELETE RESTRICT,
    size                INTEGER NOT NULL,
    mtime_ns            INTEGER NOT NULL,
    inode               INTEGER,
    device              INTEGER,
    status              TEXT NOT NULL DEFAULT 'present'
                        CHECK (status IN ('present', 'missing')),
    first_seen_at       TEXT NOT NULL,
    last_indexed_at     TEXT NOT NULL,
    missing_since       TEXT
);

CREATE TABLE scan_runs (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at     TEXT NOT NULL,
    finished_at    TEXT,
    mode           TEXT NOT NULL,           -- 'incremental' | 'full'
    status         TEXT NOT NULL,           -- 'running' | 'ok' | 'partial'
                                            -- | 'interrupted' | 'error'
    scanned        INTEGER NOT NULL DEFAULT 0,
    unchanged      INTEGER NOT NULL DEFAULT 0,
    added          INTEGER NOT NULL DEFAULT 0,
    modified       INTEGER NOT NULL DEFAULT 0,
    missing        INTEGER NOT NULL DEFAULT 0,
    errors         INTEGER NOT NULL DEFAULT 0,
    hashed_bytes   INTEGER NOT NULL DEFAULT 0
);
```

(Abreviado: el DDL completo y las migraciones por paso viven en
`src/foto/storage/catalog.py`.)

Notas de implementación:

- `media.hash` es una PK `TEXT` de ~71 bytes; SQLite la maneja sin problema y
  evita una indirección con un `id` entero.
- `files.media_hash` es la relación N:1 con `ON DELETE RESTRICT`. Un ítem sin
  apariciones solo desaparece con `--prune`.
- `metadata_status='pending'` se reintenta en pasadas posteriores si hay
  extractor. `error` solo se reintenta con `--full`, para no repetir fallos
  permanentes en cada ejecución.
- `missing_since` se escribe solo la primera vez que se detecta la ausencia. Si
  el fichero vuelve, se limpia y la aparición vuelve a `present`.
- `last_indexed_at` no se actualiza en las apariciones sin cambios; el
  `scan_runs`
  ya registra cuándo se hizo la pasada.
- No se guarda el JSON crudo de `exiftool`.
- Las tablas de tags, caras y embeddings se añadirían después con `media_hash`
  como clave foránea. *(Las de tags llegaron con
  [`ADR 0006`](0006-etiquetas.md); caras y embeddings siguen pendientes.)*

### 4. Indexado incremental por firma de `stat`

Cada imagen se identifica baratamente con:

```
(size, mtime_ns, st_ino, st_dev)
```

En cada pasada:

1. **Ruta nueva**: se hashea; si el hash ya existe se inserta solo la aparición,
   y si no existe se inserta el ítem con metadatos `pending`.
2. **Ruta conocida con firma idéntica y `present`**: no se abre el fichero, no
   se hashea y no se extraen metadatos. Cuenta como `unchanged`.
3. **Ruta conocida con firma idéntica y `missing`**: la foto reaparece; se marca
   `present`, se limpia `missing_since` y se actualiza `last_indexed_at` sin
   hashear.
4. **Ruta conocida con firma distinta**: se recalcula el hash. Si no cambió
   (por ejemplo, un `touch`), solo se actualiza la firma. Si cambió, la aparición
   se mueve al nuevo hash y, si ese hash no existía, se extraen sus metadatos. El
   ítem antiguo puede quedar sin apariciones hasta un `--prune`.
5. **Error de lectura o de hash**: se cuenta como error, se añade la ruta a
   `seen` si el `stat` funcionó y se continúa. No se marca `missing`.

En una biblioteca estable, una pasada incremental hace un `stat` por fichero y no
lee ni un byte de imagen. El hash solo se calcula para altas y cambios.

Las rutas vistas se acumulan en una tabla temporal `seen(rel_path TEXT PRIMARY
KEY)` y se insertan por lotes (250 por defecto), con `temp_store=MEMORY`. Así no
se mantiene la lista completa en memoria ni se deja una transacción abierta
durante todo el recorrido.

### 5. Borrados lógicos y reconciliación

Al terminar un recorrido **completo**, una sola sentencia marca las ausencias
(con la reconciliación por biblioteca del ADR 0010):

```sql
UPDATE files
SET status = 'missing',
    missing_since = :now
WHERE status = 'present'
  AND rel_path NOT IN (SELECT rel_path FROM seen);
```

Los borrados son lógicos: ninguna fila se elimina por defecto y ningún original
se toca. Si la raíz no existe, no se pudo listar un directorio o falló la
clasificación de una entrada, el recorrido es **parcial** y no se marca ninguna
ausencia. Es preferible conservar apariciones obsoletas a confundir un disco
desmontado o una carpeta sin permisos con fotos borradas.

`--prune` elimina apariciones `missing` cuyo `missing_since` sea anterior a
`--prune-after` días (30 por defecto) y, después, ítems sin ninguna aparición.
`--prune-after 0` permite limpiar de inmediato. Solo borra filas del catálogo.

### 6. Modos de ejecución

- **Incremental (por defecto):** firma de `stat`, hash solo si hace falta,
  extracción de metadatos pendientes y reconciliación de ausencias.
- **`--full`:** ignora las firmas, rehashea todo y reextrae metadatos de todos
  los ítems. Sirve para verificar integridad o detectar cambios que conservaron
  tamaño y `mtime`. No borra ni modifica originales.
- **`--dry-run`:** usa una copia en memoria del catálogo (o una base vacía con el
  mismo esquema), no crea `.foto/`, no escribe el catálogo y no adquiere el lock.
  Informa de lo que haría.

El resumen incluye, además de los contadores de reconciliación, cuántos ficheros
se han hasheado (`hashed_files`) y cuántos ítems han recibido metadatos en la
pasada (`metadata_extracted`). Así `--full` se distingue de una pasada
incremental aunque el contenido no haya cambiado (`unchanged`).

### 7. Metadatos y `exiftool`

Los metadatos de esta fase salen **de la propia imagen** (EXIF y metadatos
incrustados, incluido XMP embebido si `exiftool` lo devuelve). Se normalizan a un
modelo `PhotoMetadata` con: fecha de captura ISO 8601, fabricante, modelo,
objetivo, ISO, apertura, tiempo de exposición, distancia focal, latitud y
longitud con signo, orientación, ancho, alto, tipo y extensión. Un campo ausente
se guarda como `NULL`, nunca como cadena vacía inventada.

`exiftool` es opcional:

- Se busca una vez por ejecución con `shutil.which`.
- Se invoca sin shell, con lista de argumentos, `-json`, `-n`, modo silencioso y
  lotes de 100 rutas para no superar `ARG_MAX`.
- Solo lectura: nunca se le pasan opciones de escritura.
- Si no está, el indexado de hashes y apariciones termina correctamente y los
  ítems quedan con `metadata_status='pending'`.
- Si falla un fichero, se guarda `error` con un mensaje sin rutas absolutas y el
  resto del lote continúa.
- Los `pending` se reintentan en la siguiente pasada si aparece el extractor, sin
  rehashear nada. Los `error` requieren `--full`.

Los metadatos intrínsecos son función del contenido, así que se extraen una sola
vez por hash aunque haya varias apariciones.

### 8. Concurrencia e integridad

- SQLite en **WAL** para que un futuro lector (el visor) no se bloquee con el
  indexador. En `--dry-run` se usa `:memory:` y no se activa WAL.
- `PRAGMA foreign_keys = ON`, `PRAGMA busy_timeout = 5000` y
  `PRAGMA temp_store = MEMORY`.
- Un único escritor: `fcntl.flock` exclusivo y no bloqueante sobre
  `.foto/index.lock`. El descriptor se mantiene abierto durante todo el proceso.
  Si el lock está ocupado, se sale con código 3.
- Transacciones por lotes, no una transacción abierta durante todo el recorrido.
- `PRAGMA user_version` es la versión del esquema. Si el catálogo es de una
  versión más nueva, se aborta con un mensaje claro. Las migraciones son
  idempotentes y se aplican al abrir (cadena de
  [ADR-0000 § 5](0000-terminologia.md)).
- Al arrancar, cualquier `scan_runs` que quedó en `running` por un cierre
  abrupto se marca `interrupted`. Cada pasada crea su propio registro.
- Con `SIGINT`, el run se cierra como `interrupted`, el catálogo queda
  consistente y el lock se libera. La siguiente pasada continúa.
- Los errores de un fichero no abortan la pasada; los de configuración, esquema o
  raíz sí.

### 9. CLI y ejecución desatendida

`foto-index` es un proceso de una sola pasada, sin daemon ni bucle de espera.
Opciones: `--metadata`, `--config`, `--full`, `--prune`, `--prune-after`,
`--dry-run`, `--json`, `--quiet`, `--verbose` y `--help`.

Las bibliotecas se declaran en `[[media_library]]` de `config.toml`
(ADR 0001) y, como fuente adicional, en `FOTO_MEDIA_LIBRARY`, que declara una
biblioteca que se añade a las declaradas (`FOTO_LIBRARY` se lee como valor
heredado con aviso); no existe `--library`
([`ADR 0008`](0008-resolucion-de-ubicaciones.md)). Para el fichero de
configuración: `--config` → `FOTO_CONFIG` → `platformdirs`.

Códigos de salida:

| Código | Significado |
| --- | --- |
| `0` | Éxito, con o sin cambios. |
| `1` | Error no fatal, recorrido parcial o errores de ficheros. |
| `2` | Configuración inválida, biblioteca inexistente o esquema incompatible. |
| `3` | Otro indexador mantiene el lock. |
| `130` | Interrumpido con `SIGINT`. |

El resumen incluye escaneados, sin cambios, nuevas, modificadas, ausentes, ítems,
apariciones, duplicados, bytes hasheados, errores, pendientes de metadatos
y duración. Los logs van a stderr; el JSON, a stdout. Las rutas de los logs son
relativas salvo en `--verbose`.

Bash:

```sh
uv run foto-index --metadata ~/Fotos.foto
```

Cron:

```cron
0 3 * * * cd /ruta/al/repo && .venv/bin/foto-index --quiet >> "$HOME/.local/state/foto-index.log" 2>&1
```

`systemd` de usuario, `~/.config/systemd/user/foto-index.service`:

```ini
[Unit]
Description=Indexa la biblioteca con foto-index
After=local-fs.target

[Service]
Type=oneshot
ExecStart=%h/wrk/foto/.venv/bin/foto-index --quiet
```

`~/.config/systemd/user/foto-index.timer`:

```ini
[Unit]
Description=Indexa la biblioteca cada noche

[Timer]
OnCalendar=daily
Persistent=true

[Install]
WantedBy=timers.target
```

```sh
systemctl --user daemon-reload
systemctl --user enable --now foto-index.timer
```

### 10. Evolución futura

- **Tags y metadatos de usuario:** no son función del contenido. Llegaron con
  el [`ADR 0006`](0006-etiquetas.md) (`tags` + `media_tags`) y se
  asocian a `media.hash`, no a una ruta; el catálogo es su fuente de verdad
  y XMP queda como exportación futurible.
- **Caras y embeddings:** serán tablas derivadas con `media_hash` y versión de
  modelo. Se calcularán una vez por contenido y se podrán reconstruir.
- **Miniaturas:** caché derivada en `.foto/thumbs/`; no forman parte de este ADR.
- **Integración con el visor:** el visor consume el catálogo en modo lectura
  (ver `ADR 0003`). WAL permite que no se bloquee con una pasada de indexado.

## Consecuencias

**Positivas**

- Mover o renombrar fotos no duplica filas de `media`; solo cambian apariciones.
- Mover la biblioteca completa no invalida el catálogo porque las rutas son
  relativas.
- Una pasada estable es barata: `stat` por fichero y cero lecturas de imagen.
- El catálogo se puede borrar y reconstruir; no es una fuente de verdad única.
- Los originales quedan intactos y el indexador no depende de Qt.
- Sin `exiftool` se puede empezar a indexar; los metadatos se completan después.
- La separación ítems/apariciones (`media`/`files`) deja el modelo listo para
  tags, caras y embeddings sin rehacer la identidad.

**Negativas**

- El hash SHA-256 de una biblioteca grande cuesta una primera pasada de lectura
  completa; es inevitable si la identidad es el contenido.
- La firma `(size, mtime_ns, inode, device)` puede no detectar un cambio que
  conserve las cuatro cosas. `--full` existe para verificar integridad.
- En sistemas de ficheros sin inodos estables o con `mtime` de baja resolución,
  la detección fina depende más del hash.
- `fcntl` es POSIX; Windows queda fuera del objetivo actual.
- Los borrados lógicos y `--prune` añaden estados que hay que explicar y probar.
- El catálogo sigue siendo un índice: si se pierde, se pierde el historial de
  `scan_runs`, no las fotos.

## Alternativas descartadas

| Alternativa | Motivo |
| --- | --- |
| Ruta como clave primaria | Rompe la deduplicación y obliga a reescribir filas al renombrar o mover. |
| Hash perceptual como identidad | No identifica bytes iguales; confunde fotos parecidas y no es determinista entre versiones de algoritmo. |
| Reindexar y rehashear todo en cada ejecución | Es correcto pero lento; se reserva para `--full`. |
| `mtime` o tamaño como identidad | No detectan copias iguales ni cambios que conservan la firma. |
| `inotify`/FSEvents como mecanismo principal | Solo funciona con el proceso vivo; falla con discos desmontados y no es portable. Se pospone como complemento. |
| Caché de `mtime` de directorios como modo por defecto | No detecta modificaciones in-place; se pospone como modo rápido opcional. |
| `id` entero + `hash` único | Añade indirección sin beneficio en SQLite; el hash ya es estable y único. |
| `ImageUniqueID` de EXIF | No existe en todas las fotos, se duplica y no es fiable. |
| Guardar rutas absolutas | Rompe la portabilidad al mover la biblioteca o el disco. |
| Borrado físico inmediato de ausencias | Un disco desmontado o un error de permisos parecería un borrado masivo. |
| Guardar el JSON crudo de `exiftool` | Infla la base de datos y mezcla la fuente de verdad con el índice. |
| Un daemon que vigile cambios | El caso de uso es una pasada desatendida; un daemon añade estado, fallos y dependencia de que el proceso siga vivo. |

### Situación anterior (2026-12-06)

Este ADR nombró la tabla de ítems `photos`, la columna de identidad
`photo_hash` y llamó `locations` a la tabla de apariciones. La tabla
`locations` de apariciones es la que desde el esquema v6 se llama `files` y la
tabla `photos`/la columna `photo_hash` se renombraron a `media`/`media_hash`
en el esquema v9 de este día, en el paso de migración de
[ADR-0000 § 5](0000-terminologia.md): un paso de migración por ADR que toca el
esquema, siempre in situ y conservando datos. Los nombres históricos quedan
solo en el DDL y las migraciones de la época de `src/foto/storage/catalog.py`.
No se descartó ninguna alternativa de modelo: el cambio es de nombre, no de
decisión.

## Decisiones pendientes y riesgos

- **Ubicación canónica y XMP divergente.** Cuando una foto tenga varias
  apariciones y existan sidecars XMP, ¿cuál es la canónica para leer y
  escribir metadatos de usuario? Propuesta para la fase XMP: elegir de forma
  determinista la primera ruta `present` en orden lexicográfico POSIX, tratar las
  demás como réplicas y detectar conflictos por hash de contenido del sidecar.
  No se implementa ahora.
- **Cambio de algoritmo de hash.** El prefijo `sha256:` deja la puerta abierta,
  pero no hay plan de migración ni doble hash.
- **Rendimiento del primer indexado.** No se paraleliza el hash. Se medirá antes
  de añadir concurrencia.
- **Resolución de `mtime`.** En sistemas con `mtime` de baja resolución, un
  cambio rápido de contenido podría no detectarse hasta un `--full`.
- **Discos externos.** La raíz ausente bloquea ausencias; la tolerancia por
  biblioteca está resuelta con el ADR 0010, pero no hay relocalización
  automática.
- **Lectores futuros.** WAL está activo, pero la política de lectura concurrente
  del visor (snapshot, refresco, caché) se decidió con el ADR 0003.
- La evolución posterior de este ADR (identificadores, esquema y vocabulario)
  sigue el plan por ADR de
  `prompts/media-library-terminologia-por-adr.md` (§ 8).
