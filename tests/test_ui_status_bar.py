"""Comprobaciones del contenido de la barra de estado del visor.

Decisión de ADR 0003 (enmendada el 2026-11-03): la barra de estado muestra
solo el nombre del fichero de la selección; la ubicación canónica vive
únicamente en el panel de metadatos (V05).
"""

from __future__ import annotations

import os

import pytest


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    yield app


def _status_bar(qapp):
    from foto.ui.panels import StatusBar

    return StatusBar()


def _right_text(status):
    return status.right_label.text()


def test_counts_suffix_shows_filename_only(qapp):
    status = _status_bar(qapp)

    status.set_counts(3, 10, "una.jpg")

    assert _right_text(status) == "3 de 10 · una.jpg"


def test_counts_without_filename_show_only_counts(qapp):
    status = _status_bar(qapp)

    status.set_counts(0, 12, "")

    assert _right_text(status) == "0 de 12"


def test_status_bar_accepts_no_location_parameter(qapp):
    import inspect

    from foto.ui.panels import StatusBar

    parameters = inspect.signature(StatusBar.set_counts).parameters
    assert "canonical_rel_path" not in parameters

    # La firma exige exactamente visible, total y filename.
    assert list(parameters)[1:] == ["visible", "total", "filename"]


def test_ref_updated_by_calls(qapp):
    status = _status_bar(qapp)

    status.set_counts(1, 7, "a.jpg")
    assert _right_text(status) == "1 de 7 · a.jpg"

    status.set_counts(6, 7, "b.jpg")
    assert _right_text(status) == "6 de 7 · b.jpg"


def test_no_callers_pass_the_canonical_location_to_the_status_bar():
    from pathlib import Path

    sources = (
        Path("src/foto/ui/app.py"),
        Path("src/foto/ui/window.py"),
    )
    for source in sources:
        text = source.read_text(encoding="utf-8")
        for line in text.splitlines():
            if "set_counts" in line:
                assert "canonical" not in line, (source, line)


# ----------------------------------------------------------------------
# Modo AYUDA (T2.5 del plan de la ventana de ayuda)
# ----------------------------------------------------------------------
def test_help_mode_shows_the_keys_hint_and_the_unified_close_hint(qapp):
    """T2.5: izquierda con las teclas y el salto 1–N; derecha, Esc/q."""
    status = _status_bar(qapp)

    status.set_counts(3, 10, "una.jpg")
    status.set_help_mode(True, sections=6)

    assert status.mode_label.text() == "AYUDA"
    assert status.message_label.text() == (
        "j/k · PgUp/PgDn · Home/End · 1–6 secciones"
    )
    assert _right_text(status) == "Esc/q cerrar"


def test_help_mode_without_sections_omits_the_jump_hint(qapp):
    status = _status_bar(qapp)

    status.set_help_mode(True)

    assert status.message_label.text() == "j/k · PgUp/PgDn · Home/End"
    assert _right_text(status) == "Esc/q cerrar"


def test_help_mode_right_text_survives_refresh_right(qapp):
    """T2.5: refresh_right no vuelve a colgar el «Esc cerrar» suelto."""
    status = _status_bar(qapp)

    status.set_help_mode(True, sections=6)
    status.refresh_right()

    assert _right_text(status) == "Esc/q cerrar"


def test_help_mode_exit_restores_the_message_and_the_normal_color(qapp):
    """T2.5: al salir se restaura el mensaje anterior y el color normal."""
    status = _status_bar(qapp)

    status.set_counts(3, 10, "una.jpg")
    status.show_message("filtro aplicado", 3000)
    status.set_help_mode(True, sections=6)
    status.set_help_mode(False)

    assert status.mode_label.text() == "NORMAL"
    assert status.message_label.text() == "filtro aplicado"
    assert _right_text(status) == "3 de 10 · una.jpg"
    assert status.message_label.styleSheet() == ""


