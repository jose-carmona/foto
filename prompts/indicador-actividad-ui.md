# Informe — Indicador de actividad en segundo plano en la UI

> **Plantilla de investigación y planificación.** Este documento **no ejecuta
> código**: produce evidencia, decisiones y un plan concreto que un prompt de
> ejecución (`_plantilla-ejecucion.md`) convertirá en tareas. Leer `AGENT.md` y
> `README.md` antes de empezar.

- **Fecha:** 2026-11-28
- **Ámbito:** `src/foto/ui/{panels,window,canvas,thumbnails,theme,app}.py`,
  `docs/diseno-ui.md`, `tests/test_ui_*.py`, `AGENT.md` y, solo como contexto de
  trabajo posterior, `prompts/filtro-lenguaje-consultas.md` (estado del árbol
  `6cbd7de`, 2026-11-27).
- **Estado:** **cerrado (2026-11-29)**. Fases A, B y C ejecutadas y verificadas
  (commits `3d7836d`, `8d0adb7` y `c035f66`; detalle en § 10). La Fase D sigue
  sin autorizar. El trabajo posterior del § 8, paso 5, está ejecutado.
- **Objetivo:** mostrar, a la derecha de la barra de estado, un indicador de
  cinco cuadrados pequeños con un barrido de ida y vuelta —«coche
  fantástico»— mientras exista trabajo en segundo plano que impida que la UI
  esté disponible al 100 %; ocultarlo en cuanto ese trabajo cese, también en
  error y cancelación. Con movimiento reducido, mostrar solo el glifo estático.
  Umbral propuesto: **una** transición de apagado→encendido por fuente de
  trabajo y **ninguna** transición espuria al cancelar o al fallar (medible con
  un contador de transiciones del registrador).
- **Relacionado:** `docs/diseno-ui.md` (§§ «Disciplina visual», «Arranque de la
  sesión», «Rendimiento percibido», «Accesibilidad» y «Pendiente»), ADR 0011
  (arranque progresivo), `prompts/filtro-lenguaje-consultas.md` (P10 y C.4,
  **trabajo posterior**), `prompts/_plantilla-investigacion-planificacion.md` y
  `prompts/_plantilla-ejecucion.md`.

> **Reglas de este tipo de prompt:** distinguir siempre lo **medido** de la
> **hipótesis** y de la **propuesta**; toda cifra lleva un comando reproducible
> y las decisiones pendientes llevan recomendación. Sin tocar originales ni la
> fototeca del dueño, sin dependencias nuevas, sin commits ni pushes.

---

## 0. Misión / resumen ejecutivo

Hoy el único feedback de «la UI está ocupada» es de texto:
`MainWindow.__init__` fija «cargando el catálogo…» en la barra y
`PhotoWindow.set_library_loading` muestra «Cargando el catálogo…» en el estado
vacío, ambos gobernados por un booleano (`_library_loading`). El resto del
trabajo en fondo —populate por lotes, miniaturas, decodificación del original y
la futura recarga por filtro— no tiene estado compartido: se manifiesta como
huecos neutros, ausencia de imagen o texto efímero distinto. No hay un único
lugar donde preguntar «¿queda trabajo pendiente?», y por eso no se puede
encender ni apagar un indicador con garantías.

Se propone un **registrador de ocupación por tokens** en la capa de UI y un
**único widget** en la barra de estado que lo observa. El widget dibuja cinco
cuadrados; el cuadrado activo se desplaza de izquierda a derecha y vuelve
(barrido ping-pong) mientras haya tokens, y el widget deja de dibujar cuando la
lista se vacía. No añade texto visible, no toca los recuentos ni la prioridad de
mensajes de `StatusBar`, y no introduce dependencias.

La petición contradice reglas vigentes de `docs/diseno-ui.md` («sin spinner ni
animación», «sin dependencia de animación», «nada de animaciones en el cambio de
foto»). La decisión tomada es **enmendar el documento de diseño** en la Fase A,
antes de escribir código, y dejar constancia de la excepción: el indicador es
**no bloqueante e indeterminado**; la regla prohibía el spinner *bloqueante* en
la rejilla, no una señal de ocupación en la barra.

