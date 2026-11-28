"""Panel de metadatos, barra de estado y prompts.

``MetadataPanel`` (con su ``PanelScroll``) muestra la ficha de metadatos;
``PromptEdit``, ``CompletionPopup`` y ``StatusBar`` (con ``BAR_H``) forman la
zona de estado: la línea de comandos ``:`` con historial y completado de
``COMMANDS``, la búsqueda ``/`` y los mensajes.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QFont, QIcon, QPainter, QPalette
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QSizePolicy,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from foto.ui.activity import activity_phase
from foto.ui.chips import TagChipFlow
from foto.ui.commands import COMMANDS
from foto.ui.keybindings import PANEL, event_modifiers, key_action
from foto.ui.models import Photo
from foto.ui.presentation import (
    photo_location_display,
    photo_place_details,
    tag_chips,
)
from foto.ui.theme import (
    COMPLETION_QSS,
    PANEL_SCROLL_QSS,
    PROMPT_QSS,
    accent_color,
    app_palette,
    error_color,
    reapply_style,
    reduced_motion_enabled,
    set_muted,
    ui_font,
)

BAR_H = 28
SQUARES = 5
SQUARE_PX = 6
GAP_PX = 4
TICK_MS = 110
INDICATOR_W = 48


class PanelScroll(QScrollArea):
    action_requested = Signal(str)
    focus_changed = Signal(bool)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.focus_changed.emit(True)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.focus_changed.emit(False)

    def keyPressEvent(self, event):
        # Solo traduce y emite: el dispatcher de la ventana decide qué hacer,
        # incluido el scroll local del propio panel (_panel_scroll).
        shift, ctrl, cmd = event_modifiers(event)
        action = key_action(PANEL, event.key(), shift=shift, ctrl=ctrl, cmd=cmd)
        if action is None:
            super().keyPressEvent(event)
            return
        self.action_requested.emit(action)


class MetadataPanel(QFrame):
    """Ficha de metadatos. Sin cabecera: el nombre vive en la barra de estado."""

    def __init__(self) -> None:
        super().__init__()
        self.setAccessibleName("panel de metadatos")
        self.setFrameShape(QFrame.NoFrame)
        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(QPalette.Window, palette.color(QPalette.AlternateBase))
        self.setPalette(palette)

        self.scroll = PanelScroll(self)
        self.scroll.setAccessibleName("contenido del panel de metadatos")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll.setFocusPolicy(Qt.StrongFocus)
        scroll_palette = self.scroll.palette()
        scroll_palette.setColor(QPalette.Base, scroll_palette.color(QPalette.AlternateBase))
        self.scroll.setPalette(scroll_palette)
        self.scroll.viewport().setAutoFillBackground(False)
        self.scroll.setStyleSheet(PANEL_SCROLL_QSS)
        self.scroll.focus_changed.connect(lambda _: self.update())
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.scroll)

        self._scroll_value = 0
        self.show_empty("Sin selección")

    def retheme(self) -> None:
        palette = app_palette()
        palette.setColor(QPalette.Window, palette.color(QPalette.AlternateBase))
        self.setPalette(palette)
        scroll_palette = app_palette()
        surface = scroll_palette.color(QPalette.AlternateBase)
        scroll_palette.setColor(QPalette.Window, surface)
        scroll_palette.setColor(QPalette.Base, surface)
        self.scroll.setPalette(scroll_palette)
        reapply_style(self.scroll)
        self.scroll.viewport().setAutoFillBackground(False)
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        if self.scroll.hasFocus():
            painter.setPen(self.palette().color(QPalette.Highlight))
            painter.drawLine(0, 0, 0, self.height())
            painter.drawLine(1, 0, 1, self.height())
        else:
            painter.setPen(self.palette().color(QPalette.Mid))
            painter.drawLine(0, 0, 0, self.height())

    def focus_scroll(self) -> None:
        self.scroll.setFocus()

    def _replace_content(self, content: QWidget) -> None:
        self._scroll_value = self.scroll.verticalScrollBar().value()
        old = self.scroll.takeWidget()
        if old is not None:
            old.deleteLater()
        self.scroll.setWidget(content)
        QTimer.singleShot(0, self._restore_scroll)

    def _restore_scroll(self) -> None:
        bar = self.scroll.verticalScrollBar()
        bar.setValue(min(self._scroll_value, bar.maximum()))

    def show_empty(self, text: str) -> None:
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.addWidget(self._muted_label(text, 12))
        layout.addStretch(1)
        self._replace_content(content)

    def _muted_label(self, text: str, size: int = 12) -> QLabel:
        label = QLabel(text)
        label.setFont(ui_font(size))
        set_muted(label)
        label.setWordWrap(True)
        return label

    def set_photo(self, photo: Photo | None) -> None:
        if photo is None:
            self.show_empty("Sin selección")
            return

        file_rows: list[tuple[str, str, QIcon | None]] = []
        if not photo.available:
            # T4.3: el fichero que sirve la foto no está a mano (USB
            # desmontado). La ficha sigue mostrando los datos del catálogo,
            # con el mismo icono de aviso del banner y de la rejilla.
            where = (
                f" · ubicación «{photo.canonical_location}»"
                if photo.canonical_location
                else ""
            )
            file_rows.append(
                (
                    "Disponibilidad",
                    f"no disponible{where}",
                    QApplication.style().standardIcon(QStyle.SP_MessageBoxWarning),
                )
            )
        if photo.fmt:
            file_rows.append(("Formato", photo.fmt))
        if photo.dimensions:
            file_rows.append(("Dimensiones", photo.dimensions))
        if photo.size:
            file_rows.append(("Peso", photo.size))
        canonical = photo.canonical_rel_path or (str(photo.path) if photo.path else "")
        if canonical:
            file_rows.append(("Fichero", canonical))
        for other in photo.other_locations:
            if other and other != canonical:
                file_rows.append(("Fichero", other))

        sections = [
            (
                "Captura",
                (
                    ("Fecha", self._format_date(photo.taken)),
                    ("Cámara", photo.camera),
                    ("Objetivo", photo.lens),
                ),
            ),
            (
                "Exposición",
                (
                    ("Focal", photo.focal),
                    ("Apertura", photo.aperture),
                    ("Velocidad", photo.shutter),
                    ("ISO", photo.iso),
                ),
            ),
        ]
        if file_rows:
            sections.append(("Archivo", file_rows))
        place_display = photo_location_display(photo)
        if photo.location or place_display:
            location_rows: list[tuple[str, str]] = []
            if place_display:
                location_rows.append(("Lugar", place_display))
            location_rows.extend(photo_place_details(photo))
            if photo.location:
                location_rows.append(("Coordenadas", photo.location))
            sections.append(("Ubicación", tuple(location_rows)))
        # Última sección: las etiquetas como chips, favorito incluido (ADR
        # 0006). Las ``rejected`` no se muestran; el detalle va en el tooltip.
        chips = tag_chips(photo)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(16)

        rendered = False
        for title, rows in sections:
            visible_rows = [
                (
                    row[0],
                    row[1],
                    row[2] if len(row) > 2 else None,
                )
                for row in rows
                if row[1]
            ]
            if not visible_rows:
                continue
            rendered = True
            layout.addWidget(self._section(title, visible_rows))

        if chips:
            rendered = True
            layout.addWidget(self._tags_section(chips))

        if not rendered:
            layout.addWidget(self._muted_label("Sin datos EXIF", 12))

        layout.addStretch(1)
        self._replace_content(content)

    def _section(
        self, title: str, rows: list[tuple[str, str, QIcon | None]]
    ) -> QWidget:
        section = QWidget()
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        title_label = QLabel(title)
        title_label.setFont(ui_font(11, QFont.DemiBold))
        set_muted(title_label)
        layout.addWidget(title_label)

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(4)
        grid.setColumnMinimumWidth(0, 96)
        grid.setColumnStretch(1, 1)

        for row, (label, value, icon) in enumerate(rows):
            key = QLabel(label)
            key.setFont(ui_font(11))
            set_muted(key)
            key.setWordWrap(True)
            key.setAlignment(Qt.AlignLeft | Qt.AlignTop)

            text = QLabel(value)
            value_font = ui_font(13)
            value_font.setFeature(QFont.Tag("tnum"), 1)
            text.setFont(value_font)
            text.setWordWrap(True)
            text.setTextInteractionFlags(Qt.TextSelectableByMouse)
            text.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
            text.setAlignment(Qt.AlignLeft | Qt.AlignTop)

            grid.addWidget(key, row, 0, Qt.AlignTop)
            if icon is not None:
                # Estado degradado (foto fantasma, ADR 0010): el mismo icono
                # de aviso del banner y de la rejilla delante del texto.
                holder = QWidget()
                holder.setFocusPolicy(Qt.NoFocus)
                row_layout = QHBoxLayout(holder)
                row_layout.setContentsMargins(0, 0, 0, 0)
                row_layout.setSpacing(6)
                icon_label = QLabel()
                icon_label.setFocusPolicy(Qt.NoFocus)
                icon_label.setAccessibleName("")
                icon_label.setPixmap(icon.pixmap(16, 16))
                icon_label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
                row_layout.addWidget(icon_label)
                row_layout.addWidget(text, 1)
                grid.addWidget(holder, row, 1)
            else:
                grid.addWidget(text, row, 1)

        layout.addLayout(grid)
        return section

    def _tags_section(self, chips) -> QWidget:
        """Sección «Etiquetas»: título y flujo de chips (``chips.py``)."""
        section = QWidget()
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        title_label = QLabel("Etiquetas")
        title_label.setFont(ui_font(11, QFont.DemiBold))
        set_muted(title_label)
        layout.addWidget(title_label)

        flow = TagChipFlow()
        flow.set_chips(chips)
        layout.addWidget(flow)
        return section

    @staticmethod
    def _format_date(value: str) -> str:
        if not value:
            return ""
        date, _, time = value.partition(" ")
        try:
            year, month, day = date.split("-")
            months = (
                "ene",
                "feb",
                "mar",
                "abr",
                "may",
                "jun",
                "jul",
                "ago",
                "sep",
                "oct",
                "nov",
                "dic",
            )
            return f"{int(day)} {months[int(month) - 1]} {year}, {time}"
        except (ValueError, IndexError):
            return value


class PromptEdit(QLineEdit):
    tab_pressed = Signal()
    up_pressed = Signal()
    down_pressed = Signal()
    enter_pressed = Signal()
    escape_pressed = Signal()

    def event(self, event):
        if event.type() == QEvent.KeyPress and event.key() in (
            Qt.Key_Tab,
            Qt.Key_Backtab,
        ):
            self.tab_pressed.emit()
            return True
        return super().event(event)

    def keyPressEvent(self, event):
        key = event.key()
        if key in (Qt.Key_Tab, Qt.Key_Backtab):
            self.tab_pressed.emit()
            return
        if key == Qt.Key_Up:
            self.up_pressed.emit()
            return
        if key == Qt.Key_Down:
            self.down_pressed.emit()
            return
        if key in (Qt.Key_Return, Qt.Key_Enter):
            self.enter_pressed.emit()
            return
        if key == Qt.Key_Escape:
            self.escape_pressed.emit()
            return
        super().keyPressEvent(event)


class CompletionPopup(QFrame):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("completionPopup")
        self.setFrameShape(QFrame.NoFrame)
        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(QPalette.Window, palette.color(QPalette.Base))
        self.setPalette(palette)
        self.setStyleSheet(COMPLETION_QSS)
        self.setFixedWidth(400)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(4, 4, 4, 4)
        self.layout.setSpacing(0)
        self.hide()

    def retheme(self) -> None:
        palette = app_palette()
        palette.setColor(QPalette.Window, palette.color(QPalette.Base))
        reapply_style(self)
        self.setPalette(palette)
        self.update()

    def set_matches(self, matches: list[tuple[str, str]], selected: int) -> None:
        while self.layout.count():
            item = self.layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()

        accent = self.palette().color(QPalette.Highlight).name()
        for index, (name, description) in enumerate(matches):
            row = QWidget()
            row.setFixedHeight(28)
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 8, 0)
            row_layout.setSpacing(8)

            marker = QFrame()
            marker.setFixedWidth(2)
            marker.setAttribute(Qt.WA_StyledBackground, True)
            marker.setStyleSheet(
                f"background: {accent if index == selected else 'transparent'};"
            )
            row_layout.addWidget(marker)

            command = QLabel(name)
            command.setFont(ui_font(12, QFont.DemiBold))
            command.setMinimumWidth(120)

            desc = QLabel(description)
            desc.setFont(ui_font(11))
            set_muted(desc)

            row_layout.addWidget(command)
            row_layout.addWidget(desc, 1)
            if index == selected:
                row.setAttribute(Qt.WA_StyledBackground, True)
                row.setStyleSheet("background: palette(alternate-base);")
            self.layout.addWidget(row)
        self.setFixedHeight(len(matches) * 28 + 10)


class ActivityIndicator(QWidget):
    """Indicador de actividad: cinco cuadrados con barrido ping-pong.

    Vive en la barra de estado y no pinta nada cuando está libre. La anchura
    reservada es fija para que el recuento no se desplace al encenderse.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAccessibleName("trabajando")
        self.setToolTip("trabajando")
        self.setFixedWidth(INDICATOR_W)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        self._busy = False
        self._reduced_motion = False
        self._tick = 0
        self._timer = QTimer(self)
        self._timer.setInterval(TICK_MS)
        self._timer.timeout.connect(self._advance)

    def _advance(self) -> None:
        """Avanza el barrido con periodo ocho y pide un repintado."""
        self._tick = (self._tick + 1) % (2 * (SQUARES - 1))
        self.update()

    def sizeHint(self) -> QSize:
        """Anchura reservada fija y altura de la barra para el layout."""
        return QSize(INDICATOR_W, BAR_H)

    def paintEvent(self, event):
        if not self._busy:
            return
        phase = (
            activity_phase(0) if self._reduced_motion else activity_phase(self._tick)
        )
        background = self.palette().color(QPalette.Window)
        accent = accent_color(self, background)
        off = self.palette().color(QPalette.Mid)
        painter = QPainter(self)
        painter.setPen(Qt.NoPen)
        y = (BAR_H - SQUARE_PX) // 2
        for index in range(SQUARES):
            painter.setBrush(accent if index == phase else off)
            painter.drawRect(
                QRect(index * (SQUARE_PX + GAP_PX), y, SQUARE_PX, SQUARE_PX)
            )

    def set_busy(self, busy: bool) -> None:
        """Enciende o apaga el indicador; el temporizador corre solo con movimiento."""
        self._busy = busy
        self._sync_timer()
        self.update()

    def set_reduced_motion(self, reduced: bool) -> None:
        """Fija el modo de movimiento reducido: glifo estático y timer detenido."""
        self._reduced_motion = reduced
        self._sync_timer()
        self.update()

    def retheme(self) -> None:
        """Fuerza el repintado: los colores salen de la paleta en cada pintada."""
        self.update()

    def _sync_timer(self) -> None:
        """Arranca o detiene el timer; al detenerlo reinicia el tick a cero."""
        if self._busy and not self._reduced_motion:
            if not self._timer.isActive():
                self._timer.start()
            return
        if self._timer.isActive():
            self._timer.stop()
        self._tick = 0


