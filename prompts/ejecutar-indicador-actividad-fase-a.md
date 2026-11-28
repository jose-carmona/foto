# Prompt — Ejecutar Fase A: contrato y registrador de actividad

> Prompt autocontenido y ejecutable por un agente. Cubre **solo** las tareas
> **A.1–A.3** del informe [`indicador-actividad-ui.md`](indicador-actividad-ui.md)
> (§§ 0, 3 «Fase A», 4, 5, 6 y 8). Parte de que D1–D6 están cerradas por el
> product owner (§ 6 del informe) y de que se adopta la recomendación **D7**
> (conjunto de tokens con transiciones 0↔1, no un contador entero). D8–D11 no
> afectan a A.1–A.3 y quedan para los prompts de las fases B y C: este prompt no
> las decide ni las implementa. **No reescribas ese contrato: este prompt lo
> consume y lo extiende.**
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
| S1 | A.1: enmienda de `docs/diseno-ui.md` (contrato, sin código) | Hecho (2026-11-28) |
| S2 | A.2: `src/foto/ui/activity.py` (`activity_phase` + `ActivityTracker`) | Hecho (2026-11-28) |
| S3 | A.3: `tests/test_activity.py` | Hecho (2026-11-28) |
| S4 | Verificación de la suite y reporte | Hecho (2026-11-28) |

---

## 0. Misión

Estado medido en el informe § 1 (árbol `6cbd7de`, sin perfilado de UI):

| Operación | Coste / valor medido | Dónde ocurre hoy |
| --- | ---: | --- |
| Tests colectados | 1254 | `pytest --collect-only -q`, `offscreen` |
| Bool de estado de carga | 1 | `PhotoWindow.__init__` (`_library_loading`) |
| Widgets que muestran estado de carga | 2 | `StatusBar.set_pinned` y el estado vacío de la rejilla |
| Fuentes de trabajo en fondo identificadas | 5 | worker del catálogo, populate, miniaturas, decodificación del visor, futura recarga por filtro |
| Lugares donde consultar «¿queda trabajo?» | 0 | no existe estado agregado |
| Funciones de movimiento reducido en `ui/theme.py` | 0 | `rg -n 'reduced|movement' src/foto/ui/theme.py` |

**Objetivo de este prompt:** dejar enmendado el contrato de diseño y creado un
registrador de ocupación por tokens con transiciones observables, **sin ningún
cambio visible**: mismos textos fijados, mismos recuentos, misma prioridad
prompt > error > ayuda > recuento y mismas teclas. Al terminar la Fase A no hay
indicador en pantalla ni nadie que encienda el registrador: eso son las fases B
y C.

**Cifras de partida:** 1254 tests colectados. No hay bench en esta fase: las
cifras de latencia y de fps del informe § 4 son **hipótesis** y se medirán en la
Fase C (C.6). Lo que S2 introduce es el **contador de transiciones** que § 4 y
C.6 exigen; en S3 se comprueba su exactitud, no su rendimiento. Compara siempre
contra el número real de tests del árbol, no contra el 1254 del informe.

---

## 1. Lectura obligatoria antes de tocar código

1. `AGENT.md` — reglas no negociables: originales intactos, sin Qt en
   `core/`/`storage/`, sin dependencias nuevas, sin `git commit`/`push` sin
   permiso, identificadores en inglés, docstrings y textos en español.
2. `README.md` — alcance, arquitectura y roadmap. Para cambios de UI, también
   `docs/diseno-ui.md`.
3. `prompts/indicador-actividad-ui.md` — §§ 0, 3 (Fase A), 4, 5, 6 (D1–D7) y 8.
   Es el contrato; no lo edites.
4. `docs/adr/0011-arranque-progresivo.md` — contexto del arranque en dos fases.
   **No se modifica** en este prompt.