| ID | Hallazgo / palanca | Tipo | Prioridad | Esfuerzo | Riesgo |
| --- | --- | --- | --- | --- | --- |
| A1 | No existe registro central de trabajo en fondo: `_library_loading` es un bool y `StatusBar.set_pinned` un texto, sin relación entre sí | Feature | P0 | M | Medio |
| A2 | `StatusBar.refresh_right` ya gobierna `right_label` con prioridad prompt > error > ayuda > recuento: añadir texto ahí rompería ese contrato | Restricción de diseño | P0 | S | Alto |
| A3 | El populate por lotes (`_populate_active`, `_populate_timer`, `_populate_next_batch`, `_finish_populate`, `_cancel_populate`) es ocupación real en el hilo de UI y no tiene un único punto de fin en cancelación | Feature | P0 | M | Medio |
| A4 | `ThumbnailService` encola tareas por lote/generación; encender y apagar por tarea produciría parpadeo | Feature | P1 | M | Medio |
| A5 | `ImageLoadTask` + `_loading_keys` gestionan la decodificación del visor; los aciertos de caché no pasan por la tarea | Feature | P1 | M | Medio |
| A6 | `docs/diseno-ui.md` prohíbe spinners/animaciones y exige movimiento reducido; hay que enmendarlo antes de implementar | Decisión de documento | P0 | S | Alto |
| A7 | `ui/theme.py` no expone aún el helper de movimiento reducido que el propio documento deja en «Pendiente» | Decisión abierta | P1 | M | Medio |
| A8 | `prompts/filtro-lenguaje-consultas.md` tiene P10 y un C.4 que dice «sin spinner ni animación»; hay que modificarlo **después** de cerrar esta feature | Coordinación | P1 | XS | Bajo |

**Regla de trabajo propuesta:** contrato de diseño → registrador puro por tokens
→ widget en la barra → conexión de las cinco fuentes de trabajo → verificación;
reutilizar las señales y la cancelación existentes en lugar de crear un segundo
camino de carga o un hilo nuevo. Los IDs son etiquetas; la prioridad real es la
columna `Prioridad`.

---

## 1. Estado actual, evidencia y método

**Método:** revisión estática del árbol en `6cbd7de` más conteo y ejecución de
la colectación de tests. **No se ha perfilado la UI, no se han medido latencias
ni se ha observado el parpadeo en pantalla**: toda cifra de comportamiento de
este informe es una **hipótesis** explícita, no una medición.

**Comandos reproducibles:**

```sh
git status --short
git log -1 --format='%H %ad' --date=short
QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q \
  | awk '/^tests\/.*: [0-9]+$/ {s+=$NF} END {print "tests colectados:", s}'
rg -n 'set_library_loading|set_pinned|refresh_right|_populate_active|ImageLoadTask|load_visible' \
  src/foto/ui docs/diseno-ui.md
```

**Línea base medida / comprobada:**

| Métrica | Valor | Condición |
| --- | ---: | --- |
| Tests colectados | 1254 | `pytest --collect-only -q`, `6cbd7de`, `offscreen` |
| Árbol de trabajo | limpio salvo `prompts/filtro-lenguaje-consultas.md` sin seguimiento | `git status --short`; fichero ajeno, no tocado |
| Bool de estado de carga | 1 | `_library_loading` en `PhotoWindow.__init__` |
| Widgets que muestran estado de carga | 2 | `StatusBar.set_pinned` y el estado vacío de la rejilla |
| Fuentes de trabajo en fondo identificadas | 5 | worker de catálogo, populate, miniaturas, decodificación del visor, futura recarga por filtro |
| Funciones de movimiento reducido en `ui/theme.py` | 0 | `rg -n 'reduced|movement' src/foto/ui/theme.py` |

**Desglose / evidencia principal:**

