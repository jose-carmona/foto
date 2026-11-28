# Prompt — Ejecutar Fase B: widget de actividad en la barra de estado

> Prompt autocontenido y ejecutable por un agente. Cubre **solo** las tareas
> **B.1–B.4** del informe [`indicador-actividad-ui.md`](indicador-actividad-ui.md)
> (§§ 0, 1, 3 «Fase B», 4, 5, 6, 7 y 8). Parte de que D1–D6 están cerradas por
> el product owner (§ 6 del informe), de que D7 se adoptó y ejecutó en la Fase A
> y de que **D9 (110 ms por cuadrado) y D10 (detección de movimiento reducido)
> se cierran en este prompt** con las decisiones de § 2. D8 (agregación por
> lote/generación) y D11 (sin retardo de visibilidad) pertenecen a la Fase C:
> este prompt no las decide ni las implementa. **No reescribas el contrato:
> este prompt lo consume y lo extiende.**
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
| S1 | B.1: `ActivityIndicator` en `src/foto/ui/panels.py` | Hecho (2026-11-28) |
| S2 | B.2: integración en `StatusBar` (sin tocar textos ni prioridades) | Hecho (2026-11-28) |
| S3 | B.3: `reduced_motion_enabled()` en `src/foto/ui/theme.py` (D10) | Hecho (2026-11-28) |
| S4 | B.4: tests de UI y de detección de movimiento reducido | Hecho (2026-11-28) |
| S5 | Verificación de la suite, `ruff` y reporte | Hecho (2026-11-28) |

---

## 0. Misión

Estado medido partiendo del informe § 1 y del reporte de la Fase A
([`ejecutar-indicador-actividad-fase-a.md`](ejecutar-indicador-actividad-fase-a.md),
§ 6), verificado de nuevo en este árbol:

| Operación | Coste / valor medido | Dónde ocurre hoy |
| --- | ---: | --- |
| Tests colectados | 1263 | `QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q` |
| Módulo `ui/activity.py` | presente | `activity_phase` + `ActivityTracker` (Fase A) |
| Widget de actividad | 0 | no existe; `StatusBar` solo tiene `right_label` |
| Funciones de movimiento reducido en `ui/theme.py` | 0 | `rg -n 'reduced|motion' src/foto/ui/theme.py` |
| Pistas de movimiento reducido en Qt 6.12.0 | 0 | `QGuiApplication.styleHints()` solo expone `colorScheme*` |
| Fuentes que encienden el indicador | 0 | nadie llama todavía a `set_busy` |

Comando para reproducir la fila de Qt (sin modificar nada):

```sh
uv run python -c "import PySide6, os; os.environ.setdefault('QT_QPA_PLATFORM','offscreen'); from PySide6.QtWidgets import QApplication; from PySide6.QtGui import QGuiApplication; a=QApplication([]); print(PySide6.__version__, [m for m in dir(QGuiApplication.styleHints()) if 'motion' in m.lower() or 'anim' in m.lower()])"
```

**Objetivo de este prompt:** dejar creado y controlable un widget de cinco
cuadrados a la derecha de la barra de estado, con barrido ping-pong a 110 ms,
anchura reservada fija, glifo estático con movimiento reducido y nombre
accesible «trabajando», **sin cambiar ningún texto visible, recuento, tecla ni
la prioridad prompt > error > ayuda > recuento**. Al terminar la Fase B el
indicador existe y responde a `set_busy`, pero **todavía nadie lo enciende**:
conectar las cinco fuentes es la Fase C. No hay cambio visible en el arranque
porque el estado de ocupación sigue en `False`.

**Cifras de partida:** 1263 tests colectados. No hay bench en esta fase: la
latencia hasta el primer dibujo y el coste del `QTimer` del informe § 4 son
**hipótesis** que se medirán en C.6. Compara siempre contra el número real de
tests del árbol, no contra el 1254 del informe ni contra el 1263 de aquí si ha
cambiado.

---

## 1. Lectura obligatoria antes de tocar código

1. `AGENT.md` — reglas no negociables: originales intactos, sin Qt en
   `core/`/`storage/`, sin dependencias nuevas, sin `git commit`/`push` sin
   permiso, identificadores en inglés, docstrings y textos en español.