5. `docs/diseno-ui.md` — secciones «Apertura de la sesión», «Disciplina visual»,
   «Accesibilidad», «Lista de verificación» y «Pendiente», que son exactamente
   las que S1 enmienda. Sin tocar ADRs, `README.md` ni
   `src/foto/resources/ayuda.md`.
6. Código real, localizando por **nombre de función** (las líneas son una foto y
   pueden desplazarse):
   - `src/foto/ui/panels.py`: `StatusBar.__init__`, `StatusBar.refresh_right`,
     `StatusBar._apply_message_text`, `StatusBar.set_pinned` — solo para confirmar
     que **no se tocan**.
   - `src/foto/ui/window.py`: `PhotoWindow.set_library_loading` — ídem.
   - `tests/test_presentation.py`: `_PURE_SOURCES` — para confirmar que
     `activity.py` **no** se añade a esa tupla.
7. Tests de referencia: `tests/test_ui_status_bar.py` (fixture `qapp` con
   `QT_QPA_PLATFORM=offscreen`) y `tests/test_presentation.py` (patrón de tests
   puros).

Antes de modificar nada, comprueba el estado del repositorio y ejecuta la
verificación disponible:

```sh
git status --short
uv run pytest -q
uv run ruff check .
```

`prompts/filtro-lenguaje-consultas.md` y `prompts/indicador-actividad-ui.md`
están sin seguimiento: son ficheros del dueño, **no los modifiques**. Registra
el total real de tests; no asumas que sigue siendo 1254.

---

## 2. API que debe quedar al terminar

```python
# src/foto/ui/activity.py — contrato de ocupación; solo QtCore
from __future__ import annotations

from PySide6.QtCore import QObject, Signal

def activity_phase(tick: int, squares: int = 5) -> int: ...
# 0, 1, 2, 3, 4, 3, 2, 1, 0, ...  (barrido ping-pong, periodo 8)

class ActivityTracker(QObject):
    busy_changed = Signal(bool)

    def begin(self, token: str) -> None: ...
    def end(self, token: str) -> None: ...
    def clear(self) -> None: ...

    @property
    def active(self) -> frozenset[str]: ...
    @property
    def transition_count(self) -> int: ...
```

**Invariantes del contrato:**

- `activity_phase` es puro: `squares - 1 - abs((tick % (2 * (squares - 1))) -
  (squares - 1))` para `squares >= 2`; con `squares == 1` devuelve `0` y con
  `squares < 1` levanta `ValueError`. `tick` negativo se trata por su módulo,
  sin errores. No necesita `QApplication`.
- `ActivityTracker` guarda un **conjunto** de tokens por instancia, nunca un
  entero global: `begin(token)` es idempotente; `end(token)` desconocido no hace
  nada; `clear()` libera todo y es idempotente.
- `busy_changed` se emite **solo** en las transiciones 0↔1: `True` cuando el
  conjunto pasa de vacío a no vacío, `False` cuando pasa de no vacío a vacío.
  Nunca se emite al añadir un token segundo, ni al quitar uno cuando quedan
  otros, ni al llamar a `clear()` sobre un conjunto vacío.
- `transition_count` cuenta esas emisiones y solo esas; empieza a `0` y se
  incrementa una vez por transición. Es el contador que exige el informe § 4 y
  que C.6 usará para medir parpadeo.
- `active` devuelve una instantánea inmutable (`frozenset`), no el conjunto
  interno mutable.
- El módulo importa **solo** `PySide6.QtCore` (`QObject`, `Signal`). No crea
  `QTimer`, no conoce `StatusBar` ni ninguna fuente de trabajo, y no añade
  dependencias. No se añade a `_PURE_SOURCES` en `tests/test_presentation.py`:
  el tracker es un `QObject`, aunque la lógica de fase sea pura.

---

## 3. Tareas

### [x] S1 — A.1: enmienda de `docs/diseno-ui.md` (2026-11-28)