| Operación | Origen (`fichero.py:function`) | Detalle |
| --- | --- | --- |
| Estado de carga de arranque | `src/foto/ui/app.py:MainWindow.__init__`, `_finish_two_phase_startup`, `_on_library_failed` | `set_library_loading(True/False)` + `status.set_pinned("cargando el catálogo…")`; en dos fases, «cargando el resto de la biblioteca…» |
| Worker del catálogo | `src/foto/ui/app.py:LibraryLoadWorker.load`, `cancel`, `library_complete`, `failed` | una sola emisión final, incluso en cancelación y fallo; `aboutToQuit` llama a `_shutdown_background_work` |
| Populate por lotes | `src/foto/ui/window.py:_populate_next_batch`, `_finish_populate`, `_cancel_populate` | `_populate_active` y `_populate_timer` con intervalo 0; lotes de 500; el `on_done` de `_finish_populate` encadena la fase 2 |
| Miniaturas | `src/foto/ui/thumbnails.py:ThumbnailService.load_visible`, `_dispatch`, `_on_loaded`, `_on_failed`, `cancel_all`, `shutdown` | `QThreadPool` con generación, `_emit_if_alive` y espera acotada |
| Decodificación del visor | `src/foto/ui/canvas.py:ImageLoadTask` y `src/foto/ui/window.py:_request_image`, `_on_image_loaded`, `_on_image_failed` | `_loading_keys` evita duplicados; los aciertos de caché no crean tarea |
| Área derecha de la barra | `src/foto/ui/panels.py:StatusBar.set_counts`, `refresh_right`, `show_error`, `set_help_mode` | `right_label` muestra recuento, pistas de prompt, «Esc descartar» o «Esc/q cerrar» según prioridad |
| Área izquierda de la barra | `src/foto/ui/panels.py:StatusBar._apply_message_text`, `set_pinned` | error > mensaje temporal > pista de ayuda > texto fijado |
| Colores y tema | `src/foto/ui/theme.py:accent_color`, `muted_color`, `reapply_style` | `accent` sale de `QPalette`; no hay color literal en los widgets |
| Reglas que se enmiendan | `docs/diseno-ui.md` §§ «Disciplina visual», «Arranque de la sesión», «Accesibilidad», lista de verificación y «Pendiente» | «sin spinner ni animación», «sin dependencia de animación», «no se muestra un spinner bloqueante», movimiento reducido sin elegir |

Citar siempre por nombre de función además de por línea: las líneas son una
foto y se desplazan.

**Limitaciones:** `offscreen` no reproduce Wayland ni la preferencia de
movimiento reducido del sistema; no se han medido las transiciones reales del
indicador durante una carga de 25 000 fotos; no se ha probado el widget en tema
claro y oscuro con contraste medido. Estas tres cosas se verifican en la Fase C
antes de aceptar los umbrales de § 4.

---

## 2. Diagnóstico

**Cadena causal.** Cada subsistema informa a su manera y ninguno informa a los
demás. `set_library_loading` cubre solo el arranque; el populate tiene su propio
`_populate_active`; `ThumbnailService` y `ImageLoadTask` solo avisan de resultados
por señal. Como no hay un estado agregado, no existe un punto donde conectar un
widget que diga «sigue habiendo trabajo». Añadir un booleano nuevo por
subsistema empeoraría el problema: cuatro booleanos pueden desincronizarse en
error, cancelación o solapamiento.

**Síntoma vs. causa raíz.** El síntoma es «no se ve que la aplicación esté
trabajando cuando no hay texto fijado»; la causa es la ausencia de un
registrador con semántica de *posesión* (quién tiene ocupada la UI) y de un
único consumidor visual. La solución no es más texto ni otro hilo: es un conjunto
de tokens con transiciones observables y un widget que pinte ese conjunto.

**Riesgo específico: parpadeo.** Si `ThumbnailService` emitiera ocupación por
cada `QRunnable`, una sola pasada de miniaturas encendería y apagaría el
indicador decenas de veces. El registrador debe recibir **un token por lote o
generación**, liberado cuando terminan todas las tareas de esa generación; lo
mismo para `ImageLoadTask`, con un token agregado mientras quede alguna
decodificación en vuelo. La decisión D8 fija esta agregación como propuesta.

**Prototipos probados sin tocar el repositorio:** ninguno todavía. Antes de
elegir el intervalo del barrido (D9) y la agregación por generación (D8), medir
el número de transiciones con un contador en el registrador sobre un banco
sintético (§ 4). No se adopta un temporizador de retardo mínimo para evitar
parpadeo sin evidencia: retrasaría el apagado y rompería el requisito «cuando
cese el trabajo, el movimiento cesa también».

**Matiz del contrato visual.** Prohibir «spinner» en `docs/diseno-ui.md` tenía
un sentido concreto: no mostrar un símbolo giratorio *bloqueante* ni un hueco
vacío en la rejilla. El indicador propuesto no bloquea, no sustituye a la
miniatura y no ocupa la zona de estado: vive en la franja de 28 px de la barra,
a la derecha, junto a los recuentos. Por eso se enmienda la regla en vez de
saltársela.

