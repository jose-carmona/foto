# Prompt — Cierre del plan por ADR: verificación final y reporte

> Prompt autocontenido y ejecutable por un agente. Cubre **solo** el **Cierre**
> (§ 3 «Cierre — Verificación final» y § 8 paso 6) del plan por ADR
> [`media-library-terminologia-por-adr.md`](media-library-terminologia-por-adr.md).
> Parte de que **las doce fases ya están aplicadas** (§ 6 de cada prompt
> `prompts/ejecutar-media-library-adr-*.md`, commits `c73892d`…`d3a33d7`):
> término prohibido a 0 fuera de ADR-0000, configuración **v3**, esquema
> **v10**, formato de export/import **v2**, familia N5 renombrada,
> `:libraries` en código y en los dos documentos, y suite de 1358 tests en
> verde. **No reescribas esos contratos: este prompt los consume y los
> verifica.**
>
> **Seguimiento.** Este fichero es el registro de tareas. Al terminar cada
> una: márcala `[x]` con la fecha y, si hubo desviaciones del enunciado,
> añade debajo una línea `> Nota (fecha): …`. No reordenes ni borres tareas.
> Una tarea solo está cerrada con la suite en verde y `uv run ruff check .`
> limpio. **No hagas `git commit` ni `git push`.**

## Resumen de estado

| Tarea | Alcance | Estado |
| --- | --- | --- |
| S1 | Barrido final del criterio 2 de § 5: auxiliares de tests y `src/` con `library` que ninguna fase cubrió | Hecho (2026-12-06) |
| S2 | Test de regresión completo: definición operativa final y vigilancia de lo retirado en el cierre | Hecho (2026-12-06) |
| S3 | Lectura completa de README, `AGENT.md`, `docs/diseno-ui.md` y `ayuda.md` | Hecho (2026-12-06) |
| S4 | Comandos de § 5, cifras de § 4 antes/después, suite y `ruff` | Hecho (2026-12-06) |
| S5 | «Pendientes» de ADR-0000, «Estado» del plan y este reporte | Hecho (2026-12-06) |

---

## 0. Misión

El Cierre no corresponde a un ADR: recoge los extremos que ninguna fase cubre
sola. La fase ADR 0011 dejó dicho en el docstring del test de terminología
que «la definición operativa completa la fija el Cierre»: este prompt la fija
(S2) y completa el barrido que aquel dejó fuera del alcance de su fase (S1).

**Estado de partida medido (2026-12-06, commit `d3a33d7`):**

| Medida | Cifra al abrir el Cierre |
| --- | ---: |
| Término prohibido fuera de ADR-0000 (README, `AGENT.md`, `pyproject.toml`, `docs/`, `src/`, `tests/`) | 0 |
| Bare `\blibrary\b` en `src/foto` | solo literales y docstrings de los lectores de formatos antiguos |
| Bare `\blibrary\b` en `tests/` | fixtures y auxiliares con `library` (76 en `test_ui_tags.py`, 45 en `test_ui_libraries.py`, …) que el barrido N4 de la fase ADR 0011 (solo `src/`) no alcanzó |
| `MediaLibraryResolution.libraries` (atributo) | 1 declaración + 4 consumidores |
| docstring de `tests/test_metadata_coherence.py` | cita `storage/library.py`, módulo renombrado en la fase ADR 0008 |
| Suite | 1358 tests, en verde con el protocolo offscreen + GC desactivado |

---

## 1. Lectura obligatoria

1. `AGENT.md`; 2. `prompts/media-library-terminologia-por-adr.md` (§§ 3
«Cierre», 4, 5 y 8 paso 6); 3. `docs/adr/0000-terminologia.md` (§ 4, la tabla
de renombrado que se verifica); 4. los docstrings y notas de
`prompts/ejecutar-media-library-adr-0003-0011.md` (S5.4 y S6) que remiten al
Cierre; 5. `tests/test_media_library_terminology.py` completo.

---

## 2. Contrato que debe quedar al terminar

- La definición operativa del criterio 2 de § 5 del plan vive en el docstring
  de `tests/test_media_library_terminology.py::test_retired_identifiers_are_
  absent_from_source_and_tests` y es **el** verificador del barrido:

  ```sh
  grep -rnE '\blibrary\b' src tests scripts --include='*.py' \
    --exclude-dir=__pycache__ \
    | grep -vE '\[library\]|\[\[library|library\.toml|--library|LEGACY_|FOTO_LIBRARY'
  ```

  Solo queda exento el propio fichero del test, que cita los términos por
  concatenación. Cualquier `library` nuevo debe convertirse en
  `media_library` (regla de familia N4) o quedar documentado en el docstring
  como excepción fechada.