2. `README.md` — alcance, arquitectura y roadmap. Para cambios de UI, también
   `docs/diseno-ui.md`, en particular la subsección «Indicador de actividad»
   que la Fase A añadió tras «Apertura de la sesión» (§§ «Disciplina visual»,
   «Accesibilidad», «Lista de verificación» y «Pendiente»).
3. `prompts/indicador-actividad-ui.md` — §§ 0, 1, 3 (Fase B), 4, 5, 6 (D1–D11)
   y 7. Es el contrato; no lo edites.
4. `prompts/ejecutar-indicador-actividad-fase-a.md` — § 2 (API que consume:
   `activity_phase`, `ActivityTracker`, `transition_count`) y § 6 (reporte).
   **No reescribas** `src/foto/ui/activity.py` ni `tests/test_activity.py`.
5. `docs/adr/0011-arranque-progresivo.md` — contexto del arranque en dos fases.
   `docs/adr/0001-configuracion.md` — la configuración se lee fuera de la UI:
   por eso D10 no lee `config.toml` (ver § 2). **Ninguno se modifica.**
6. Código real, localizando por **nombre de función** (las líneas son una foto y
   pueden desplazarse):
   - `src/foto/ui/panels.py`: `StatusBar.__init__` (~469), `StatusBar.retheme`
     (~537), `StatusBar.refresh_right` (~690), `StatusBar._apply_message_text`
     (~607), `StatusBar.set_pinned` (~600), `StatusBar.show_message` (~664),
     `StatusBar.show_error` (~672), `StatusBar.set_help_mode` (~565),
     `StatusBar.set_counts` (~559) — las siete últimas **no se tocan**.
   - `src/foto/ui/theme.py`: `accent_color` (~120), `app_palette` (~129),
     `reapply_style` (~318) y `apply_theme` (~202) — patrón de token y de
     consulta única de preferencias del sistema; solo se añade una función.
   - `src/foto/ui/activity.py`: `activity_phase` (~8) — se consume, no se
     modifica.
   - `src/foto/ui/window.py`: `PhotoWindow.retheme` (~638) — confirma que
     `StatusBar.retheme` ya se llama al cambiar de tema; **no se toca**.
7. Tests de referencia: `tests/test_ui_status_bar.py` (fixture `qapp` con
   `QT_QPA_PLATFORM=offscreen`), `tests/test_ui_styles.py` (paletas clara y
   oscura y patrón de re-tematizado) y `tests/test_activity.py` (para no
   duplicar sus pruebas de fase).

Antes de modificar nada, comprueba el estado del repositorio y ejecuta la
verificación disponible:

```sh
git status --short
uv run pytest -q
uv run ruff check .
```

`prompts/indicador-actividad-ui.md`, `prompts/filtro-lenguaje-consultas.md` y
`prompts/ejecutar-indicador-actividad-fase-a.md` están sin seguimiento: son
ficheros del dueño, **no los modifiques** salvo este prompt, que se actualiza
como registro de tareas. Registra el total real de tests; no asumas que sigue
siendo 1263.

---

## 2. API que debe quedar al terminar

```python
# src/foto/ui/theme.py — única consulta de preferencia de movimiento
def reduced_motion_enabled() -> bool: ...

# src/foto/ui/panels.py — widget propio de la barra de estado
class ActivityIndicator(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None: ...
    def set_busy(self, busy: bool) -> None: ...
    def set_reduced_motion(self, reduced: bool) -> None: ...
    def retheme(self) -> None: ...

# StatusBar — extensión, sin cambiar firmas existentes
self.activity: ActivityIndicator
def set_busy(self, busy: bool) -> None: ...
```

**Decisiones cerradas en este prompt:**

- **D9 — velocidad:** `QTimer` a **110 ms** por cuadrado (≈1,1 s por ida,
  periodo 8 ⇒ ≈2,2 s por ciclo completo). Sin retardo de arranque ni de
  apagado (D11 sigue cerrado en «ninguno» y se verifica en C.6).
- **D10 — movimiento reducido:** `reduced_motion_enabled()` consulta una pista
  de Qt **solo si existe** (`getattr(hints, "reducedMotion", None)` y que sea
  `bool`); Qt 6.12.0/6.12.1 no expone esa pista, así que por defecto se usa la
  reserva explícita `FOTO_REDUCED_MOTION` (`1`, `true`, `yes`, `si`, `sí` →
  `True`; cualquier otro valor o ausencia → `False`). Sin dependencias nuevas
  (`os` es stdlib), sin `QSettings` y **sin leer `config.toml`** (ADR 0001): una
  preferencia de app en TOML es D-b y queda fuera de alcance.