---

## 3. Propuesta concreta por fases

> Cada punto indica fichero, función y cambio exacto. Las fases condicionadas
> se marcan como tal y exigen autorización explícita. **Precondición de la
> Fase A:** aceptar las decisiones D1–D6 (ya cerradas por el product owner en
> esta reunión) y escribir la enmienda de `docs/diseno-ui.md` antes de tocar
> código.

### Fase A — Contrato y registrador sin Qt (impacto: habilita todo lo demás)

**A.1 — Enmienda de `docs/diseno-ui.md`.** Sustituir en § «Arranque de la
sesión» la frase «sin spinner ni animación» por la referencia a una subsección
nueva «Indicador de actividad». En § «Disciplina visual», matizar «nada de
animaciones en el cambio de foto» con «salvo el indicador de actividad de la
barra de estado, que es continuo y no bloqueante». En § «Accesibilidad»,
sustituir «sin dependencia de animación» por «sin dependencia de animación para
entender un estado: con movimiento reducido, el indicador queda como glifo
estático». En la lista de verificación, aclarar «no se muestra un spinner
bloqueante» frente al indicador indeterminado permitido. En § «Pendiente»,
tachar la elección del mecanismo de movimiento reducido cuando se cierre D2.
Sin tocar ADRs ni `README.md`.

**A.2 — Módulo puro de ocupación.** En `src/foto/ui/activity.py` (nuevo; la
lógica de fase no importa Qt):

```python
def activity_phase(tick: int, squares: int = 5) -> int: ...
# 0, 1, 2, 3, 4, 3, 2, 1, 0, ... (barrido ping-pong)

class ActivityTracker(QObject):
    busy_changed = Signal(bool)

    def begin(self, token: str) -> None: ...
    def end(self, token: str) -> None: ...
    def clear(self) -> None: ...
    @property
    def active(self) -> frozenset[str]: ...
```

`begin` es idempotente para el mismo token; `end` de un token desconocido no
hace nada; `busy_changed` se emite **solo** en las transiciones 0↔1; `clear()`
libera todo en el apagado. Un conjunto de tokens —no un contador— evita fugas
por `end` duplicado y hace seguros los solapamientos.

**A.3 — Tests puros.** `tests/test_activity.py`: secuencia completa del barrido
ida y vuelta, idempotencia de `begin`, tolerancia de `end` desconocido,
transiciones `busy_changed` exactamente en 0↔1 y efecto de `clear()`. La función
`activity_phase` se prueba sin `QApplication`; el tracker, con `offscreen`.

**Impacto esperado (fase A sola):** ningún cambio visible; contrato y estado
agregado listos para ser consumidos.

### Fase B — Widget en la barra de estado

**B.1 — Widget.** En `src/foto/ui/panels.py`, `ActivityIndicator(QWidget)`:
cinco cuadrados de 6×6 px separados 4 px (46 px de ancho, 48 px reservados),
`paintEvent` propio y `QTimer` con intervalo de 110 ms propuesto (D9). El
cuadrado activo usa `theme.accent_color`, los demás un tono apagado derivado de
`QPalette.Mid`. Métodos: `set_busy(bool)`, `set_reduced_motion(bool)`,
`retheme()`. Nombre accesible `trabajando` y tooltip del mismo texto: no hay
texto visible nuevo. El temporizador solo corre mientras `busy` es verdadero y
`reduced_motion` es falso; con movimiento reducido se dibuja un patrón fijo
(glifo estático, decisión D2). El widget **conserva su anchura fijo** aunque no
pinte nada, para que `right_label` no se desplace al aparecer o desaparecer.

**B.2 — Integración en `StatusBar`.** En `StatusBar.__init__`, añadir
`self.activity = ActivityIndicator(self)` al `QHBoxLayout` existente **después**
de `right_label`. `StatusBar.set_busy` delega en el widget. `StatusBar.retheme`
llama a `self.activity.retheme()`. **No tocar** `refresh_right`,
`_apply_message_text`, `set_pinned`, `show_message` ni `show_error`: la prioridad
prompt > error > ayuda > pinned y los textos visibles se conservan tal cual.