1. Aplica **solo** estos cinco reemplazos, conservando el resto de cada párrafo
   carácter a carácter:

   | Sección | Texto actual | Texto resultante |
   | --- | --- | --- |
   | «Apertura de la sesión» (arranque progresivo) | `en el estado vacío (sin spinner ni animación) y la barra lo repite` | `en el estado vacío (ver «Indicador de actividad») y la barra lo repite` |
   | «Disciplina visual» | `Nada de animaciones en el cambio de foto. Los overlays…` | `Nada de animaciones en el cambio de foto, salvo el indicador de actividad de la barra de estado, que es continuo y no bloqueante. Los overlays…` |
   | «Accesibilidad» | `- Sin dependencia de animación, «hover» ni gestos.` (en el documento, `hover` va entre comillas invertidas) | `- Sin dependencia de animación para entender un estado: con movimiento reducido, el indicador queda como glifo estático. Sin dependencia de «hover» ni gestos.` (mismo formato de comillas invertidas) |
   | «Lista de verificación» | `- [ ] No se bloquea el hilo de UI ni se muestra un spinner bloqueante.` | `- [ ] No se bloquea el hilo de UI ni se muestra un spinner bloqueante; el indicador de actividad de la barra es indeterminado y no bloqueante.` |
   | «Pendiente» | `- Elegir el mecanismo de movimiento reducido (preferencia de la app, del sistema o ambos) al implementar la capa de tema.` | Tacha esa línea y añade `(cerrado en D2: glifo estático; el mecanismo de detección se cierra en la Fase B, D10, § 6 del informe).` |

2. Añade una subsección nueva `### Indicador de actividad` **justo después** de
   `### Apertura de la sesión` y antes de `### Panel de ubicaciones`. Redacta el
   contrato, no la implementación:
   - cinco cuadrados pequeños a la derecha de la barra de estado, junto a los
     recuentos, con barrido ping-pong indeterminado y continuo;
   - se enciende mientras haya trabajo en fondo y se apaga en cuanto cese,
     también en error y cancelación; no añade texto visible, no desplaza los
     recuentos ni altera la prioridad de mensajes;
   - fuentes acordadas: worker del catálogo, populate por lotes, miniaturas,
     decodificación del visor y, por contrato, futura recarga por filtro;
   - con movimiento reducido se muestra solo el glifo estático: el estado no
     depende de la animación;
   - el estado agregado vive en `src/foto/ui/activity.py` (`ActivityTracker`);
     el widget y la conexión de fuentes se describen en las fases B y C.

3. Verifica con `git diff -- docs/diseno-ui.md` que el diff contiene **únicamente**
   esos cinco reemplazos y la subsección nueva. No cambies ayuda, tablas de
   comandos, teclas, ADRs ni `README.md`.

> Nota: la excepción es un indicador **no bloqueante** en la barra, no un spinner
> en la rejilla ni una animación al cambiar de foto. No añadas teclas ni
> comandos nuevos.

### [x] S2 — A.2: `src/foto/ui/activity.py` (2026-11-28)

1. Crea el módulo con la API de § 2. Define `activity_phase` con la fórmula del
   barrido y sus validaciones; sin Qt en la función, sin estado global.
2. Implementa `ActivityTracker` con un `set[str]` privado por instancia:
   `begin` añade y emite `True` solo si el conjunto estaba vacío; `end` descarta
   tokens desconocidos y emite `False` solo si el conjunto queda vacío;
   `clear()` vacía y emite `False` solo si había tokens. Incrementa
   `transition_count` exactamente en cada emisión.
3. Docstrings en español y type hints en todas las funciones públicas;
   identificadores en inglés. Sin `QTimer`, sin `QApplication` en el módulo y
   sin importar `panels`, `window`, `app` ni `thumbnails`.
4. Verificación: la Ejecuta S3; no hay bench ni medición de rendimiento en esta
   fase.