**Invariantes del contrato:**

- `ActivityIndicator` usa `activity_phase` de `ui.activity` para elegir el
  cuadrado activo. Importa `accent_color` de `ui.theme`; no escribe colores
  literales. El cuadrado activo usa `accent_color(self, background)` sobre el
  fondo heredado de la barra (`QPalette.Window`, que `StatusBar` fija a
  `AlternateBase`); los demás usan `QPalette.Mid`.
- Geometría: cinco cuadrados de **6×6 px** separados **4 px** (46 px de contenido)
  con **48 px de anchura fija reservada** (`setFixedWidth(48)`), centrados
  verticalmente en los 28 px de `BAR_H`. La anchura no cambia entre ocupado y
  libre; el widget **no pinta nada** cuando `busy` es `False` (pintado
  condicional, sin `hide()`).
- El temporizador corre **solo** si `busy and not reduced_motion`. Con movimiento
  reducido se dibuja el patrón fijo `activity_phase(0)` (primer cuadrado en
  acento, resto apagados) y el temporizador está detenido. El estado no depende
  de la animación.
- `set_busy` y `set_reduced_motion` son idempotentes; al detener el temporizador
  reinician el tick a 0. Al pasar de `reduced=True` a `False` con `busy=True`,
  el temporizador arranca de nuevo.
- Nombre accesible **«trabajando»** y tooltip del mismo texto. No hay texto
  visible nuevo, ni tecla, ni comando, ni cambio de recuentos.
- `StatusBar.__init__` es el **único punto de consulta** de
  `reduced_motion_enabled()` y lo aplica una sola vez al construir el widget;
  `ActivityIndicator` nunca lo llama. `StatusBar.set_busy` solo delega;
  `StatusBar.retheme` añade `self.activity.retheme()` sin alterar el resto.
- `refresh_right`, `_apply_message_text`, `set_pinned`, `show_message`,
  `show_error`, `set_help_mode` y `set_counts` quedan **carácter a carácter**.
  `right_label` sigue gobernado por la prioridad prompt > error > ayuda >
  recuento; el indicador es un canal visual paralelo.

---

## 3. Tareas

### [x] S1 — B.1: `ActivityIndicator` en `src/foto/ui/panels.py` (2026-11-28)

1. Añade `QRect` a la importación de `PySide6.QtCore` y `accent_color` a la de
   `foto.ui.theme`. Importa `activity_phase` de `foto.ui.activity`. Define las
   constantes del widget en inglés (`SQUARES = 5`, `SQUARE_PX = 6`,
   `GAP_PX = 4`, `TICK_MS = 110`, `INDICATOR_W = 48`) cerca de `BAR_H`.
2. Declara `ActivityIndicator(QWidget)` **antes** de `StatusBar` con la API de
   § 2. En `__init__`: `setAccessibleName("trabajando")`,
   `setToolTip("trabajando")`, `setFixedWidth(INDICATOR_W)`,
   `setAttribute(Qt.WA_TransparentForMouseEvents, True)` y un `QTimer(self)` con
   `setInterval(TICK_MS)` conectado a un ranurado privado que incrementa el tick
   con periodo `2 * (SQUARES - 1)` y llama a `update()`. Estado inicial:
   `busy=False`, `reduced_motion=False`, `tick=0`.
3. `paintEvent`: si no hay trabajo, **retorna sin pintar** (fondo transparente,
   lo dibuja la barra). Si lo hay, calcula `phase = activity_phase(0)` con
   movimiento reducido y `activity_phase(self._tick)` en caso contrario;
   obtiene `accent = accent_color(self, self.palette().color(QPalette.Window))`
   y `off = self.palette().color(QPalette.Mid)`; con `QPainter(self)`,
   `setPen(Qt.NoPen)` y `setBrush`, dibuja los cinco `QRect` de 6×6 en
   `x = i * (SQUARE_PX + GAP_PX)` e `y = (BAR_H - SQUARE_PX) // 2`.