- Excepciones finales (todas fechadas y documentadas en el test): literales
  y docstrings de los lectores de formatos antiguos (ADR 0001: `[library]`,
  `[[library.locations]]`, `library.toml`; ADR 0008: `FOTO_LIBRARY`,
  `LEGACY_ENVIRONMENT_LIBRARY`); DDL histórico y migraciones
  `_migrate_to_v2`…`_migrate_to_v7` de `storage/catalog.py`; familia «librar»
  del panel (`library_banner_*`, `library_rows`, `library_state_label`,
  `canonical_library`/`other_libraries`, `LibrariesOverlay`,
  `ui/libraries.py`); nombres de producto de Apple.

---

## 3. Tareas

### [x] S1 — Barrido final del criterio 2 de § 5 (2026-12-06)

1. `src/foto/storage/resolver.py`: `_library_from_environment` →
   `_media_library_from_environment` (3 líneas).
2. `src/foto/storage/resolver.py`: el atributo
   `MediaLibraryResolution.libraries` → `media_libraries` (N5, misma familia
   que `AppConfig.media_libraries`), con sus 4 consumidores
   (`indexer/cli.py`, `transfer/cli_export.py`, `transfer/cli_import.py`,
   `ui/app.py`) y sus aserciones en `tests/test_media_library_resolution.py`
   y `tests/test_current_behavior_v1.py`.
3. `src/foto/storage/config.py`: docstring de `_declaration_header` que
   citaba las claves antiguas como texto; se reworded sin el literal suelto.
4. `tests/`: fixtures y auxiliares con `library` → familia decidida:
   fixture `library` → `media_library` (`test_ui_tags.py` 76,
   `test_ui_libraries.py` 45, `test_multi_library.py`),
   `indexed_library` → `indexed_media_library`,
   `_region_library` → `_region_media_library`,
   `_seed_named_location` → `_seed_named_media_library`,
   `_apple_location` → `_apple_media_library`,
   `_location_status` → `_media_library_status` (y su gemela `_location` de
   `test_presentation.py`),
   `_multi_location_config` → `_multi_library_config`,
   `_location_rel_paths` → `_indexed_rel_paths`,
   `library_name`/`per_library` y la clave `"library"` de los fixtures de
   catálogos v8/v9 → `media_library_name`/`per_media_library`/`"media_library"`.
5. Nombres de test que llevan identificadores retirados (convención de la
   fase ADR 0011: los nombres siguen al identificador; los greps de fase con
   `\b` no los alcanzaban por el prefijo `test_`): 45 nombres renombrados
   dentro del mapeo exacto de 60 entradas del Cierre — banner y panel a
   «librar» (`test_banner_*`, `test_library_rows_*`,
   `test_library_state_label_*`, `test_unavailable_libraries_*`,
   `test_libraries_overlay_*`, `test_libraries_command_*`,
   `test_help_opens_over_libraries`, …), familia de raíces a `media_library`
   (`test_each_media_library_is_scanned_and_rows_carry_media_library_id`,
   `test_prune_*`, `test_archive_media_library_*`,
   `test_fast_media_library_*`, `test_default_*`, …), con sentido de
   aparición/rel_path a vocabulario del repositorio
   (`test_copy_of_known_hash_adds_an_appearance_without_metadata`,
   `test_single_root_scan_records_relative_paths`).
6. Se conservan por decisión del plan: los nombres con `location`
   **geográfico** (`test_sorted_photos_by_location_*`,
   `test_photo_group_location_*`, `test_photo_location_display_*`,
   `test_sort_keys_includes_location`, `test_compile_location_folds_accents`,
   `test_parse_filter_locations_and_text`,
   `test_filter_by_replica_location_shows_a_single_entry`,
   `test_sort_location_command_*`,
   `test_no_callers_pass_the_canonical_location_*`,
   `test_status_bar_accepts_no_location_parameter`), los de los lectores de
   formatos antiguos (`test_load_v2_without_locations_or_path_*`,
   `test_load_v3_rejects_the_legacy_locations_list`,
   `test_v1_config_declares_the_default_location*`), el del catálogo v7
   histórico (`test_present_rel_paths_filters_by_location_and_status`) y los
   del propio test de terminología.