**B.3 — Movimiento reducido.** En `src/foto/ui/theme.py`, añadir
`reduced_motion_enabled() -> bool` y un único punto de consulta en el arranque.
Recomendación (D2 abierta): preferir la preferencia del sistema expuesta por Qt
cuando esté disponible en PySide6 6.12.1, con reserva explícita en la
configuración de la app; **sin dependencias nuevas** y respetando el principio
de que la configuración se lee fuera de la UI (ADR 0001). El mecanismo
definitivo se cierra en el ADR/prompt de ejecución.

**B.4 — Tests de UI.** Ampliar `tests/test_ui_status_bar.py`: `set_busy(True)`
activa el temporizador, `set_busy(False)` lo detiene y deja de dibujar; con
movimiento reducido el temporizador no arranca; los textos de `refresh_right`
siguen siendo idénticos en los cuatro modos; nombre accesible presente. Comprobar
también que el ancho reservado no cambia entre ocupado y libre.

**Impacto esperado (fase B sola):** el indicador existe y se controla, pero
todavía nadie lo enciende.

### Fase C — Conexión de las cinco fuentes de trabajo

**C.1 — Worker del catálogo.** En `src/foto/ui/app.py:MainWindow.__init__`,
`begin("catalog")` antes de `_start_library_load`; `end("catalog")` en
`_finish_two_phase_startup` y en `_on_library_failed`. En
`_shutdown_background_work`, `tracker.clear()` cubre la salida por `Ctrl+q`,
`:q` y `aboutToQuit`, igual que ya cubre el worker y el servicio de miniaturas.
`set_library_loading` y `set_pinned` **no cambian**: el texto y el indicador son
dos canales independientes.

**C.2 — Populate por lotes.** En `src/foto/ui/window.py`, `begin("populate")` al
activar `_populate_active` en las vías que abren sesión (las de `set_photos` y
`append_photos`) y `end("populate")` en `_finish_populate` y en
`_cancel_populate`. Atención: `_finish_populate` puede encadenar un nuevo
`append_photos` (fase 2); el `end` de la sesión anterior debe ir antes de abrir
la siguiente para que no quede un token huérfano ni una transición espuria.

**C.3 — Miniaturas.** En `src/foto/ui/thumbnails.py:ThumbnailService`, exponer
`busy = Signal(bool)` gobernado por el número de tareas activas de la generación
actual, actualizado en `_dispatch`, `_on_loaded`, `_on_failed`, `cancel_all` y
`shutdown`. `MainWindow` conecta esa señal al token `"thumbnails"` del tracker.
Señal agregada por lote, no por `QRunnable` (D8), para evitar parpadeo.

**C.4 — Decodificación del visor.** En `src/foto/ui/window.py:_request_image`,
añadir un token agregado `"viewer"` mientras `_loading_keys` no esté vacío y
liberarlo en `_on_image_loaded` y `_on_image_failed` cuando se vacíe. Los
aciertos de caché no abren token: no hay trabajo que informar.

**C.5 — Recarga por filtro (contrato, no implementación).** La futura recarga de
`prompts/filtro-lenguaje-consultas.md` deberá usar `begin("filter")` /
`end("filter")` sobre el mismo tracker. Aquí solo se fija el nombre del token;
**no se implementa ni se modifica ese informe en esta feature** (ver § 8, paso 5).

**C.6 — Verificación.** Ampliar `tests/test_ui_progressive.py`,
`test_ui_two_phase_startup.py` y `test_ui_worker_preparation.py` con: encendido
desde el primer `begin`, apagado único en éxito, error y cancelación, ausencia de
transiciones espurias al encadenar fases, y estabilidad durante un lote de
miniaturas. Medir el contador de transiciones del § 4 antes de dar por buena la
agregación D8.

**Impacto esperado (fase C):** el cambio pedido queda completo: el indicador se
muestra mientras hay trabajo, cesa cuando cesa, y su movimiento se detiene con
movimiento reducido.

### Fase D — Condicionada: refinamientos a aprobar

Solo si el product owner aprueba explícitamente alguna: (D-a) retardo mínimo de
visibilidad para eliminar parpadeo —**se desaconseja**: retrasa el apagado—;
(D-b) preferencia de movimiento reducido configurable en la app además de la del
sistema; (D-c) distinto patrón estático por tipo de trabajo. Cada una lleva su
propia decisión y, si se aprueba, su extensión del contrato antes de escribir
código. **No se ejecuta** en el prompt de las fases A–C.

---

## 4. Impacto estimado e hipótesis a medir

