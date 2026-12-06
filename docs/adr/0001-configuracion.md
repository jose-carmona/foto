# ADR 0001 — Almacenamiento de la configuración

- **Estado:** aceptada
- **Fecha:** 2026-10-23
- **Decide:** Jose
- **Ámbito:** configuración de la aplicación. No cubre metadatos de fotos ni el
  catálogo, que se rigen por `README.md`.

> Vocabulario: biblioteca / media library (directorio de fotos y vídeos a
> indexar); véase [ADR 0000](0000-terminologia.md).

## Contexto

`foto` es una aplicación de escritorio local-first, mono-usuario, que debe
persistir como mínimo la **ubicación de la biblioteca**. Más adelante tendrá que
guardar preferencias de UI, destinos de copia de seguridad y credenciales de S3.

Restricciones ya fijadas en `AGENT.md`:

- `platformdirs` para localizar configuración, caché y datos.
- `core/` y `storage/` no importan Qt.
- Los secretos no viven en el repositorio ni en ficheros de configuración
  versionados.
- Sin estado global mutable: la configuración se pasa explícitamente.
- Linux (Omarchy) y macOS son objetivos de primera clase.

El detonante es un único valor, pero la decisión se toma pensando en que el
fichero crezca sin rehacerse.

## Decisión

La configuración se divide en tres niveles con ciclos de vida distintos.

### 1. Configuración global del usuario → TOML

Un único fichero `config.toml` en el directorio de configuración que devuelve
`platformdirs.user_config_dir("foto")`:

| Sistema | Ruta |
| --- | --- |
| Linux (XDG) | `~/.config/foto/config.toml` |
| macOS | `~/Library/Application Support/foto/config.toml` |

El fichero declara `version` y una entrada `[[media_library]]` por biblioteca:

```toml
version = 3

[[media_library]]
name = "principal"
path = "/ruta/a/biblioteca"
tier = "fast"
```

`name` es el identificador estable de la entrada; `path` admite `~` y rutas
relativas al directorio del propio fichero; `tier` es `fast` o `archive`
(política de emplazamiento, [ADR 0010](0010-bibliotecas-distribuidas.md)).

Criterios:

- **TOML** porque es legible, admite comentarios y `tomllib` está en la stdlib
  desde Python 3.11, así que leer no añade dependencias.
- **Un solo fichero**, plano y versionable mentalmente. Nada de árboles de
  ficheros ni includes.
- El fichero es **del usuario**: debe poder abrirlo y editarlo a mano sin romper
  la aplicación, y la aplicación debe poder reescribirlo (diálogo «abrir
  biblioteca») sin perder el resto del contenido.

**Lectura de formatos antiguos.** El lector convierte al cargar y avisa una
única vez:

- `version = 1` con `[library].path`: equivale a una única entrada
  `[[media_library]]` con `name = "default"` y `tier = "fast"`.
- `version = 2` con `[[library.locations]]`: equivale a una entrada por
  elemento, conservando `name`, `path` y `tier`.

Con la conversión aplicada, elaviso de formato antiguo (`legacy_warning`) se
propaga en `AppConfig` y cada binario lo muestra una vez: los CLIs en stderr
(sin cambiar el código de salida) y la UI en la barra de estado al arrancar. En
el siguiente guardado, el escritor reescribe el bloque de declaración a
`[[media_library]]` con `version = 3` y conserva el resto del fichero byte a
byte. Un fichero v1/v2 sin declaración se lee sin entradas y sin aviso.

**Sintaxis que ya no es válida.** `[library]` o `[[library.locations]]` en un
fichero `version = 3`, o `[[media_library]]` en un fichero sin `version` o con
`version < 3`, son errores explícitos (`ConfigError`): la ambigüedad está
prohibida.

### 2. Configuración de la biblioteca → dentro de la biblioteca

Todo lo que describe *esa* biblioteca concreta vive con los datos, en un
directorio derivado:

```
<biblioteca>/
├── 2024/
├── 2025/
└── .foto/
    ├── catalog.sqlite   # índice reconstruible
    └── thumbs/          # caché de miniaturas
```

El descriptor `library.toml` que ocupaba `.foto/` quedó retirado por el
[ADR 0010](0010-bibliotecas-distribuidas.md): la tabla `locations` del catálogo
es la única referencia de las bibliotecas declaradas y la coherencia
«config ↔ catálogo» la mantiene `foto-index` al arrancar. Este ADR no añade
nada más al directorio.

Motivos:

- El catálogo SQLite es **por biblioteca y reconstruible**, así que no puede
  vivir en un SQLite global: se perdería al mover la biblioteca.
- Mover la carpeta o el disco entero no rompe nada; la biblioteca se describe a
  sí misma.
- Es un directorio derivado nuevo, permitido por la regla 1 de `AGENT.md`.
  Nunca se escribe fuera de `.foto/` (salvo XMP junto al original).

### 3. Secretos → llavero del sistema

Credenciales de S3 y similares **nunca** entran en `config.toml`:

- Uso normal: llavero del sistema (fase 3, cuando exista la copia a S3). No se
  añade la dependencia antes de necesitarla.
- CI y tests: variables de entorno.
- `config.toml` guarda como mucho el nombre del perfil o del destino, no el
  secreto.

## Precedencia

Para localizar la biblioteca, la declaración de `config.toml` es la única
fuente: no existe `--library` (retirado) y `FOTO_LIBRARY` definida es un error
explícito ([ADR 0010](0010-bibliotecas-distribuidas.md)):

1. `[[media_library]]` de `config.toml` (`version = 3`; los formatos antiguos
   `[library].path` y `[[library.locations]]` se convierten al leer).
2. Si no hay declaración: primera ejecución, diálogo para elegir carpeta; la
   elección se persiste como una única entrada `default` en `version = 3`
   (solo UI: los ficheros v2 sin declaración siguen pidiendo la edición a
   mano).

Para localizar el propio fichero de configuración (pensado para tests):

1. `--config <ruta>`
2. `FOTO_CONFIG`
3. `platformdirs.user_config_dir("foto")`

La precedencia debe estar implementada en un solo sitio y documentada en
`--help`. Ningún módulo lee variables de entorno por su cuenta. La cadena de
la metainformación (`.foto`, `--metadata`, `FOTO_METADATA`, `[metadata].path`)
y sus reglas duras las decide el [ADR 0008](0008-resolucion-de-ubicaciones.md);
este ADR solo fija que `[metadata]` es opt-in y que `save_config` nunca la
escribe ni la reordena.

## Reglas de implementación

- **Lectura** con `tomllib`. **Escritura**: serializador propio, mínimo, que
  reescribe solo el bloque de declaración y deja el resto del fichero byte a
  byte (comentarios, claves desconocidas, secciones desconocidas, `[metadata]`,
  `[geocoding]` y `[apple_photos]`).
- **Escritura atómica**: escribir en un temporal del mismo directorio y
  `os.replace`. Un corte de luz no puede dejar la app sin arrancar.
- **`version` obligatorio en el escrito.** `save_config` escribe siempre
  `version = 3`. Un fichero existente válido se re-parsea tras la reescritura:
  el resultado debe seguir siendo TOML válido.
- **Validación al cargar**: fichero corrupto, ruta inexistente, `version`
  desconocida, `name` vacío o duplicado, rutas con esquema `://`, rutas no
  únicas o `tier` inválido producen un error explícito del núcleo, no un
  `except: pass`.
- **Rutas**: expandir `~`; las relativas se resuelven respecto al directorio del
  fichero de configuración. En memoria siempre `pathlib.Path` absoluta.
- **La ruta guardada es una pista, no una certeza.** Un disco externo monta en
  `/run/media/<usuario>/FOTOS` en Linux y en `/Volumes/FOTOS` en macOS. Si al
  arrancar no existe, la app ofrece **relocalizar**; nunca falla en silencio ni
  crea la carpeta por su cuenta.