4. `set_busy`, `set_reduced_motion` y `retheme` según los invariantes de § 2:
   arrancar/detener el timer, reiniciar el tick al detenerlo y `update()` al
   cambiar cualquier estado. `retheme()` solo fuerza repintado: los colores se
   derivan de la paleta en cada `paintEvent`, sin QSS propio.
5. Verificación suelta:

   ```sh
   QT_QPA_PLATFORM=offscreen uv run pytest -q tests/test_ui_status_bar.py
   ```

   (los tests nuevos los añade S4; aquí solo comprueba que el módulo importa y
   que no hay regresiones en la barra).

> Nota: no crees un hilo nuevo, no añadas `QTimer.singleShot`, no uses
> `QPropertyAnimation`, no escribas colores literales y no cambies `BAR_H`.
> El widget vive en la barra; no sustituye a las miniaturas pendientes ni
> muestra un spinner en la rejilla.

> Nota (2026-11-28): además de `setFixedWidth(INDICATOR_W)` se añade un
> `sizeHint()` que devuelve `QSize(INDICATOR_W, BAR_H)`. Sin él, el `sizeHint()`
> de `QWidget` es `-1 × -1` y no se cumple la aseveración de S4 sobre
> `sizeHint().width() == 48`. Es solo geometría: no añade texto, colores ni QSS.

### [x] S2 — B.2: integración en `StatusBar` sin tocar el contrato de textos (2026-11-28)

1. En `StatusBar.__init__`, después de configurar `self.right_label`, crea
   `self.activity = ActivityIndicator(self)` y aplica
   `self.activity.set_reduced_motion(reduced_motion_enabled())` (S3; único
   punto de consulta). Añádelo al `QHBoxLayout` existente **justo después** de
   `layout.addWidget(self.right_label)`.
2. Añade `StatusBar.set_busy(self, busy: bool) -> None` que solo delega en
   `self.activity.set_busy(busy)`. En `StatusBar.retheme`, añade
   `self.activity.retheme()` junto a las llamadas existentes, sin reordenarlas.
3. **No toques** `refresh_right`, `_apply_message_text`, `set_pinned`,
   `show_message`, `show_error`, `set_help_mode`, `set_counts`, los márgenes ni
   el espaciado del layout. Comprueba con `git diff` que el diff de este archivo
   se limita a la importación, el widget nuevo, tres líneas en `__init__`, el
   método `set_busy` y una línea en `retheme`.
4. Comprueba que los cuatro textos de `right_label` siguen siendo exactamente
   `Tab completar · ↑ historial · Enter · Esc`, `Esc descartar`,
   `Esc/q cerrar` y el recuento (`N de M · fichero.jpg`), ahora también con
   `status.set_busy(True)` activo. Lo fija S4.

> Nota: el indicador se añade *después* de `right_label` para no alterar el
> orden de los widgets. No lo insertes antes ni le des `stretch`: la anchura
> reservada es fija y el recuento no debe desplazarse al encenderse.

### [x] S3 — B.3: `reduced_motion_enabled()` en `src/foto/ui/theme.py` (2026-11-28)

1. Añade `import os` (stdlib) y la función de § 2 con docstring en español que
   explique la decisión D10: pista de Qt si existe, reserva `FOTO_REDUCED_MOTION`
   en caso contrario, sin `config.toml` (ADR 0001) y sin dependencias nuevas.
2. Implementación: `app = QGuiApplication.instance()`; si hay app,
   `hints = app.styleHints()` y `hint = getattr(hints, "reducedMotion", None)`;
   si `isinstance(hint, bool)`, devuélvelo. Si no, lee
   `os.environ.get("FOTO_REDUCED_MOTION", "").strip().lower()` y devuelve
   `True` solo para `{"1", "true", "yes", "si", "sí"}`. Sin app, se usa también
   la reserva. No lances excepciones ni escribas en el entorno.
3. No añadas QSS, ni una plantilla nueva, ni una constante de tema: es una
   consulta de preferencia, no un color. No llames a esta función desde
   `ActivityIndicator` ni desde `apply_theme` (la llama `StatusBar.__init__`).
4. Verifica el helper con los tests de S4 antes de seguir.