| Métrica | Hoy | Tras A+B | Tras A+B+C | Naturaleza |
| --- | ---: | ---: | ---: | --- |
| Lugares que pueden consultar «¿queda trabajo?» | 0 | 1 | 1 | **Medido / propuesto** |
| Textos visibles nuevos | n/a | 0 | 0 | Diseño, verificable por test |
| Transiciones apagado→encendido en arranque con dos fases | n/a | n/a | 1 para `catalog` + 1 para `populate` | **Hipótesis** |
| Transiciones en cancelación/error | n/a | n/a | 0 | **Hipótesis**, verificable por test |
| Transiciones durante un lote de miniaturas | n/a | n/a | ≤ 1 por generación | **Hipótesis** a medir con el contador |
| Latencia desde `begin` hasta el primer dibujo | n/a | n/a | < 100 ms | **Hipótesis** |
| Coste del `QTimer` a 110 ms | 0 | ~9 fps mientras busy | ~9 fps mientras busy | **Estimación** |

**Protocolo de medición:** contador de transiciones en `ActivityTracker`, cinco
repeticiones sobre banco sintético de 25 000 fotos y sobre la biblioteca real,
`offscreen` más una pasada en Wayland y macOS, reportar mediana y p95 (no solo
el mínimo). Comparar siempre contra cifras medidas, nunca contra la estimación
de este informe.

| Hipótesis | Cómo medir | Criterio para aceptarla |
| --- | --- | --- |
| El registrador no pierde ni duplica tokens | test de `begin`/`end` solapados y `clear()` en apagado | conjunto `active` vacío al final; una sola transición por fuente |
| La agregación evita el parpadeo de miniaturas | contador de transiciones durante `load_visible` de 500 ítems | una transición de subida y una de bajada, no una por miniatura |
| El indicador no desplaza los recuentos | comparar la geometría de `right_label` con `busy` falso y verdadero | posición y ancho idénticos |
| La prioridad de mensajes se conserva | tests de `set_pinned`, `show_message`, `show_error` y ayuda con `busy=True` | mismos textos que en la línea base de 1254 tests |
| Movimiento reducido deja el glifo quieto | test con `set_reduced_motion(True)`: timer inactivo y patrón fijo | sin `QTimer` activo, indicador presente |

---

## 5. Criterios de aceptación

1. Cinco cuadrados a la derecha de la barra de estado, con barrido ping-pong
   monocromo (acento + tono apagado), sin texto visible nuevo y sin desplazar
   «N de M».
2. El indicador se enciende para las cinco fuentes acordadas —worker del
   catálogo, populate, miniaturas, decodificación del visor y, por contrato,
   futura recarga por filtro— y se apaga en éxito, error y cancelación sin
   transiciones espurias.
3. Al cesar el trabajo, el widget deja de dibujar; no queda patrón fijo salvo
   que esté activo el movimiento reducido.
4. Con movimiento reducido se muestra solo el glifo estático y el temporizador
   no corre; el estado no depende de la animación.
5. `docs/diseno-ui.md` queda enmendado; la ayuda integrada y las tablas de
   comandos no cambian (no hay tecla ni comando nuevo).
6. `uv run pytest` (1254 tests más los nuevos) y `uv run ruff check .`
   completos; sin dependencias nuevas; sin tocar originales de la fototeca ni
   ADRs; **sin modificar todavía** `prompts/filtro-lenguaje-consultas.md`.

---

## 6. Decisiones cerradas y abiertas

### Cerradas por el product owner en esta reunión

| # | Decisión | Elección | Consecuencia |
| --- | --- | --- | --- |
| D1 | Forma del indicador | cinco cuadrados pequeños con barrido de ida y vuelta, como las luces del «coche fantástico» | animación indeterminada; el cuadrado activo cambia de color con el token `accent` |
| D2 | Movimiento reducido | solo glifo, estático, sin texto visible | el estado se comunica por forma; hace falta cerrar el mecanismo de detección |
| D3 | Ubicación | derecha de la barra de estado, junto a los recuentos | `refresh_right` no se toca; se reserva anchura fija |
| D4 | Al cesar el trabajo | ocultar el indicador | no queda rastro cuando la UI está al 100 % |
| D5 | Fuentes que lo encienden | todo trabajo que impida que la UI esté disponible al 100 %, incluidas miniaturas y decodificación del visor | cinco tokens como mínimo; se descarta un bool por subsistema |
| D6 | Conflicto con `docs/diseno-ui.md` | enmendar el documento de diseño | la Fase A incluye cambios en cuatro secciones y la lista de verificación |