- **Modelos**: `AppConfig` y `Location` como `dataclass(frozen=True)`,
  construidos una vez al arrancar y pasados explícitamente. Nada de singletons.
- **Sin Qt**: la carga y la escritura viven en `storage/` (o `core/`), nunca en
  la UI. La UI solo muestra el resultado y pide cambios.
- **Sin `.env` como fuente de verdad.** Un `.env` solo puede aportar overrides
  para desarrollo; nunca es la configuración de la aplicación.

## Consecuencias

**Positivas**

- Configuración inspeccionable y editable a mano; diffs limpios.
- Cero dependencias para leer.
- La biblioteca es portable y autodescriptiva.
- Secretos separados de la configuración, como exige `AGENT.md`.
- Testeable sin tocar la configuración real del usuario (`--config`/`FOTO_CONFIG`).
- La migración v1/v2 → v3 es automática (conversión al leer + reescritura al
  guardar) y avisa antes de tocar nada.

**Negativas**

- Hay que mantener el conversor de los dos formatos antiguos hasta que la base
  instalada haya migrado.
- `.foto/` añade un directorio oculto dentro de la carpeta de fotos. Mitigado
  porque es derivado y reconstruible.

**Riesgos abiertos**

- Rutas de discos externos: mitigado por la relocalización; si aparece a menudo,
  añadir un UUID de volumen al descriptor en lugar de (o además de) la ruta.

## Alternativas descartadas

| Alternativa | Motivo |
| --- | --- |
| `.env` como fuente de verdad | Depende del cwd (impredecible al lanzar desde el menú), es invisible para el usuario, no está pensado para reescribirse desde la app, no expresa tipos ni jerarquía e invita a meter secretos en claro. |
| `QSettings` | Usa registro/plist/INI nativos distintos por plataforma, no es inspeccionable ni portable, y obligaría a que `storage/` importe Qt (regla 5). |
| SQLite global de configuración | Sobredimensionado para pocos valores; además la config debe leerse antes de abrir ningún catálogo. |
| JSON | Aceptable y sin dependencias, pero pierde comentarios, que importan en un fichero que el dueño edita a mano. |
| YAML | Dependencia nueva para el mismo resultado; TOML ya está en la stdlib. |
| Solo `--library` por CLI | No persiste; inservible en uso diario desde el lanzador gráfico. Retirado además por el ADR 0010. |
| Config dentro de la carpeta de fotos únicamente | No resuelve el arranque en frío: para abrir la biblioteca hay que saber dónde está. Por eso el nivel 1 sigue siendo necesario. |
| **Situación anterior (hasta el 2026-12-05):** `[library].path` en `version = 1` y `[[library.locations]]` en `version = 2`, con un escritor que solo actualizaba `path` y dejaba los ficheros v2 intactos | Ver [ADR 0000](0000-terminologia.md): «ubicación» nombraba la raíz declarada y la lista de v2 no era el modelo final; el guardado en v1 reescribía el fichero entero y en v2 no había vía de migración. Sustituido por `[[media_library]]` en `version = 3` con conversión al leer, aviso único y reescritura del bloque de declaración al guardar. |

## Pendiente

- El plan por ADR vigente (`prompts/media-library-terminologia-por-adr.md`,
  § 8) recoge lo pendiente de esta decisión: la fase ADR 0001 cierra el formato
  v3 y la lectura de v1/v2; el renombrado de `Location`, `AppConfig.locations`
  y su familia llega con la fase ADR 0010.
- Añadir `keyring` cuando llegue la copia a S3, no antes.
- Valorar UUID de volumen si la relocalización se vuelve frecuente.
- Decidir si `[backup]` vive en `config.toml` o en un `foto/backup.toml` aparte
  cuando exista la fase 3.
- Los detalles de implementación de la metainformación y de la biblioteca de
  Apple Photos los deciden los ADR 0008 y 0009; aquí solo se remiten.