7. Docstrings obsoletos: `tests/test_metadata_coherence.py` cita
   `storage/library.py` → `storage/media_library.py`;
   `tests/test_ui_tolerancia.py` cita `tests/test_ui_locations.py` →
   `tests/test_ui_libraries.py`.

> Nota (2026-12-06): BSD `sed` no soporta `\b`; el barrido se hace con
> `perl -pi -e`. El barrido global está prohibido en ficheros con literales
> heredados (`test_config_persistence.py`, `test_current_behavior_v1.py`,
> `conftest.py`, `test_ui_arguments.py`): ahí el reemplazo es por líneas
> concretas. Un primer intento global corrompió `[library]` y
> `[[library.locations]]` de `test_config_persistence.py` y el import de
> `foto.ui.libraries` en `ui/window.py`; ambos se restauraron con
> `git checkout` y el patrón se restringió. Verificación de que ningún
> literal heredado quedó alterado: `git diff | grep
> '\[\[media_library\.'` → 0.

### [x] S2 — Test de regresión completo (2026-12-06)

1. `tests/test_media_library_terminology.py`: nuevos
   `RETIRED_IDENTIFIERS` (por concatenación, patrón del módulo):
   `indexed_library`, `_region_library`, `_library_from_environment`.
2. El docstring de `test_retired_identifiers_are_absent_from_source_and_tests`
   pasa a raw string y gana el epígrafe «Cierre (2026-12-06), definición
   operativa final del criterio 2 de § 5»: la lista completa de excepciones
   y el comando verificador de § 2. La familia «librar» se explicita
   (`canonical_library`, `other_libraries`, …).
3. Sin patrón nuevo para `\blibraries\b`: el módulo legítimo
   `foto.ui.libraries` lo matchearía (45 falsos positivos medidos); el
   atributo retirado se cubre con el renombrado de S1 y el grep del Cierre.
4. El test no usa Qt: los 4 tests del fichero siguen corriendo en 6 s.

### [x] S3 — Lectura completa de la documentación viva (2026-12-06)

1. README.md, `AGENT.md`, `docs/diseno-ui.md` y
   `src/foto/resources/ayuda.md` leídos de principio a fin: glosa de primera
   mención presente («la biblioteca (media library, directorio de fotos y
   vídeos a indexar)»), «ubicación» solo en sentido geográfico
   (`:sort location`, lugares) y ningún identificador en prosa que no exista
   en el código.
2. Términos prohibidos: 0 en los cuatro ficheros (comando de § 5.1).
3. Contrato de comandos intacto: `COMMANDS`, la tabla «Comandos» de
   `ayuda.md` y «Línea de comandos» de `docs/diseno-ui.md` coinciden en los
   dos sentidos (`tests/test_ui_documented_features.py`, en verde); 9 líneas
   con `:libraries` en los cinco ficheros; `:locations` solo en ADR-0000 y
   en la entrada fechada «Situación anterior» de ADR 0010.

### [x] S4 — Verificación de § 5 y cifras de § 4 (2026-12-06)

1. Suite completa: 1358 passed con el protocolo
   `QT_QPA_PLATFORM=offscreen` + GC desactivado. El segfault intermitente
   preexistente (GC del hilo principal frente al worker de SQLite,
   documentado en `prompts/indicador-actividad-ui.md` § 10) apareció en 5 de
   7 ejecuciones del día; siempre alrededor del 90 % (región
   `test_ui_two_phase_startup`), nunca atribuible a los cambios del cierre y
   resuelto al reintentar, como en las fases anteriores.
2. `uv run ruff check .`: All checks passed.
3. Cifras finales, contra la línea base del plan (§ 1 y § 4):

| Métrica | Línea base (2026-12-05) | Al cerrar |
| --- | ---: | ---: |
| «fototeca»/«fotovideoteca» en README, `AGENT.md`, `pyproject.toml`, `docs/diseno-ui.md`, `src/`, `tests/` | 115 líneas | **0** |
| «fototeca»/«fotovideoteca» en los ADR 0001–0011 | 68 líneas | **0** |
| Identificadores con `library` fuera de las excepciones | 319 apariciones y 65 identificadores | **0** (grep del Cierre) |
| Apariciones de `location*` en `src/`, `tests/`, `scripts/` | 1492 | 228 — todas históricas (DDL/migraciones v1–v7 y sus fixtures), geográficas o de lectores heredados |
| Versiones de configuración / esquema / formato | 2 / 7 / 1 | **3 / 10 / 2** |
| Tests | 1321 registrados | **1358 passed** |
| ADR reescritos con su situación anterior fechada | 0 de 11 | **11 de 11** |
| ADR 0012, dependencias nuevas, ficheros `locations*.py` | — | **0 / 0 / 0** |