> Nota: Qt 6.12.0 no expone `reducedMotion` en `QStyleHints` (comando de § 0);
> no inventes una pista ni adaptes `animationDuration` como sustituto. La
> rama de Qt se prueba con un objeto falso inyectado por `monkeypatch`, no
> parcheando Qt en el repositorio.

### [x] S4 — B.4: tests de UI y de movimiento reducido (2026-11-28)

Amplía `tests/test_ui_status_bar.py` (mismo fixture `qapp` de módulo). Fija al
menos estos casos, con nombres explícitos:

1. `test_activity_indicator_exists_with_fixed_width_and_accessible_name`:
   `status.activity` es un `QWidget`, `width() == 48` y `sizeHint().width() ==
   48`; `accessibleName() == "trabajando"` y `toolTip() == "trabajando"`.
2. `test_busy_starts_and_stops_the_timer`: localiza el `QTimer` con
   `status.activity.findChild(QTimer)`; arranca con `isActive() is False`,
   `status.set_busy(True)` lo activa, `status.set_busy(False)` lo detiene.
   Comprueba que el intervalo es `110` y que un segundo `set_busy(True)` no
   crea otro temporizador.
3. `test_idle_does_not_paint`: monkeypatch `foto.ui.panels.activity_phase` con
   un contador; `status.activity.repaint()` con `busy=False` no lo llama;
   después de `status.set_busy(True)`, `repaint()` lo llama una vez.
4. `test_reduced_motion_does_not_start_timer_and_keeps_fixed_pattern`: con
   `status.activity.set_reduced_motion(True)`, `status.set_busy(True)` deja el
   timer inactivo; el espía de `activity_phase` recibe el tick `0`;
   `set_reduced_motion(False)` con `busy=True` reactiva el temporizador.
5. `test_theme_preference_is_applied_once_at_construction`: monkeypatch
   `foto.ui.panels.reduced_motion_enabled` para devolver `True` **antes** de
   construir la barra; `status.set_busy(True)` no arranca el timer. Añade una
   aseveración de que el helper se llamó exactamente una vez.
6. `test_reduced_motion_enabled_uses_qt_hint_when_present`: monkeypatch
   `foto.ui.theme.QGuiApplication` con un objeto falso cuyo `instance()` expone
   `styleHints().reducedMotion = True`; el helper devuelve `True`.
   `test_reduced_motion_enabled_falls_back_to_environment`: sin pista de Qt,
   `monkeypatch.setenv("FOTO_REDUCED_MOTION", "1")` → `True`, `"0"` → `False`,
   variable ausente → `False`. Usa `monkeypatch.delenv(..., raising=False)`.
7. `test_right_texts_are_unchanged_while_busy`: para los cuatro modos
   (normal con recuento, error, ayuda, prompt de comando y de búsqueda) fija
   `set_busy(True)` y compara `right_label.text()` con los textos exactos del
   contrato citados en S2. Añade también los textos del área izquierda de
   `_apply_message_text` con `busy=True` para confirmar que la prioridad no
   cambió.
8. `test_busy_does_not_move_right_label`: con `status.show()` y
   `qapp.processEvents()`, guarda `right_label.geometry()` y la de
   `status.activity`; llama a `set_busy(True)`, repite `processEvents()` y
   compara ambas geometrías. La anchura del indicador tampoco cambia.
9. `test_retheme_delegates_to_activity`: monkeypatch `status.activity.retheme`
   con un espía, llama a `status.retheme()` y comprueba una sola llamada, sin
   que cambien los textos ni el stylesheet de `status.prompt`.
10. Verifica el fichero suelto y después la suite completa:

    ```sh
    QT_QPA_PLATFORM=offscreen uv run pytest -q tests/test_ui_status_bar.py
    uv run pytest -q
    uv run ruff check .
    ```

> Nota: no pruebes tokens `"catalog"`, `"populate"`, `"thumbnails"`,
> `"viewer"` ni `"filter"`: eso es la Fase C. Tampoco pruebes latencia ni fps:
> el contador de transiciones y el banco del informe § 4 se usan en C.6.

> Nota (2026-11-28): Qt no ejecuta `paintEvent` en un widget oculto, así que
> los dos tests del espía de `activity_phase` hacen `status.show()` y
> `qapp.processEvents()` antes de `repaint()`, y `status.hide()` al terminar.
> Es un detalle del banco, no un cambio de comportamiento del widget.