class StatusBar(QWidget):
    command_submitted = Signal(str)
    search_changed = Signal(str)
    search_committed = Signal(str)
    prompt_opened = Signal()
    prompt_cancelled = Signal(str)
    prompt_closed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAccessibleName("barra de estado")
        self.setFixedHeight(BAR_H)
        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(QPalette.Window, palette.color(QPalette.AlternateBase))
        self.setPalette(palette)

        self.prompt_active = False
        self.prompt_mode: str | None = None
        self.error_text: str | None = None
        self.help_mode = False
        self._history: list[str] = []
        self._history_index = 0
        self._matches: list[tuple[str, str]] = []
        self._selected_match = 0
        self._idle_right = ""
        self._search_right = ""
        self._message = ""
        # Texto persistente bajo los mensajes temporales: el filtro de
        # etiqueta activo («etiqueta: nombre»). Error > mensaje > fijado.
        self._pinned = ""
        self._help_saved_message = ""
        self._help_sections = 0
        self._message_timer = QTimer(self)
        self._message_timer.setSingleShot(True)
        self._message_timer.timeout.connect(self._clear_message)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 12, 0)
        layout.setSpacing(4)

        self.mode_label = QLabel("NORMAL")
        self.mode_label.setFont(ui_font(11, QFont.DemiBold))
        self.mode_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        self.message_label = QLabel("")
        self.message_label.setFont(ui_font(12))
        self.message_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        self.prompt = PromptEdit()
        self.prompt.setAccessibleName("línea de comandos o búsqueda")
        self.prompt.setFont(ui_font(12))
        self.prompt.setFrame(False)
        self.prompt.setStyleSheet(PROMPT_QSS)
        self.prompt.hide()
        self.prompt.textChanged.connect(self._on_text_changed)
        self.prompt.tab_pressed.connect(self._complete)
        self.prompt.up_pressed.connect(self._history_up)
        self.prompt.down_pressed.connect(self._history_down)
        self.prompt.enter_pressed.connect(self._enter)
        self.prompt.escape_pressed.connect(self._escape)

        self.right_label = QLabel("")
        right_font = ui_font(11)
        right_font.setFeature(QFont.Tag("tnum"), 1)
        self.right_label.setFont(right_font)
        set_muted(self.right_label)
        self.right_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        self.activity = ActivityIndicator(self)
        self.activity.set_reduced_motion(reduced_motion_enabled())

        layout.addWidget(self.mode_label)
        layout.addWidget(self.message_label, 1)
        layout.addWidget(self.prompt, 1)
        layout.addWidget(self.right_label)
        layout.addWidget(self.activity)

        self.popup = CompletionPopup(self.window())

    def set_busy(self, busy: bool) -> None:
        """Delega en el indicador: canal visual paralelo a los textos."""
        self.activity.set_busy(busy)

    def retheme(self) -> None:
        palette = app_palette()
        palette.setColor(QPalette.Window, palette.color(QPalette.AlternateBase))
        self.setPalette(palette)
        self.prompt.setPalette(palette)
        self.popup.retheme()
        self.activity.retheme()
        self.mode_label.setStyleSheet(
            "color: palette(highlight);" if self.prompt_active else ""
        )
        if self.error_text:
            self.message_label.setStyleSheet(f"color: {error_color(self).name()};")
        if self.prompt_mode == "command" and self._matches:
            self.popup.set_matches(self._matches, self._selected_match)
            self.position_popup()
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setPen(self.palette().color(QPalette.Mid))
        painter.drawLine(0, 0, self.width(), 0)

    def set_counts(self, visible: int, total: int, filename: str) -> None:
        suffix = f" · {filename}" if filename else ""
        self._idle_right = f"{visible} de {total}{suffix}"
        self._search_right = f"{visible} de {total}"
        self.refresh_right()

    def set_help_mode(self, enabled: bool, sections: int = 0) -> None:
        """Modo AYUDA: enseña las teclas propias y unifica el cierre.

        En el área izquierda va el recordatorio ``j/k · PgUp/PgDn ·
        Home/End`` y, con ``sections`` secciones, el salto ``1–N``; a la
        derecha, siempre ``Esc/q cerrar`` (también tras ``refresh_right``).
        Al salir se restaura el mensaje anterior y el color normal.
        """
        self.help_mode = enabled
        self._help_sections = sections
        self.mode_label.setText("AYUDA" if enabled else "NORMAL")
        if enabled:
            self._help_saved_message = self._message
            self._message = ""
            if not self.error_text:
                self.message_label.setStyleSheet("")
                self.message_label.setForegroundRole(QPalette.WindowText)
            self.right_label.setText("Esc/q cerrar")
        else:
            self._message = self._help_saved_message
            # El mensaje restaurado no conserva el color de un error anterior.
            self.message_label.setStyleSheet(
                f"color: {error_color(self).name()};" if self.error_text else ""
            )
            self.message_label.setForegroundRole(QPalette.WindowText)
            self.refresh_right()
        self._apply_message_text()

    @property
    def _help_hint(self) -> str:
        hint = "j/k · PgUp/PgDn · Home/End"
        if self._help_sections:
            hint += f" · 1–{self._help_sections} secciones"
        return hint

    def set_pinned(self, text: str) -> None:
        """Fija o retira el texto persistente (filtro de etiqueta activo)."""
        self._pinned = text
        if self.help_mode:
            return
        self._apply_message_text()

    def _apply_message_text(self) -> None:
        """Texto del área de mensajes: error > temporal > pista de ayuda > fijado."""
        if self.error_text:
            self.message_label.setText(f"error: {self.error_text}")
        elif self._message:
            self.message_label.setText(self._message)
        elif self.help_mode:
            self.message_label.setText(self._help_hint)
        elif self._pinned:
            self.message_label.setText(self._pinned)
        else:
            self.message_label.setText("")

    def open_command(self) -> None:
        self.prompt_active = True
        self.prompt_mode = "command"
        self.mode_label.setText(":")
        self.mode_label.setStyleSheet("color: palette(highlight);")
        self.message_label.hide()
        self.prompt.clear()
        self.prompt.show()
        self.prompt.setFocus()
        self._history_index = len(self._history)
        self._refresh_matches()
        self.refresh_right()
        self.prompt_opened.emit()

    def open_search(self, initial: str) -> None:
        self.prompt_active = True
        self.prompt_mode = "search"
        self.mode_label.setText("/")
        self.mode_label.setStyleSheet("color: palette(highlight);")
        self.message_label.hide()
        self.prompt.blockSignals(True)
        self.prompt.setText(initial)
        self.prompt.setCursorPosition(len(initial))
        self.prompt.blockSignals(False)
        self.prompt.show()
        self.prompt.setFocus()
        self.popup.hide()
        self.refresh_right()
        self.prompt_opened.emit()

    def close_prompt(self) -> None:
        self.prompt_active = False
        self.prompt_mode = None
        self.mode_label.setText("NORMAL")
        self.mode_label.setStyleSheet("")
        self.prompt.hide()
        self.prompt.clear()
        self.popup.hide()
        self._matches = []
        self.message_label.show()
        self._apply_message_text()
        self.refresh_right()
        self.prompt_closed.emit()

    def show_message(self, text: str, milliseconds: int = 3000) -> None:
        if self.error_text or self.help_mode:
            return
        self._message = text
        self._apply_message_text()
        self.message_label.setForegroundRole(QPalette.WindowText)
        self._message_timer.start(milliseconds)

    def show_error(self, text: str) -> None:
        self.error_text = text
        self._message_timer.stop()
        self._message = ""
        self.message_label.show()
        self._apply_message_text()
        self.message_label.setStyleSheet(f"color: {error_color(self).name()};")
        self.refresh_right()

    def clear_error(self) -> None:
        if not self.error_text:
            return
        self.error_text = None
        self._message = ""
        self.message_label.setStyleSheet("")
        self._apply_message_text()
        self.refresh_right()

    def refresh_right(self) -> None:
        if self.prompt_active:
            if self.prompt_mode == "search":
                if self._search_right:
                    self.right_label.setText(f"{self._search_right} · Enter · Esc")
                else:
                    self.right_label.setText("Enter confirmar · Esc cancelar")
            else:
                self.right_label.setText("Tab completar · ↑ historial · Enter · Esc")
        elif self.error_text:
            self.right_label.setText("Esc descartar")
        elif self.help_mode:
            # Unificado: en modo ayuda el cierre es siempre «Esc/q cerrar»,
            # venga de set_help_mode o de un refresh_right posterior.
            self.right_label.setText("Esc/q cerrar")
        else:
            self.right_label.setText(self._idle_right)

    def _clear_message(self) -> None:
        self._message = ""
        if not self.error_text:
            self._apply_message_text()

    def _on_text_changed(self, text: str) -> None:
        if not self.prompt_active:
            return
        if self.prompt_mode == "search":
            self.search_changed.emit(text)
        else:
            self._refresh_matches()

    def _refresh_matches(self) -> None:
        text = self.prompt.text().strip().lower()
        self._matches = [
            (command.name, command.description)
            for command in COMMANDS
            if command.name.startswith(text)
        ][:8]
        self._selected_match = 0
        self._show_popup()

    def _show_popup(self) -> None:
        if self.prompt_mode != "command" or not self._matches:
            self.popup.hide()
            return
        self.popup.set_matches(self._matches, self._selected_match)
        self.position_popup()
        self.popup.show()
        self.popup.raise_()

    def position_popup(self) -> None:
        window = self.window()
        prompt_pos = self.prompt.mapTo(window, QPoint(0, 0))
        bar_pos = self.mapTo(window, QPoint(0, 0))
        x = max(8, min(prompt_pos.x(), window.width() - self.popup.width() - 8))
        y = max(8, bar_pos.y() - self.popup.height() - 4)
        self.popup.move(x, y)

    def _complete(self) -> None:
        if self.prompt_mode != "command" or not self._matches:
            return
        if self.prompt.text() != self._matches[self._selected_match][0]:
            self._selected_match = 0
        else:
            self._selected_match = (self._selected_match + 1) % len(self._matches)
        text = self._matches[self._selected_match][0]
        self.prompt.blockSignals(True)
        self.prompt.setText(text)
        self.prompt.setCursorPosition(len(text))
        self.prompt.blockSignals(False)
        self.popup.set_matches(self._matches, self._selected_match)
        self.position_popup()
        self.popup.show()

    def _history_up(self) -> None:
        if self.prompt_mode != "command" or not self._history:
            return
        if self._history_index > 0:
            self._history_index -= 1
        self._set_prompt_text(self._history[self._history_index])

    def _history_down(self) -> None:
        if self.prompt_mode != "command" or not self._history:
            return
        if self._history_index < len(self._history) - 1:
            self._history_index += 1
            self._set_prompt_text(self._history[self._history_index])
        else:
            self._history_index = len(self._history)
            self._set_prompt_text("")

    def _set_prompt_text(self, text: str) -> None:
        self.prompt.setText(text)
        self.prompt.setCursorPosition(len(text))

    def _enter(self) -> None:
        text = self.prompt.text()
        mode = self.prompt_mode
        if mode == "command" and text.strip():
            command = text.strip()
            if not self._history or self._history[-1] != command:
                self._history.append(command)
        self.close_prompt()
        if mode == "command":
            self.command_submitted.emit(text)
        elif mode == "search":
            self.search_committed.emit(text)

    def _escape(self) -> None:
        mode = self.prompt_mode or "command"
        self.close_prompt()
        self.prompt_cancelled.emit(mode)