### Abiertas con recomendación (cerrar antes del prompt de ejecución)

| # | Decisión | Recomendación | Alternativa descartada |
| --- | --- | --- | --- |
| D7 | Estructura del estado | `ActivityTracker` con conjunto de tokens y transiciones 0↔1 en `ui/activity.py` | contador entero: un `end` duplicado deja el indicador encendido para siempre |
| D8 | Agregación de miniaturas y decodificación | un token por lote/generación, no por tarea | token por `QRunnable`: decenas de parpadeos por pasada |
| D9 | Velocidad del barrido | 110 ms por cuadrado (~1,1 s por ida) | 60 ms: demasiado rápido para «silencio visual»; 200 ms: se percibe perezoso |
| D10 | Detección de movimiento reducido | preferencia del sistema vía Qt si está disponible, con reserva en configuración; sin dependencias nuevas | detectar solo por variable de entorno: no sirve al usuario final |
| D11 | Retardo mínimo de visibilidad | ninguno | 200 ms de retardo: suaviza el parpadeo pero contradice «al cesar, ocultar» |

---

## 7. Riesgos y mitigaciones

| Riesgo | Mitigación | Cómo se verifica |
| --- | --- | --- |
| Parpadeo por tareas cortas de miniaturas/decodificación | token agregado por generación (D8), sin retardo artificial | contador de transiciones del § 4 |
| Desplazamiento de los recuentos al aparecer el widget | anchura fija reservada y pintado condicional | test de geometría de `right_label` |
| Romper la prioridad error > mensaje > ayuda > pinned | widget propio, sin tocar `refresh_right` ni `_apply_message_text` | tests existentes de barra de estado, ampliados |
| Token huérfano en cancelación, error o cierre | `clear()` en `_shutdown_background_work` y `end` en todas las señales finales | tests de cancelación y de `aboutToQuit` |
| Encadenar la fase 2 deje el indicador encendido | liberar `"populate"` antes de abrir la sesión siguiente en `_finish_populate` | `test_ui_two_phase_startup.py` ampliado |
| Contraste insuficiente del cuadrado apagado en tema claro/oscuro | colores derivados de `QPalette` vía `theme.accent_color` y `QPalette.Mid` | revisión en ambos temas y helper de contraste existente |
| Incumplir accesibilidad por depender del movimiento | glifo estático con movimiento reducido y nombre accesible | test de timer inactivo y nombre accesible |
| Modificación involuntaria del informe de filtros | alcance explícitamente posterior (§ 8, paso 5) | `git status` al cerrar la feature |

---

## 8. Orden de ejecución recomendado

1. **Fase A** (`A.1`–`A.3`) → prompt de ejecución `prompts/ejecutar-indicador-actividad.md`
   (a escribir cuando se cierren D7–D11). Primero la enmienda de
   `docs/diseno-ui.md` y después el registrador: es la pieza más barata de
   corregir y la que fija el contrato.
2. **Fase B** (`B.1`–`B.4`) → mismo prompt. Widget y barra de estado; aquí
   aparece el cambio visible.
3. **Fase C** (`C.1`–`C.6`) → mismo prompt. Conexión de las cinco fuentes y
   medición del contador de transiciones; aquí se cumple el objetivo.
4. **Verificación final:** `uv run pytest -q` y `uv run ruff check .`, pasada
   visual en tema claro y oscuro en Wayland y macOS, y cifras del § 4 adjuntas
   al reporte. Sin commits ni pushes.
5. **[x] Trabajo posterior — ejecutado el 2026-11-29 (§ 10):** modificado
   `prompts/filtro-lenguaje-consultas.md`: quitado «sin spinner ni animación»
   de su C.4 (y del criterio 4), cerrada P10 a favor del indicador aquí
   definido y añadido el token `"filter"` al contrato de su recarga en segundo
   plano (C.3). La implementación de esa feature sigue requiriendo su propio
   ADR y prompt de ejecución; no forma parte de esta.

**Qué no refactorizar ahora:** migrar widgets a MVC, añadir un spinner
bloqueante, cambiar textos fijados ni recuentos, tocar `core/`, `storage/` ni el
indexador, crear un hilo nuevo para el indicador, añadir dependencias, modificar
ADRs ni `README.md`, ni adelantar la edición del informe de filtros.