### [x] S5 — Verificación y reporte (2026-11-28)

1. Ejecuta desde la raíz del repo:

   ```sh
   git status --short
   git diff --stat
   uv run pytest -q
   uv run ruff check .
   ```

2. Comprueba: suite completa en verde con el total real de tests (1263 previos
   más los nuevos, o el total que haya), `ruff` limpio, y que los únicos
   ficheros modificados son `src/foto/ui/panels.py`, `src/foto/ui/theme.py` y
   `tests/test_ui_status_bar.py`, más este prompt como registro. Confirma que
   `src/foto/ui/activity.py`, `tests/test_activity.py`,
   `docs/diseno-ui.md` y los ADRs siguen intactos.
3. Rellena § 6 con tests nuevos, total real de la suite, resultado de `ruff`,
   el diff de `panels.py` y `theme.py`, y las desviaciones. **No hagas commit ni
   push.**

> Nota: si una verificación falla, marca la tarea como no cerrada y corrígela
> antes de continuar; no reordenes ni borres tareas del resumen.

> Nota (2026-11-28): algunas ejecuciones de la suite abortaron con un
> *segfault* en `test_ui_two_phase_startup.py` (GC del hilo principal mientras
> el worker consulta SQLite), tanto con `offscreen` como sin él. Se reprodujo
> también sobre el árbol pristine de `HEAD` (sin estos cambios), así que es
> inestabilidad previa del entorno, no una regresión de Fase B. La ejecución
> exigida, `uv run pytest -q`, se repitió completa en verde (1273 tests), lo
> mismo que `uv run ruff check .`.

---

## 4. Fuera del alcance de este prompt

- **Fase A** (`A.1`–`A.3`): no reescribas `activity.py`, `tests/test_activity.py`
  ni `docs/diseno-ui.md`; solo consumes su contrato.
- **Fase C** (`C.1`–`C.6`): conexión de las cinco fuentes, tokens `"catalog"`,
  `"populate"`, `"thumbnails"`, `"viewer"` y `"filter"`, agregación D8 y
  medición del contador de transiciones. Aquí nadie llama todavía a `set_busy`.
- **Fase D** (D-a retardo mínimo, D-b preferencia en app, D-c patrón por tipo):
  refinamientos condicionados, sin autorización.
- Decisiones D8 y D11: no se cierran ni se implementan aquí; D9 y D10 sí.
- Cambios en `app.py`, `window.py`, `canvas.py`, `thumbnails.py`, `grid.py`,
  `help.py`, `locations.py` ni en ningún módulo que no sea `panels.py`,
  `theme.py` y el test indicado.
- Cambios de esquema, migraciones, ADRs, `README.md`, `AGENT.md`, ayuda
  integrada, tablas de comandos, teclas, textos visibles, recuentos ni
  prioridad de mensajes.
- Modificar `prompts/filtro-lenguaje-consultas.md` ni
  `prompts/indicador-actividad-ui.md`: ambos quedan intactos.
- Lectura de `config.toml` desde la UI, `QSettings`, nuevas dependencias,
  commits, pushes, cambios de configuración de git o escritura en los
  originales de la fototeca del dueño.

---

## 5. Definición de done

- [ ] `ActivityIndicator` en `panels.py`: cinco cuadrados de 6×6 px separados
      4 px, 48 px de anchura fija, barrido ping-pong con `activity_phase` a
      110 ms, colores de `theme.accent_color` y `QPalette.Mid`, sin texto
      visible, sin QSS propio y sin pintar cuando está libre.
- [ ] `reduced_motion_enabled()` en `theme.py`: pista de Qt si existe, reserva
      `FOTO_REDUCED_MOTION`, sin `config.toml` ni dependencias nuevas; con
      movimiento reducido el timer no corre y se dibuja `activity_phase(0)`.
- [ ] `StatusBar` integra el widget después de `right_label`, delega
      `set_busy`, llama a `retheme` y consulta la preferencia una sola vez;
      `refresh_right`, `_apply_message_text` y el resto de textos intactos.
- [ ] Tests nuevos en `tests/test_ui_status_bar.py` que cubren timer,
      idempotencia, pintado condicional, patrón estático, geometría estable,
      nombres accesibles, delegación de `retheme`, helper de tema y los cuatro
      modos de texto con `busy=True`.