> Nota: no edites `tests/test_presentation.py` ni su tupla `_PURE_SOURCES`:
> `activity.py` importa `QtCore` y por eso no es un módulo puro a efectos de ese
> guardián. No conectes nada a `StatusBar` todavía.

### [x] S3 — A.3: `tests/test_activity.py` (2026-11-28)

1. Crea el fichero con un fixture `qapp` de módulo con
   `os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")`, igual que
   `tests/test_ui_status_bar.py`. Los tests de `activity_phase` van **antes** y
   no llaman a `QApplication`.
2. Fija al menos estos casos:
   - `test_activity_phase_ping_pong_sequence`: `range(9)` produce
     `[0, 1, 2, 3, 4, 3, 2, 1, 0]` (sin `QApplication`).
   - `test_activity_phase_is_periodic`: `phase(t) == phase(t + 8)` para varios
     `t`, incluido uno mayor que un periodo.
   - `test_activity_phase_custom_squares_y_limites`: con `squares=3` produce
     `[0, 1, 2, 1, 0]`; `squares=1` devuelve `0`; `squares=0` levanta
     `ValueError`.
   - `test_begin_is_idempotent`: dos `begin("catalog")` dejan `active ==
     frozenset({"catalog"})` y `transition_count == 1`.
   - `test_end_unknown_token_is_noop`: sobre tracker vacío y sobre tracker con
     tokens, no cambia `active`, no emite ni incrementa el contador.
   - `test_busy_changed_only_on_zero_to_one`: captura la lista de emisiones para
     `begin("a")`, `begin("b")`, `end("a")`, `end("b")`; resultado exacto
     `[True, False]` y `transition_count == 2`.
   - `test_clear_releases_all_tokens`: con `"populate"` y `"viewer"` activos,
     `clear()` deja `active` vacío, emite un solo `False` y el contador pasa de
     `1` a `2`; un segundo `clear()` no emite nada.
   - `test_active_is_immutable_snapshot`: el valor devuelto es `frozenset` y no
     altera el estado interno tras operaciones posteriores.
3. Verifica el fichero suelto antes de seguir:

   ```sh
   QT_QPA_PLATFORM=offscreen uv run pytest -q tests/test_activity.py
   ```

> Nota: no pruebes el widget, el temporizador ni la barra de estado: eso es la
> Fase B. Aquí solo se prueba el contrato puro y el registrador.

### [x] S4 — Verificación y reporte (2026-11-28)

1. Ejecuta desde la raíz del repo:

   ```sh
   git status --short
   git diff --stat
   uv run pytest -q
   uv run ruff check .
   ```

2. Comprueba: suite completa en verde con los tests nuevos (1254 previos más
   los añadidos, o el total real si ha cambiado), `ruff` limpio, y que los únicos
   ficheros nuevos son `src/foto/ui/activity.py` y `tests/test_activity.py`, con
   `docs/diseno-ui.md` modificado solo como indica S1.
3. Rellena § 6 con tests nuevos, total real de la suite, resultado de `ruff`, el
   diff del documento de diseño y las desviaciones. **No hagas commit ni push.**

> Nota: si una verificación falla, marca la tarea como no cerrada y corrígela
> antes de continuar; no reordenes ni borres tareas del resumen.

---

## 4. Fuera del alcance de este prompt

- **Fase B** (`B.1`–`B.4`): `ActivityIndicator`, su `QTimer`, la integración en
  `StatusBar`, `reduced_motion_enabled()` en `ui/theme.py` y los tests de UI.
- **Fase C** (`C.1`–`C.6`): conexión de las cinco fuentes, tokens `"catalog"`,
  `"populate"`, `"thumbnails"`, `"viewer"` y `"filter"`, agregación D8 y
  medición del contador de transiciones.