---

## 9. Entregable

Este fichero queda como registro cerrado de la investigación, las decisiones y
la verificación (§ 10). El código se ejecutó **únicamente** mediante los prompts
de ejecución autocontenidos que lo citan por sección (§ 8). La modificación del
informe de filtros (§ 8, paso 5) se ha realizado como cierre de esta feature;
**no autoriza** la Fase D, que sigue exigiendo aprobación y prompt propios.

---

## 10. Cierre y verificación (2026-11-29)

**Fases ejecutadas.** A (`3d7836d`: enmienda de `docs/diseno-ui.md`,
`src/foto/ui/activity.py` y `tests/test_activity.py`), B (`8d0adb7`: widget en
la barra, movimiento reducido y tests de UI) y C (`c035f66`: conexión de las
cuatro fuentes reales y reserva de la quinta por contrato). Cada prompt lleva su
propio registro de tareas en `prompts/ejecutar-indicador-actividad-fase-{a,b,c}.md`.
**Fase D no ejecutada.**

**Comandos de verificación y resultado.**

```sh
uv run ruff check .                                        # All checks passed!
QT_QPA_PLATFORM=offscreen uv run pytest --collect-only -q   # 1282 tests colectados
QT_QPA_PLATFORM=offscreen uv run python -c 'import gc, pytest, sys; gc.disable(); sys.exit(pytest.main(["-q"]))'
                                                           # 1282 en verde
```

`QT_QPA_PLATFORM=offscreen uv run pytest -q` sufre un *segfault* intermitente
preexistente en `tests/test_ui_two_phase_startup.py` (GC del hilo principal
frente al worker de SQLite, con PySide6 sobre CPython 3.15), ya documentado en
los reportes de las fases B y C y reproducido en `HEAD` pristine. Con el GC
desactivado pasan los 1282 tests. No se cambió código para «arreglar» esa
inestabilidad del entorno.

| Criterio (§ 5) | Resultado |
| --- | --- |
| 1. Cinco cuadrados a la derecha, barrido ping-pong, sin texto ni desplazamiento | verificado: `ActivityIndicator` con anchura fija y colores de tema; tests de geometría y textos de `test_ui_status_bar.py` |
| 2. Cinco fuentes, apagado en éxito/error/cancelación sin transiciones espurias | verificado para `catalog`, `populate`, `thumbnails` y `viewer`; `"filter"` queda solo por contrato (§ 8.5) |
| 3. Al cesar el trabajo deja de dibujar | verificado: `set_busy(False)` detiene el temporizador y el pintado |
| 4. Movimiento reducido: glifo estático, temporizador parado | verificado: `reduced_motion_enabled()` en `ui/theme.py` y sus tests |
| 5. `docs/diseno-ui.md` enmendado; ayuda y tablas de comandos intactas | verificado |
| 6. Suite y `ruff` completos; sin dependencias, originales ni ADRs tocados en A–C | verificado; la enmienda del informe de filtros es posterior (abajo) y no toca código |

**Corrección a la hipótesis del § 4.** El contador de transiciones dio un ciclo
completo de **2** (una subida y una bajada) en arranque de una y de dos fases,
frente a «1 para `catalog` + 1 para `populate`»: los tokens se solapan y
`populate` entra y sale sin emitir. Sobre el banco sintético (cinco repeticiones
por escenario) la mediana y el p95 fueron 1 desde el `begin` de `catalog`, y 2
desde cero en reemplazo de `populate`, lote de 300 miniaturas y dos
decodificaciones. Latencia < 100 ms y ~9 fps del `QTimer`: **no medidas** (no
hay banco de rendimiento en el repositorio y `offscreen` no reproduce Wayland
ni macOS).

**Punto 8.5, ejecutado.** `prompts/filtro-lenguaje-consultas.md` queda
enmendado: C.3 incorpora el token `"filter"` sobre el `ActivityTracker`
existente (`begin`/`end`, sin segundo registrador ni hilo); C.4 y el criterio 4
ya no dicen «sin spinner ni animación» y referencian el indicador; P10 queda
cerrada a favor de este indicador, sin ampliar el pinned. Es un cambio de
documento, no de código: la feature de filtros sigue pendiente de su ADR y de
su prompt de ejecución.