- [ ] Suite completa en verde con el total real de tests y
      `uv run ruff check .` limpio.
- [ ] § 6 rellenado; sin commits ni pushes y sin ficheros nuevos en el repo
      aparte de los indicados.

---

## 6. Reporte de ejecución (rellenar al terminar)

**Tests nuevos:** 10 (`tests/test_ui_status_bar.py`: existencia del widget con
anchura y nombres accesibles; arranque/parada del timer a 110 ms e idempotencia;
pintado condicional con espía de `activity_phase`; patrón fijo y timer detenido
con movimiento reducido; consulta única de la preferencia al construir; rama de
pista de Qt falsa; reserva `FOTO_REDUCED_MOTION` —incluidos `sí`, mayúsculas,
espacios, ausencia de app y valores falsos—; los textos de los cuatro modos y la
prioridad izquierda con `busy=True`; geometría estable de `right_label` y del
indicador; delegación de `retheme` sin cambiar textos ni stylesheet).
**Suite completa:** 1273 passed (los 1263 previos siguen en verde; colectación
verificada con `pytest --collect-only -q`). **`uv run ruff check .`:** limpio
(`All checks passed!`).

| Ítem verificado | Resultado |
| --- | --- |
| Diff de `src/foto/ui/panels.py` | Solo importación de `QRect`/`QSize`, `activity_phase`, `accent_color` y `reduced_motion_enabled`, cinco constantes, `ActivityIndicator`, tres líneas en `__init__`, `set_busy` y una línea en `retheme`. Los siete métodos protegidos quedan carácter a carácter. |
| Diff de `src/foto/ui/theme.py` | Solo `import os` y `reduced_motion_enabled` junto a `accent_color`. |
| Geometría y textos con `busy=True` | `right_label` conserva posición y ancho; indicador de 48 px fijos. Textos exactos: `3 de 10 · una.jpg`, `Esc descartar`, `Esc/q cerrar`, `Tab completar · ↑ historial · Enter · Esc` y `3 de 10 · Enter · Esc`; prioridad izquierda error > mensaje > ayuda > fijado intacta. |
| Timer y patrón estático | `QTimer` de 110 ms, único hijo del widget; arranca con `set_busy(True)` y se detiene con `set_busy(False)`; sin movimiento reducido el espía recibe `activity_phase(tick)`, con él recibe `activity_phase(0)` y el timer no arranca; al reactivar movimiento vuelve a arrancar. |
| D10 (Qt / entorno) | Confirmado Qt 6.12.0 sin pista `reducedMotion`; con pista falsa `True`/`False` gana la pista; sin pista gana `FOTO_REDUCED_MOTION` (`1`, `true`, `yes`, `si`, `sí`, con espacios y mayúsculas → `True`; `0`/ausente → `False`); sin app se usa también la reserva. |
| Ficheros modificados | `src/foto/ui/panels.py`, `src/foto/ui/theme.py`, `tests/test_ui_status_bar.py`, este prompt. `src/foto/ui/activity.py`, `tests/test_activity.py`, `docs/diseno-ui.md` y los ADRs siguen intactos; `prompts/indicador-actividad-ui.md`, `prompts/filtro-lenguaje-consultas.md` y `prompts/ejecutar-indicador-actividad-fase-a.md` no se tocan. |

**Sin bench en la Fase B:** el widget existe y se controla, pero ninguna fuente
lo enciende todavía. La latencia hasta el primer dibujo, el coste del temporizador
y el contador de transiciones se miden en C.6 contra las cifras del informe § 4;
las hipótesis de ese apartado no se dan por verificadas aquí.

**Desviaciones:** las registradas en las notas `[x]` de S1–S5. En resumen: se
añade `sizeHint()` para cumplir la aseveración de anchura de S4 (Qt devuelve
`-1` sin él), y los tests del espía muestran la barra antes de `repaint()`
porque Qt no pinta widgets ocultos. Durante la verificación aparecieron
*segfaults* intermitentes en `tests/test_ui_two_phase_startup.py` (GC del hilo
principal frente al worker de SQLite); se reprodujeron también en el árbol
pristine de `HEAD`, así que son inestabilidad previa del entorno. La ejecución
requerida `uv run pytest -q` se repitió completa en verde con 1273 tests.
**Sin commits ni pushes.**