def test_restored_message_does_not_keep_the_color_of_an_earlier_error(qapp):
    """T2.5: el color de un error previo no se cuela en el mensaje restaurado."""
    status = _status_bar(qapp)

    status.show_message("filtro aplicado", 3000)
    status.show_error("comando desconocido")
    status.clear_error()
    status.set_help_mode(True, sections=6)
    status.set_help_mode(False)

    assert status.message_label.styleSheet() == ""


# ----------------------------------------------------------------------
# Indicador de actividad (Fase B)
# ----------------------------------------------------------------------
def _phase_spy(monkeypatch):
    """Sustituye ``activity_phase`` por un espía que conserva la lógica real."""
    from foto.ui import panels

    original = panels.activity_phase
    calls = []

    def spy(tick):
        calls.append(tick)
        return original(tick)

    monkeypatch.setattr(panels, "activity_phase", spy)
    return calls


def test_activity_indicator_exists_with_fixed_width_and_accessible_name(qapp):
    from PySide6.QtWidgets import QWidget

    status = _status_bar(qapp)

    assert isinstance(status.activity, QWidget)
    assert status.activity.width() == 48
    assert status.activity.sizeHint().width() == 48
    assert status.activity.accessibleName() == "trabajando"
    assert status.activity.toolTip() == "trabajando"


def test_busy_starts_and_stops_the_timer(qapp):
    from PySide6.QtCore import QTimer

    status = _status_bar(qapp)
    timer = status.activity.findChild(QTimer)

    assert timer is not None
    assert timer.isActive() is False
    assert timer.interval() == 110

    status.set_busy(True)
    assert timer.isActive() is True

    status.set_busy(False)
    assert timer.isActive() is False

    status.set_busy(True)
    assert len(status.activity.findChildren(QTimer)) == 1
    assert timer.isActive() is True
    status.set_busy(False)


def test_idle_does_not_paint(qapp, monkeypatch):
    status = _status_bar(qapp)
    calls = _phase_spy(monkeypatch)
    status.show()
    qapp.processEvents()

    status.activity.repaint()
    assert calls == []

    status.set_busy(True)
    status.activity.repaint()
    assert calls == [0]
    status.set_busy(False)
    status.hide()


def test_reduced_motion_does_not_start_timer_and_keeps_fixed_pattern(qapp, monkeypatch):
    from PySide6.QtCore import QTimer

    status = _status_bar(qapp)
    calls = _phase_spy(monkeypatch)
    timer = status.activity.findChild(QTimer)
    status.show()
    qapp.processEvents()

    status.activity.set_reduced_motion(True)
    status.set_busy(True)
    assert timer.isActive() is False

    status.activity.repaint()
    assert calls == [0]

    status.activity.set_reduced_motion(False)
    assert timer.isActive() is True
    status.hide()


def test_theme_preference_is_applied_once_at_construction(qapp, monkeypatch):
    from PySide6.QtCore import QTimer

    from foto.ui import panels

    calls = []

    def fake_preference():
        calls.append(True)
        return True

    monkeypatch.setattr(panels, "reduced_motion_enabled", fake_preference)
    status = _status_bar(qapp)

    assert calls == [True]
    status.set_busy(True)
    assert calls == [True]
    assert status.activity.findChild(QTimer).isActive() is False
    status.set_busy(False)


def test_reduced_motion_enabled_uses_qt_hint_when_present(monkeypatch):
    from foto.ui import theme

    class FakeHints:
        reducedMotion = True

    class FakeApp:
        def styleHints(self):
            return FakeHints()

    class FakeQGuiApplication:
        @staticmethod
        def instance():
            return FakeApp()

    monkeypatch.setattr(theme, "QGuiApplication", FakeQGuiApplication)
    assert theme.reduced_motion_enabled() is True

    FakeHints.reducedMotion = False
    monkeypatch.setenv("FOTO_REDUCED_MOTION", "1")
    assert theme.reduced_motion_enabled() is False