4. Comprobaciones § 5.3 y § 5.4: `LATEST_CONFIG_VERSION = 3`,
   `SCHEMA_VERSION = 10` con `_migrate_to_v8/_migrate_to_v9/_migrate_to_v10`,
   `FORMAT_VERSION = 2` con `SUPPORTED_FORMAT_VERSIONS = (1, 2)`,
   `FOTO_MEDIA_LIBRARY` + `LEGACY_ENVIRONMENT_LIBRARY`, `--library` rechazado
   (`test_cli_rejects_the_retired_library_flag`), `ls docs/adr/` con 12
   ficheros (0000–0011).

### [x] S5 — Documentos de cierre y reporte (2026-12-06)

1. `docs/adr/0000-terminologia.md`: la viñeta «Pendientes» de las
   Consecuencias pasa a «Ejecutado», con la verificación final y la
   referencia al prompt de cierre.
2. `prompts/media-library-terminologia-por-adr.md`: la línea **Estado** de la
   cabecera pasa a «ejecutado», con la remisión a los prompts; el resto del
   informe no se toca (§ 9 del propio plan).
3. Este fichero queda como único registro de tareas del cierre. Sin commits
   ni pushes; los cambios quedan en el árbol a la espera de confirmación.

---

## 4. Fuera del alcance

- Las fases ya aplicadas: ninguna decisión, migración ni vigilancia anterior
  se retoca (las exclusiones del test de terminología de las fases se
  conservan tal cual).
- La familia `photo` conservada por N7 y el soporte de vídeo (Fase 6 del
  roadmap): revisión futura.
- Congelados: `.foto/`, `foto`, `FOTO_CONFIG`, `FOTO_METADATA`, nombres de
  producto de Apple, `:sort location`, literales de formatos antiguos,
  `tests/test_apple_library.py`, `tests/test_ui_load_photos.py`.
- Informes históricos de `prompts/` y `docs/` (solo se añade este prompt y se
  actualiza la línea de Estado del plan).
- Nuevas dependencias, commits, pushes o escritura en los originales de la
  biblioteca del dueño.

---

## 5. Definición de done

- [x] Grep del Cierre (`\blibrary\b` fuera de excepciones) en 0 sobre `src/`,
      `tests/` y `scripts/`.
- [x] Término prohibido en 0 fuera de ADR-0000 y sin ficheros con ese nombre
      en `docs/`; sin ADR 0012.
- [x] Contrato versionado íntegro: config v3, esquema v10, formato v2, con
      lectura heredada de v1/v2 y de `FOTO_LIBRARY`, y sin `--library`.
- [x] Test de regresión completo y con la definición operativa final en su
      docstring; `tests/test_ui_documented_features.py` en verde.
- [x] Suite completa en verde (1358 passed, protocolo offscreen + GC
      desactivado) y `uv run ruff check .` limpio.
- [x] «Pendientes» de ADR-0000 cerrado, «Estado» del plan actualizado y este
      reporte relleno; sin commits ni pushes.

---

## 6. Reporte de ejecución

**Tests:** sin tests nuevos (el cierre no añade comportamiento); la suite se
mantiene en **1358 passed** y `ruff` limpia. El test de regresión gana 3
identificadores vigilados y su docstring fija la definición operativa final.

**Cambios:** 37 ficheros (6 en `src/`, 28 en `tests/`, más
`docs/adr/0000-terminologia.md`, el plan por ADR y este prompt). Todos son
renombrados de identificadores, nombres de test y docstrings; ningún cambio
de comportamiento visible, de teclas, de comandos ni de esquema.

**Segfault intermitente:** 5 de 7 ejecuciones de la suite del día terminaron
en segfault (siempre hacia el 90 %); en verde en el reintento, como está
documentado desde las fases de indicador de actividad. Ruff limpio en todas.

**Desviaciones:** las registradas en las notas de S1 (BSD sed sin `\b`; un
intento global que corrompió literales heredados, restaurado con
`git checkout` antes de restringir el patrón; el patrón `\blibraries\b`
descartado del test por los 45 falsos positivos del módulo legítimo
`foto.ui.libraries`). **Sin commits ni pushes.**
