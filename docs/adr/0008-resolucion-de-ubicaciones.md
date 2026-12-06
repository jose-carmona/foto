# ADR 0008 — Resolución de rutas: configuración, biblioteca y metainformación

- **Estado:** aceptada
- **Fecha:** 2026-11-13
- **Decide:** Jose
- **Ámbito:** las tres cadenas de resolución de rutas de la aplicación: dónde
  vive el fichero de configuración, dónde se declaran las bibliotecas (media
  library, directorio de fotos y vídeos a indexar; véase
  [ADR 0000](0000-terminologia.md)) y dónde se guarda la metainformación
  (`.foto/`). Amplía el [ADR 0001](0001-configuracion.md) con una cuarta fuente
  para la metainformación (`--metadata`, `FOTO_METADATA` y `[metadata].path`)
  y, desde la enmienda del 2026-12-06, devuelve la variable de entorno a la
  cadena de bibliotecas. Quedan fuera el contenido del catálogo y sus
  migraciones (ADR 0002), la exportación/importación (ADR 0007) y cualquier
  detalle de indexado específico de la biblioteca de Apple Photos (solo se
  deja apuntado).

## Contexto

La aplicación resuelve hoy tres ubicaciones con precedencia bien definida y
probada:

1. **Configuración global:** `--config <ruta>` → `FOTO_CONFIG` →
   `platformdirs.user_config_dir("foto")/config.toml`
   (`storage/config.py`, `resolve_config_path`).
2. **Bibliotecas:** la declaración vive solo en `config.toml`
   (`[[media_library]]` en `version = 3`, ADR 0001) y
   `resolve_media_libraries` en `storage/resolver.py` es su única lectura
   (ADR 0010). La enmienda del 2026-12-06 añade la variable de entorno como
   fuente adicional; véase «Cadena 2».
3. **Metainformación:** `--metadata` → `FOTO_METADATA` → `[metadata].path` →
   `<única biblioteca declarada>/.foto`
   (`storage/resolver.py`, `resolve_metadata_dir`).

La metainformación siempre se deriva por defecto de la biblioteca
(`storage/media_library.py`, `foto_dir(root) = root / ".foto"`), y ahí viven
`catalog.sqlite`, `thumbs/`, `index.lock` y el destino por defecto de
`exports/`.

Ese valor por defecto choca con el objetivo declarado de funcionar sobre la
propia biblioteca de Apple Photos. `Photos Library.photoslibrary` es un
**paquete** protegido por TCC: el sistema solo permite leer su contenido al
proceso con *Full Disk Access*, y Apple lo reserva para Photos — modificarlo
desde fuera es contrario a la regla 1 («nunca modificar los originales») tanto
en letra como en espíritu. Si la raíz es el paquete de Apple, la metainformación
debe poder vivir **fuera** de él.

Hay, además, una razón de flexibilidad general: bibliotecas en medios de solo
lectura (discos externos, compartidos SMB), copias de trabajo donde no se
quiere doble `.foto/`, o tests que necesitan un directorio de metadatos
independiente del árbol de fotos.

## Decisión

Toda ubicación se resuelve con el mismo patrón: **override CLI → variable de
entorno → `config.toml` → valor por defecto**, y la precedencia de cada cadena
vive en un único sitio de `storage/`.

### Cadena 1 — Configuración de la aplicación (sin cambios)

| Orden | Fuente | Valor por defecto |
| --- | --- | --- |
| 1 | `--config <ruta>` | — |
| 2 | `FOTO_CONFIG` | — |
| 3 | — | `platformdirs.user_config_dir("foto")/config.toml` |

Depende de la plataforma (XDG en Linux, `Application Support` en macOS), tal
como decidió el ADR 0001. Sin cambios.

### Cadena 2 — Biblioteca

La declaración de bibliotecas se compone de dos fuentes:

| Orden | Fuente | Aportación |
| --- | --- | --- |
| 1 | `[[media_library]]` de `config.toml` (v3, ADR 0001) | la lista declarada |
| 2 | `FOTO_MEDIA_LIBRARY` | **una** biblioteca que se **añade** a las declaradas |
| — | `FOTO_LIBRARY` | heredada: si `FOTO_MEDIA_LIBRARY` no está definida, se lee con la misma semántica y un aviso |

No existe `--library`: nunca ha habido un override CLI de biblioteca (el
diálogo de primera ejecución de la UI es un flujo aparte, no un nivel de la
cadena, y persiste en `config.toml`).

- `FOTO_MEDIA_LIBRARY` declara **una única biblioteca** con el nombre derivado
  del basename de la ruta, `tier` por defecto y la ruta expandida y absoluta,
  con las mismas validaciones que una entrada de config (nombre único, ruta
  absoluta). Se **añade** a las declaradas en config (no las sustituye: el
  catálogo sincroniza la lista declarada y sustituirla podaría las demás).
  Si la ruta ya está declarada, no se añade nada y no hay aviso; si el nombre
  colisiona, `ConfigError`.