def test_reduced_motion_enabled_falls_back_to_environment(monkeypatch):
    from foto.ui import theme

    class FakeHints:
        pass

    class FakeApp:
        def styleHints(self):
            return FakeHints()

    class FakeQGuiApplication:
        @staticmethod
        def instance():
            return FakeApp()

    monkeypatch.setattr(theme, "QGuiApplication", FakeQGuiApplication)
    monkeypatch.delenv("FOTO_REDUCED_MOTION", raising=False)
    assert theme.reduced_motion_enabled() is False

    for value in ("1", "true", "yes", "si", "sí", " TRUE ", " yes "):
        monkeypatch.setenv("FOTO_REDUCED_MOTION", value)
        assert theme.reduced_motion_enabled() is True

    monkeypatch.setenv("FOTO_REDUCED_MOTION", "0")
    assert theme.reduced_motion_enabled() is False

    monkeypatch.delenv("FOTO_REDUCED_MOTION", raising=False)
    assert theme.reduced_motion_enabled() is False

    class NoApp:
        @staticmethod
        def instance():
            return None

    monkeypatch.setattr(theme, "QGuiApplication", NoApp)
    monkeypatch.setenv("FOTO_REDUCED_MOTION", "sí")
    assert theme.reduced_motion_enabled() is True


def test_right_texts_are_unchanged_while_busy(qapp):
    normal = _status_bar(qapp)
    normal.set_counts(3, 10, "una.jpg")
    normal.set_busy(True)
    assert _right_text(normal) == "3 de 10 · una.jpg"

    error = _status_bar(qapp)
    error.set_counts(3, 10, "una.jpg")
    error.show_error("fallo")
    error.set_busy(True)
    assert _right_text(error) == "Esc descartar"

    help_status = _status_bar(qapp)
    help_status.set_help_mode(True, sections=6)
    help_status.set_busy(True)
    assert _right_text(help_status) == "Esc/q cerrar"

    command = _status_bar(qapp)
    command.set_busy(True)
    command.open_command()
    assert _right_text(command) == "Tab completar · ↑ historial · Enter · Esc"

    search = _status_bar(qapp)
    search.set_counts(3, 10, "una.jpg")
    search.set_busy(True)
    search.open_search("una")
    assert _right_text(search) == "3 de 10 · Enter · Esc"

    # La prioridad del área izquierda tampoco cambia con el indicador activo.
    status = _status_bar(qapp)
    status.set_busy(True)
    status.set_pinned("etiqueta: fav")
    status.show_message("filtro aplicado", 3000)
    assert status.message_label.text() == "filtro aplicado"
    status.show_error("comando desconocido")
    assert status.message_label.text() == "error: comando desconocido"
    status.clear_error()
    assert status.message_label.text() == "etiqueta: fav"
    status.set_help_mode(True, sections=6)
    assert status.message_label.text() == "j/k · PgUp/PgDn · Home/End · 1–6 secciones"

    for busy_status in (normal, error, help_status, command, search, status):
        busy_status.set_busy(False)


def test_busy_does_not_move_right_label(qapp):
    status = _status_bar(qapp)
    status.set_counts(3, 10, "una.jpg")
    status.show()
    qapp.processEvents()

    right_geometry = status.right_label.geometry()
    activity_geometry = status.activity.geometry()

    status.set_busy(True)
    qapp.processEvents()

    assert status.right_label.geometry() == right_geometry
    assert status.activity.geometry() == activity_geometry
    assert status.activity.width() == 48
    status.set_busy(False)
    status.hide()


def test_retheme_delegates_to_activity(qapp, monkeypatch):
    status = _status_bar(qapp)
    status.set_counts(3, 10, "una.jpg")
    calls = []
    monkeypatch.setattr(status.activity, "retheme", lambda: calls.append(True))
    style = status.prompt.styleSheet()
    text = _right_text(status)

    status.retheme()

    assert calls == [True]
    assert _right_text(status) == text
    assert status.prompt.styleSheet() == style