- **Fase D** (D-a, D-b, D-c): refinamientos condicionados, sin autorización.
- Decisiones D8–D11: no se cierran ni se implementan aquí.
- Cambios en `panels.py`, `window.py`, `app.py`, `thumbnails.py`, `canvas.py` ni
  en ningún otro módulo que no sea `ui/activity.py`.
- Cambios de esquema, migraciones, ADRs, `README.md`, `AGENT.md`, ayuda
  integrada, tablas de comandos, teclas, textos visibles ni recuentos.
- Modificar `prompts/filtro-lenguaje-consultas.md` ni
  `prompts/indicador-actividad-ui.md`: ambos quedan intactos.
- Añadir `activity.py` a `_PURE_SOURCES` en `tests/test_presentation.py`.
- Nuevas dependencias, commits, pushes, cambios de configuración de git o
  escritura en los originales de la fototeca del dueño.

---

## 5. Definición de done

- [ ] `docs/diseno-ui.md` enmendado solo con los cinco reemplazos de S1 y la
      subsección «Indicador de actividad»; sin texto visible nuevo, teclas ni
      comandos nuevos.
- [ ] `src/foto/ui/activity.py` con `activity_phase` puro y `ActivityTracker` con
      conjunto de tokens, emisiones 0↔1 y `transition_count`; sin Qt más allá de
      `QtCore`, sin `QTimer` y sin conexiones a la UI.
- [ ] `tests/test_activity.py` cubre barrido, periodos, límites, idempotencia,
      tokens desconocidos, transiciones exactas y `clear()`; los tests puros no
      crean `QApplication`.
- [ ] Suite completa en verde con el total real de tests y
      `uv run ruff check .` limpio.
- [ ] § 6 rellenado; sin commits ni pushes y sin ficheros nuevos en el repo
      aparte de los dos indicados.

---

## 6. Reporte de ejecución (rellenar al terminar)

**Tests nuevos:** 9 (`tests/test_activity.py`: barrido y periodos de
`activity_phase`, con límites y tick negativo; idempotencia de `begin`; `end`
desconocido; transiciones exactas; `clear()`; instantánea de `active` y
ausencia de estado compartido entre instancias). **Suite completa:** 1263
passed (los 1254 previos siguen en verde; colectación verificada con
`pytest --collect-only -q`). **`uv run ruff check .`:** limpio
(`All checks passed!`).

| Ítem verificado | Resultado |
| --- | --- |
| Cinco reemplazos en `docs/diseno-ui.md` | Confirmado con `git diff -- docs/diseno-ui.md`: solo los cinco reemplazos y la subsección nueva. |
| Subsección «Indicador de actividad» | Confirmado: insertada tras «Apertura de la sesión» y antes de «Panel de ubicaciones». |
| `activity_phase` (barrido, periodo, límites) | Confirmado: `[0,1,2,3,4,3,2,1,0]`, periodo 8, `squares=3`, `squares=1`, `squares=0` → `ValueError`; sin `QApplication`. |
| `ActivityTracker` (tokens, emisiones, contador, `clear()`) | Confirmado: emisiones exactas `[True, False]`, contador 2, `clear()` idempotente, `active` inmutable y sin tokens compartidos. |
| Ficheros nuevos en el repo | `src/foto/ui/activity.py`, `tests/test_activity.py` |

**Sin bench en la Fase A:** el contador de transiciones queda disponible para
la medición de C.6; las hipótesis de latencia del informe § 4 no se verifican
aquí.

**Desviaciones:** ninguna; no hay notas `[x]` de desviación en S1–S4. Los tres
ficheros `prompts/*.md` ya estaban sin seguimiento en la línea base (ficheros
del dueño): `prompts/indicador-actividad-ui.md` y
`prompts/filtro-lenguaje-consultas.md` no se han tocado, y este prompt solo se
ha actualizado como registro de tareas. El único fichero modificado del árbol
es `docs/diseno-ui.md`, con el diff indicado en S1. **Sin commits ni pushes.**