- `FOTO_LIBRARY` se lee como valor heredado con la misma semántica y un aviso
  de una línea. Si están las dos variables, manda `FOTO_MEDIA_LIBRARY` y el
  aviso menciona la heredada ignorada.
- Implementada en `resolve_media_libraries` (`storage/resolver.py`), que
  devuelve una `MediaLibraryResolution` (lista resultante + aviso).

### Cadena 3 — Metainformación

| Orden | Fuente | Valor por defecto |
| --- | --- | --- |
| 1 | `--metadata <ruta>` | — |
| 2 | `FOTO_METADATA` | — |
| 3 | `[metadata].path` de `config.toml` | — |
| 4 | — | `<única biblioteca declarada>/.foto` |

`resolve_metadata_dir` en `storage/resolver.py`, con `environment` inyectable
para tests. En `config.toml`:

```toml
version = 3

[[media_library]]
name = "principal"
path = "~/Pictures/Photos Library.photoslibrary"

[metadata]
# Solo hace falta si la metainformación no va dentro de la biblioteca.
# Admite "~" y rutas relativas al directorio de este fichero, como
# [[media_library]].path.
# path = "~/Fotos/ApplePhotos.foto"
```

### Semántica del override

- Redirige el **directorio completo** de metainformación, no piezas sueltas:
  `catalog.sqlite`, `thumbs/`, `index.lock` y `exports/` viven juntos ahí o no
  viven. Redirigir solo el catálogo crearía dos mitades de estado con vidas
  independientes.
- **No se mueve nada automáticamente.** Apuntar a un directorio vacío lo
  inicializa el bootstrap del catálogo; los descriptores huérfanos que pudiera
  haber en `.foto/` se ignoran y no se borran (ADR 0010). La migración manual
  de una `.foto/` existente queda como operación del dueño (copiar el
  directorio y cambiar la configuración), documentada pero no automatizada.
- El valor por defecto (nivel 4) es el único derivado de las bibliotecas, y
  solo está definido con **una** biblioteca declarada: con varias y sin
  override es un error explícito (ambigüedad prohibida, ADR 0010). Los
  niveles 1–3 son rutas absolutas del dueño. Una vez fijadas, la relación
  «biblioteca → metainformación» es explícita, no implícita.
- Todos los puntos de entrada (`foto-index`, `foto-export`, `foto-import` y
  la UI) resuelven la metainformación por la misma cadena. La UI expone los
  mismos overrides que los CLIs (`--metadata`, más `--config`) y sus
  overrides de CLI no se persisten: nunca escribe `[metadata].path` ni
  entradas `[[media_library]]` adicionales.

### Coherencia del catálogo con la declaración

Con la metainformación fuera de la biblioteca se pierde la garantía física de
que «este `.foto/` pertenece a esta biblioteca» (la daba el directorio padre).
La coherencia la recupera la tabla `media_libraries` del catálogo (esquema v8,
ADR 0010): `foto-index` sincroniza al arrancar la declaración de `config.toml`
con esa tabla (altas, cambios, bajas con filas marcadas `deleted` y
reactivaciones), y las rutas absolutas salen del join con `media_libraries.path`.

### Preparación para Apple Photos

- La raíz es `~/Pictures/Photos Library.photoslibrary`; macOS la abre como
  directorio si el proceso tiene *Full Disk Access*. Con la metainformación
  en otro sitio, `foto` **no escribe nada dentro del paquete de Apple**:
  cumple la regla 1 y no interfiere con Photos.
- `~` y las rutas con espacios funcionan por las reglas ya existentes
  (`expanduser`, rutas relativas respecto al directorio del `config.toml`).
- Queda apuntado para un ADR futuro: indexar el paquete entero incluiría los
  derivados de Photos (`resources/`, `database/`…); el caso Apple
  probablemente exija restringir el escaneo a `originals/`. La flexibilidad
  de rutas de este ADR no depende de esa decisión. Redactado:
  [ADR 0009](0009-indexado-apple-photos.md).

## Reglas de implementación

- **La precedencia vive en un solo sitio:** `storage/resolver.py`, al estilo
  de `resolve_media_libraries`, con `environment` inyectable para tests.
  Ningún módulo lee `FOTO_METADATA` por su cuenta; los CLIs tampoco leen el
  `config.toml` por su cuenta.
- **Sin Qt:** la resolución y el bootstrap viven en `storage/`; la UI solo
  muestra el resultado y pide cambios.
- **`pathlib` siempre**, `expanduser`, rutas relativas de `[metadata].path`
  resueltas contra el directorio del fichero de configuración, y en memoria
  solo rutas absolutas.
- **Bootstrap atómico e idempotente** con el mecanismo del catálogo (lock de
  creación, publicación sin sobrescribir): la nueva ubicación no introduce
  un segundo mecanismo de creación.
- **Errores explícitos** (`MediaLibraryError`/`ConfigError`): ruta de
  metainformación que existe y no es un directorio, emplazamiento prohibido
  (dentro de una biblioteca `archive` o de un paquete Apple, ADR 0009).
  Nunca `except: pass`.
- **El `--help` de los tres CLIs documenta la cadena completa**, como ya
  hacen con la biblioteca.
- **Sin dependencias nuevas.**

## Consecuencias

**Positivas**

- `foto` funciona sobre una biblioteca de Apple Photos sin escribir en el
  paquete: metainformación externa de nacimiento, no un parche.
- Bibliotecas en medios de solo lectura pasan a ser operables.
- Simetría de diseño: las tres ubicaciones se comportan igual, lo que hace
  el sistema predecible y documentable en una sola tabla.
- El override por CLI permite dos bibliotecas con la misma configuración
  global (p. ej. un disco externo conectado puntualmente) sin editar TOML.
- Con la enmienda del 2026-12-06, el dueño que arrastra `FOTO_LIBRARY` en su
  entorno sigue abriendo su biblioteca, con un aviso que le señala la vía
  vigente.

**Negativas**

- Cuarta fuente que mantener por comando (`--metadata`) y una sección más en
  `config.toml`.
- Con la metainformación fuera, se pierde la garantía física del
  emplazamiento: mitigado con la sincronización config ↔ catálogo del ADR 0010.
- Riesgo de configuraciones incoherentes (metainformación compartida entre
  bibliotecas): mitigado por la validación en arranque, no por silencio.

**Riesgos abiertos**

- Que el usuario mueva la biblioteca y olvide actualizar `[metadata].path`:
  mismo tratamiento que la relocalización del ADR 0001 (ofrecer corregir,
  nunca fallar en silencio).
- TCC: sin *Full Disk Access* el paquete de Apple ni siquiera se puede leer;
  es un requisito del entorno, no del código, pero hay que documentarlo.

## Alternativas descartadas

| Alternativa | Motivo |
| --- | --- |
| Redirigir solo `catalog.sqlite` (y dejar `thumbs/` dentro) | Divide el estado en dos sitios con vidas distintas; rompe el invariante «todo lo escrito por `foto` vive en `.foto/`». |
| Enlazado simbólico `.foto → ruta externa` | Depende de crear un symlink dentro del paquete de Apple (escritura que se quiere evitar) y de sistemas que no los soportan; invisible para el dueño que copia el directorio. |
| Guardar la ruta de metainformación en un descriptor dentro de `.foto/` | Sería la ubicación describiéndose a sí misma, circular; no resuelve el arranque (hay que saber dónde está antes de leerlo). El descriptor dejó de existir con ADR 0010. |
| Solo `FOTO_METADATA` sin flag ni sección de config | Rompe la simetría con la cadena de la biblioteca y no sirve para uso diario desde el lanzador gráfico. |
| Directorio de metadatos global único (p. ej. en `platformdirs.user_data_dir`) | Una sola metainformación para todas las bibliotecas impide tener dos bibliotecas independientes y deshace el modelo por-biblioteca del ADR 0001. |

### Enmienda (2026-12-06): la variable de entorno vuelve a la cadena de bibliotecas

Este ADR decidió (y su nota de corrección de 2026-11-13 mantuvo) que definir
`FOTO_LIBRARY` era un error explícito; [ADR 0010](0010-bibliotecas-distribuidas.md)
retiró la variable y la fase de este día la reintroduce como
`FOTO_MEDIA_LIBRARY`, que declara **una** biblioteca que se **añade** a las
declaradas en `config.toml`, con `FOTO_LIBRARY` como valor heredado que se lee
con un aviso. El resto de la cadena no cambia y `--library` sigue sin existir.
La decisión vive en el plan por ADR
(`prompts/media-library-terminologia-por-adr.md`, «Fase ADR 0008»).

### Nota de corrección (2026-11-13)

La implementación del paso 2 cambió el comportamiento de la UI respecto al
texto original de este ADR: `foto` pasa a admitir
`--config` y `--metadata` (mismas cadenas que los CLIs) y la
UI **nunca escribe** `[metadata].path`; el diálogo de primera ejecución
sigue persistiendo la declaración de biblioteca en el fichero de
configuración. La frase original «En la UI no hay flag: lee
`[metadata].path` y, si se redirige desde el diálogo de biblioteca, lo
escribe» queda sustituida por la del apartado «Semántica del override».
No hay otros cambios de diseño.

## Pendiente

- Decidido durante la implementación (paso 2 del prompt): el diálogo de
  primera ejecución solo pregunta por la biblioteca; `[metadata].path` es la
  única vía persistente para la metainformación.
- Documentada durante la implementación (paso 2 del prompt): la migración
  manual de una `.foto/` existente a una ubicación externa está en
  `README.md` (§ «Migración manual de una `.foto/` existente»).
- La evolución posterior de este ADR (renombrados de identificadores,
  esquema, formato de export) sigue el plan por ADR:
  `prompts/media-library-terminologia-por-adr.md` (§ 8).
